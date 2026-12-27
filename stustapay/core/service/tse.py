from collections.abc import AsyncGenerator
from dataclasses import dataclass

import asyncpg
from sftkit.database import Connection
from sftkit.service import Service, with_db_transaction

from stustapay.core.config import Config
from stustapay.core.schema.audit_logs import AuditType
from stustapay.core.schema.tree import Node, ObjectType
from stustapay.core.schema.tse import NewTse, Tse, TseExport, TseExportState, TseStatus, UpdateTse
from stustapay.core.schema.user import CurrentUser, NodePrivilege
from stustapay.core.service.auth import AuthService
from stustapay.core.service.common.audit_logs import create_audit_log
from stustapay.core.service.common.decorators import requires_node, requires_user
from stustapay.core.service.common.error import InvalidArgument, NodeIsReadOnly, NotFound


async def list_tses(conn: Connection, node: Node) -> list[Tse]:
    return await conn.fetch_many(Tse, "select * from tse where node_id = any($1) order by name", node.ids_to_event_node)


async def create_tse(conn: Connection, node: Node, new_tse: NewTse) -> Tse:
    tse_id = await conn.fetchval(
        """
        insert into tse (node_id, name, serial, ws_url, ws_timeout, password, status, first_operation)
        values ($1, $2, $3, $4, $5, $6, 'new', $7)
        returning id
        """,
        node.id,
        new_tse.name,
        new_tse.serial,
        new_tse.ws_url,
        new_tse.ws_timeout,
        new_tse.password,
        new_tse.first_operation,
    )
    return await conn.fetch_one(Tse, "select * from tse where id = $1", tse_id)


@dataclass
class ExportSegment:
    """The first n_bytes of the data of an export, which are its part of the stored TAR archive"""

    export_id: int
    n_bytes: int


@dataclass
class TseExportDownload:
    filename: str
    size: int
    content: AsyncGenerator[bytes, None]


async def _stream_export_chunks(db_pool: asyncpg.Pool, segments: list[ExportSegment]) -> AsyncGenerator[bytes, None]:
    """
    Yields the stored TAR archive, which is the concatenation of the given segments.
    The data of completed exports is immutable, so no transaction spanning the whole download is needed.
    Does no access checks, must only be handed out by a method which did them.
    """
    for segment in segments:
        remaining = segment.n_bytes
        seq = 0
        while remaining > 0:
            data = await db_pool.fetchval(
                "select data from tse_export_chunk where export_id = $1 and seq = $2", segment.export_id, seq
            )
            if data is None:
                raise RuntimeError(f"data of TSE export {segment.export_id} is missing")
            yield data[:remaining]
            remaining -= len(data)
            seq += 1


async def _fetch_visible_tse(conn: Connection, node: Node, tse_id: int) -> Tse:
    tse = await conn.fetch_maybe_one(
        Tse, "select * from tse where id = $1 and node_id = any($2)", tse_id, node.ids_to_event_node
    )
    if tse is None:
        raise NotFound(element_type="tse", element_id=str(tse_id))
    return tse


async def _fetch_export_state(conn: Connection, tse_id: int) -> TseExportState:
    latest_export = await conn.fetch_maybe_one(
        TseExport, "select * from tse_export where tse_id = $1 order by id desc limit 1", tse_id
    )
    sync_state = await conn.fetchrow(
        "select synced_until, stored_bytes, needs_sync from tse_sync_state where tse_id = $1", tse_id
    )
    assert sync_state is not None
    return TseExportState(latest_export=latest_export, **dict(sync_state))


