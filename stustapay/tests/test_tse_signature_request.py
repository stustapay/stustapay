# pylint: disable=protected-access,unexpected-keyword-arg,missing-kwoa
from sftkit.database import Connection

from stustapay.core.schema.till import NewTill, TillProfile
from stustapay.core.schema.tree import NewNode, Node
from stustapay.core.schema.user import User
from stustapay.core.service.till.till import TillService
from stustapay.core.service.tree.service import TreeService
from stustapay.tse.handler import TSEHandler
from stustapay.tse.wrapper import TSEWrapper

from .common import insert_order


def _no_tse() -> TSEHandler:
    raise NotImplementedError("building a signature request does not need a TSE")


async def test_signature_request_for_till_below_event_node(
    db_connection: Connection,
    tree_service: TreeService,
    till_service: TillService,
    till_profile: TillProfile,
    event_admin_user: tuple[User, str],
    event_admin_token: str,
    event_node: Node,
):
    child_node = await tree_service.create_node(
        token=event_admin_token, node_id=event_node.id, new_node=NewNode(name="Bar tent", description="")
    )
    till = await till_service.create_till(
        token=event_admin_token,
        node_id=child_node.id,
        till=NewTill(name="Bar till", active_profile_id=till_profile.id),
    )
    order_id = await insert_order(db_connection, till_id=till.id, cashier_id=event_admin_user[0].id)

    wrapper = TSEWrapper(tse_id=1, factory_function=_no_tse)
    request = await wrapper._make_signature_request(db_connection, order_id, till.id)

    assert request.order_id == order_id
    assert request.process_data
