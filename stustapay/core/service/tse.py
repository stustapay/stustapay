import asyncpg
from sftkit.database import Connection
from sftkit.service import Service, with_db_transaction

from stustapay.core.config import Config
from stustapay.core.schema.audit_logs import AuditType
from stustapay.core.schema.tree import Node, ObjectType
from stustapay.core.schema.tse import (
    NewTse,
    Tse,
    TseHealth,
    TseMonitor,
    TseSignatureEntry,
    UpdateTse,
)
from stustapay.core.schema.user import CurrentUser, NodePrivilege
from stustapay.core.service.auth import AuthService
from stustapay.core.service.common.audit_logs import create_audit_log
from stustapay.core.service.common.decorators import requires_node, requires_user
from stustapay.core.service.common.error import NotFound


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


TSE_MONITOR_SIGNATURE_LIMIT = 100


async def _list_tse_health(conn: Connection, node: Node) -> list[TseHealth]:
    """The numbers cover all tills which use a TSE, including those which are not visible from the given node."""
    return await conn.fetch_many(
        TseHealth,
        """
        with unsigned as (
            select tse_id, count(*) as unsigned_count, min(created) as oldest_unsigned_at
            from tse_signature_with_till
            where is_unsigned
            group by tse_id
        )
        select
            t.id as tse_id,
            t.name as tse_name,
            t.status,
            coalesce(u.unsigned_count, 0) as unsigned_count,
            u.oldest_unsigned_at,
            (
                select count(*) from tse_signature s
                where s.tse_id = t.id and s.signature_status = 'failure'
                    and s.last_update > now() - interval '1 hour'
            ) as failures_last_hour,
            (
                select avg(s.tse_duration) from tse_signature s
                where s.tse_id = t.id and s.signature_status = 'done'
                    and s.last_update > now() - interval '1 hour'
            ) as avg_duration_last_hour,
            (
                select max(s.last_update) from tse_signature s
                where s.tse_id = t.id and s.signature_status = 'done'
            ) as last_success_at
        from tse t
        join node n on t.node_id = n.id
        left join unsigned u on u.tse_id = t.id
        where t.node_id = any($1) or $2 = any(n.parent_ids)
        order by t.name
        """,
        node.ids_to_event_node,
        node.id,
    )


async def _list_signatures(conn: Connection, node: Node, failures_only: bool) -> list[TseSignatureEntry]:
    return await conn.fetch_many(
        TseSignatureEntry,
        """
        select s.*
        from tse_signature_with_till s
        join node n on s.till_node_id = n.id
        where (s.till_node_id = any($1) or $2 = any(n.parent_ids))
            and (not $3 or s.status = 'failure')
        order by s.order_id desc
        limit $4
        """,
        node.ids_to_event_node,
        node.id,
        failures_only,
        TSE_MONITOR_SIGNATURE_LIMIT,
    )


async def _list_signatures_of_tse(
    conn: Connection, node: Node, tse_id: int, failures_only: bool
) -> list[TseSignatureEntry]:
    # new signatures are not linked to a TSE yet and have to be found via their till. Selecting them separately
    # lets both parts use an index, filtering on the tse_id of the view would read the whole table.
    return await conn.fetch_many(
        TseSignatureEntry,
        """
        (
            select s.*
            from tse_signature_with_till s
            join node n on s.till_node_id = n.id
            where (s.till_node_id = any($1) or $2 = any(n.parent_ids))
                and s.signing_tse_id = $3
                and (not $4 or s.status = 'failure')
            order by s.order_id desc
            limit $5
        )
        union all
        (
            select s.*
            from tse_signature_with_till s
            join node n on s.till_node_id = n.id
            where (s.till_node_id = any($1) or $2 = any(n.parent_ids))
                and s.status = 'new' and s.tse_id = $3
                and not $4
            order by s.order_id desc
            limit $5
        )
        order by order_id desc
        limit $5
        """,
        node.ids_to_event_node,
        node.id,
        tse_id,
        failures_only,
        TSE_MONITOR_SIGNATURE_LIMIT,
    )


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
            log_type=AuditType.tse_created,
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
    async def get_tse_monitor(
        self, *, conn: Connection, node: Node, tse_id: int | None = None, failures_only: bool = False
    ) -> TseMonitor:
        unassigned = await conn.fetchrow(
            """
            select count(*) as unassigned_count, min(s.created) as oldest_unassigned_at
            from tse_signature_with_till s
            join node n on s.till_node_id = n.id
            where (s.till_node_id = any($1) or $2 = any(n.parent_ids))
                and s.is_unsigned and s.tse_id is null
            """,
            node.ids_to_event_node,
            node.id,
        )
        assert unassigned is not None
        if tse_id is None:
            signatures = await _list_signatures(conn=conn, node=node, failures_only=failures_only)
        else:
            signatures = await _list_signatures_of_tse(conn=conn, node=node, tse_id=tse_id, failures_only=failures_only)
        return TseMonitor(
            tses=await _list_tse_health(conn=conn, node=node),
            unassigned_count=unassigned["unassigned_count"],
            oldest_unassigned_at=unassigned["oldest_unassigned_at"],
            signatures=signatures,
        )