class TseService(Service[Config]):
    def __init__(self, db_pool: asyncpg.Pool, config: Config, auth_service: AuthService):
        super().__init__(db_pool, config)
        self.auth_service = auth_service

    @with_db_transaction
    @requires_node(object_types=[ObjectType.tse], event_only=False)
    @requires_user(node_privileges=[NodePrivilege.node_administration])
    async def create_tse(self, *, conn: Connection, node: Node, current_user: CurrentUser, new_tse: NewTse) -> Tse:
        tse = await create_tse(conn=conn, node=node, new_tse=new_tse)
        await create_audit_log(
            conn=conn,
            log_type=AuditType.tse_created,
            content=tse,
            user_id=current_user.id,
            node_id=node.id,
        )
        return tse

    @with_db_transaction
    @requires_node(object_types=[ObjectType.tse], event_only=False)
    @requires_user(node_privileges=[NodePrivilege.node_administration])
    async def update_tse(
        self, *, conn: Connection, node: Node, current_user: CurrentUser, tse_id: int, updated_tse: UpdateTse
    ) -> Tse:
        tse_id = await conn.fetchval(
            """
            update tse set name = $1, ws_timeout = $2, ws_url = $3, password = $4, first_operation = $7
            where id = $5 and node_id = any($6)
            returning id
            """,
            updated_tse.name,
            updated_tse.ws_timeout,
            updated_tse.ws_url,
            updated_tse.password,
            tse_id,
            node.ids_to_event_node,
            updated_tse.first_operation,
        )
        if tse_id is None:
            raise NotFound(element_type="tse", element_id=str(tse_id))
        tse = await conn.fetch_one(Tse, "select * from tse where id = $1", tse_id)
        await create_audit_log(
            conn=conn,
            log_type=AuditType.tse_updated,
            content=tse,
            user_id=current_user.id,
            node_id=node.id,
        )
        return tse

    @with_db_transaction(read_only=True)
    @requires_node(event_only=False)
    @requires_user(node_privileges=[NodePrivilege.node_administration])
    async def list_tses(self, *, conn: Connection, node: Node) -> list[Tse]:
        return await list_tses(conn=conn, node=node)

    @with_db_transaction(read_only=True)
    @requires_node(event_only=False)
    @requires_user(node_privileges=[NodePrivilege.node_administration])
    async def get_tse_export_state(self, *, conn: Connection, node: Node, tse_id: int) -> TseExportState:
        await _fetch_visible_tse(conn=conn, node=node, tse_id=tse_id)
        return await _fetch_export_state(conn=conn, tse_id=tse_id)

    @with_db_transaction
    @requires_node(event_only=False)
    @requires_user(node_privileges=[NodePrivilege.node_administration])
    async def request_tse_export(
        self, *, conn: Connection, node: Node, current_user: CurrentUser, tse_id: int, is_full: bool = False
    ) -> TseExportState:
        """
        Requests a synchronization of the TSE, is_full replaces the stored export instead of appending to it.
        """
        tse = await _fetch_visible_tse(conn=conn, node=node, tse_id=tse_id)
        # the TSE may belong to an archived node even if the current one is not
        if await conn.fetchval("select read_only from node where id = $1", tse.node_id):
            raise NodeIsReadOnly("The node of this TSE is read only")
        if tse.status == TseStatus.disabled:
            raise InvalidArgument("A disabled TSE cannot be synchronized")

        export_id = await conn.fetchval(
            """
            insert into tse_export (tse_id, is_full)
            values ($1, $2)
            on conflict (tse_id) where status in ('pending', 'running') do nothing
            returning id
            """,
            tse_id,
            is_full,
        )
        if export_id is None:
            raise InvalidArgument("A synchronization of this TSE is already in progress")

        await create_audit_log(
            conn=conn,
            log_type=AuditType.tse_export_requested,
            content={"tse_id": tse.id, "tse_name": tse.name, "export_id": export_id, "is_full": is_full},
            user_id=current_user.id,
            node_id=node.id,
        )
        return await _fetch_export_state(conn=conn, tse_id=tse_id)

    @with_db_transaction
    @requires_node(event_only=False)
    @requires_user(node_privileges=[NodePrivilege.node_administration])
    async def cancel_tse_export(
        self, *, conn: Connection, node: Node, current_user: CurrentUser, tse_id: int
    ) -> TseExportState:
        """
        Withdraws a requested synchronization, only possible as long as it has not been started.
        """
        tse = await _fetch_visible_tse(conn=conn, node=node, tse_id=tse_id)
        export_id = await conn.fetchval(
            "delete from tse_export where tse_id = $1 and status = 'pending' returning id", tse_id
        )
        if export_id is None:
            raise InvalidArgument("There is no synchronization of this TSE waiting to be started")

        await create_audit_log(
            conn=conn,
            log_type=AuditType.tse_export_cancelled,
            content={"tse_id": tse.id, "tse_name": tse.name, "export_id": export_id},
            user_id=current_user.id,
            node_id=node.id,
        )
        return await _fetch_export_state(conn=conn, tse_id=tse_id)

    @with_db_transaction(read_only=True)
    @requires_node(event_only=False)
    @requires_user(node_privileges=[NodePrivilege.node_administration])
    async def list_unsynced_tses(self, *, conn: Connection, node: Node) -> list[Tse]:
        """
        All TSEs in the subtree of the node which may have data that is not part of their stored export.
        """
        return await conn.fetch_many(
            Tse,
            """
            select t.*
            from tse t
            join node n on t.node_id = n.id
            join tse_sync_state s on s.tse_id = t.id
            -- TSEs in state new have never been connected and therefore hold no data of ours
            where (n.id = $1 or $1 = any(n.parent_ids)) and t.status != 'new' and s.needs_sync
            order by t.name
            """,
            node.id,
        )

    @with_db_transaction(read_only=True)
    @requires_node(event_only=False)
    @requires_user(node_privileges=[NodePrivilege.node_administration])
    async def get_tse_export_download(self, *, conn: Connection, node: Node, tse_id: int) -> TseExportDownload:
        tse = await _fetch_visible_tse(conn=conn, node=node, tse_id=tse_id)
        exports = await conn.fetch(
            """
            select id, start_offset, n_bytes
            from tse_export
            where
                tse_id = $1
                and status = 'done'
                -- a synchronization starting at 0 replaces all previous ones
                and id >= (
                    select max(id) from tse_export where tse_id = $1 and status = 'done' and start_offset = 0
                )
            order by id
            """,
            tse_id,
        )
        if not exports:
            raise NotFound(element_type="tse_export", element_id=str(tse_id))

        size = exports[-1]["start_offset"] + exports[-1]["n_bytes"]
        # each export ends where its successor begins, dropping the TAR footer of all but the last one
        ends = [export["start_offset"] for export in exports[1:]] + [size]
        segments = [
            ExportSegment(export_id=export["id"], n_bytes=end - export["start_offset"])
            for export, end in zip(exports, ends)
        ]
        # the content is only read once it is consumed, which happens after this transaction has ended
        return TseExportDownload(
            filename=f"tse_{tse.id}.tar", size=size, content=_stream_export_chunks(self.db_pool, segments)
        )
