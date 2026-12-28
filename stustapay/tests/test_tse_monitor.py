# pylint: disable=redefined-outer-name,unexpected-keyword-arg,missing-kwoa
from dataclasses import dataclass
from datetime import datetime

import pytest
from sftkit.database import Connection

from stustapay.core.schema.till import NewTill, Till, TillProfile
from stustapay.core.schema.tree import NewNode, Node
from stustapay.core.schema.tse import NewTse, Tse, TseSignatureStatus, TseType
from stustapay.core.schema.user import User
from stustapay.core.service.till.till import TillService
from stustapay.core.service.tree.service import TreeService
from stustapay.core.service.tse import TseService, create_tse

from .common import insert_order


@pytest.fixture
async def tse_service(setup_test_db_pool, config, auth_service) -> TseService:
    return TseService(db_pool=setup_test_db_pool, config=config, auth_service=auth_service)


@pytest.fixture
async def child_node(tree_service: TreeService, event_admin_token: str, event_node: Node) -> Node:
    return await tree_service.create_node(
        token=event_admin_token, node_id=event_node.id, new_node=NewNode(name="Bar tent", description="")
    )


async def _create_tse(conn: Connection, node: Node, name: str) -> Tse:
    return await create_tse(
        conn=conn,
        node=node,
        new_tse=NewTse(
            name=name,
            serial=f"{name}-{node.id}",
            type=TseType.diebold_nixdorf,
            ws_url="http://localhost:1",
            ws_timeout=1,
            password="secret",
            first_operation=None,
        ),
    )


@dataclass
class Booking:
    """An order together with the signature request which the database creates for it."""

    conn: Connection
    cashier_id: int

    async def order(self, till: Till) -> int:
        return await insert_order(self.conn, till_id=till.id, cashier_id=self.cashier_id)

    async def signed(self, till: Till, tse: Tse, duration: float) -> int:
        order_id = await self.order(till)
        await self.conn.execute(
            """
            update tse_signature set
                signature_status = 'done', result_message = 'success', tse_id = $2,
                transaction_process_type = 'Kassenbeleg-V1', transaction_process_data = 'data',
                tse_transaction = '42', tse_signaturenr = '43', tse_start = 'start', tse_end = 'end',
                tse_signature = 'signature', tse_duration = $3
            where id = $1
            """,
            order_id,
            tse.id,
            duration,
        )
        return order_id

    async def failed(self, till: Till, tse: Tse) -> int:
        order_id = await self.order(till)
        await self.conn.execute(
            """
            update tse_signature set signature_status = 'failure', result_message = 'TSE timeout', tse_id = $2
            where id = $1
            """,
            order_id,
            tse.id,
        )
        return order_id


async def test_tse_monitor(
    db_connection: Connection,
    tse_service: TseService,
    till_service: TillService,
    till_profile: TillProfile,
    event_admin_user: tuple[User, str],
    event_admin_token: str,
    event_node: Node,
    child_node: Node,
):
    working = await _create_tse(db_connection, event_node, "a-working")
    broken = await _create_tse(db_connection, event_node, "b-broken")

    async def create_till(name: str, tse: Tse | None) -> Till:
        till = await till_service.create_till(
            token=event_admin_token,
            node_id=child_node.id,
            till=NewTill(name=name, active_profile_id=till_profile.id),
        )
        await db_connection.execute("update till set tse_id = $2 where id = $1", till.id, tse.id if tse else None)
        return till

    working_till = await create_till("working till", working)
    broken_till = await create_till("broken till", broken)
    till_without_tse = await create_till("till without tse", None)

    booking = Booking(conn=db_connection, cashier_id=event_admin_user[0].id)
    first_signed = await booking.signed(working_till, working, duration=0.2)
    second_signed = await booking.signed(working_till, working, duration=0.4)
    failed = await booking.failed(broken_till, broken)
    waiting = await booking.order(broken_till)
    unassigned = await booking.order(till_without_tse)

    monitor = await tse_service.get_tse_monitor(token=event_admin_token, node_id=event_node.id)

    working_health, broken_health = monitor.tses
    assert working_health.tse_id == working.id
    assert working_health.unsigned_count == 0
    assert working_health.oldest_unsigned_at is None
    assert working_health.failures_last_hour == 0
    assert working_health.avg_duration_last_hour == pytest.approx(0.3)
    assert isinstance(working_health.last_success_at, datetime)

    assert broken_health.tse_id == broken.id
    assert broken_health.unsigned_count == 1
    assert broken_health.oldest_unsigned_at is not None
    assert broken_health.failures_last_hour == 1
    assert broken_health.avg_duration_last_hour is None
    assert broken_health.last_success_at is None

    assert monitor.unassigned_count == 1
    assert monitor.oldest_unassigned_at is not None

    assert [s.order_id for s in monitor.signatures] == [unassigned, waiting, failed, second_signed, first_signed]
    newest, pending, failure, done, _ = monitor.signatures
    assert (newest.status, newest.tse_id, newest.tse_name) == (TseSignatureStatus.new, None, None)
    assert (pending.tse_name, pending.error_message) == ("b-broken", None)
    assert (failure.status, failure.error_message) == (TseSignatureStatus.failure, "TSE timeout")
    assert (done.tse_transaction, done.duration, done.error_message) == ("42", 0.4, None)
    assert (done.till_id, done.till_name, done.till_node_id) == (working_till.id, "working till", child_node.id)

    only_broken = await tse_service.get_tse_monitor(token=event_admin_token, node_id=event_node.id, tse_id=broken.id)
    assert [s.order_id for s in only_broken.signatures] == [waiting, failed]

    only_failures = await tse_service.get_tse_monitor(
        token=event_admin_token, node_id=event_node.id, failures_only=True
    )
    assert [s.order_id for s in only_failures.signatures] == [failed]

    only_broken_failures = await tse_service.get_tse_monitor(
        token=event_admin_token, node_id=event_node.id, tse_id=broken.id, failures_only=True
    )
    assert [s.order_id for s in only_broken_failures.signatures] == [failed]
