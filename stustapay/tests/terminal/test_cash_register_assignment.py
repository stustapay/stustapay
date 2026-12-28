# pylint: disable=redefined-outer-name
import pytest

from stustapay.core.schema.terminal import NewTerminal
from stustapay.core.schema.till import CashRegister, CashRegisterStocking, NewCashRegisterStocking, NewTill, Till
from stustapay.core.schema.tree import Node
from stustapay.core.schema.user import ADMIN_ROLE_ID, User, UserTag
from stustapay.core.service.terminal import TerminalService
from stustapay.core.service.till.till import TillService

from ..conftest import Cashier
from ..conftest import UserTag as TestUserTag


@pytest.fixture
async def cash_till(till_service: TillService, till: Till, event_admin_token: str, event_node: Node) -> Till:
    """The default test till, with a profile which accepts cash."""
    profile = await till_service.profile.get_profile(
        token=event_admin_token, node_id=event_node.id, profile_id=till.active_profile_id
    )
    assert profile is not None
    await till_service.profile.update_profile(
        token=event_admin_token,
        node_id=event_node.id,
        profile_id=profile.id,
        profile=profile.model_copy(update={"enable_cash_payment": True}),
    )
    return till


@pytest.fixture
async def filled_stocking(till_service: TillService, event_admin_token: str, event_node: Node) -> CashRegisterStocking:
    return await till_service.register.create_cash_register_stockings(
        token=event_admin_token,
        node_id=event_node.id,
        stocking=NewCashRegisterStocking(name="filled", euro10=2),
    )


async def test_stock_up_of_logged_in_cashier_links_register_to_their_till(
    till_service: TillService,
    cash_till: Till,
    terminal_token: str,
    cash_register: CashRegister,
    filled_stocking: CashRegisterStocking,
    event_admin_token: str,
    event_admin_tag: TestUserTag,
    event_node: Node,
):
    await till_service.register.stock_up_cash_register(
        token=terminal_token,
        cashier_tag_uid=event_admin_tag.uid,
        stocking_id=filled_stocking.id,
        cash_register_id=cash_register.id,
    )

    till = await till_service.get_till(token=event_admin_token, node_id=event_node.id, till_id=cash_till.id)
    assert till is not None
    assert till.active_cash_register_id == cash_register.id
    assert till.current_cash_register_balance == filled_stocking.total


async def test_transfer_between_logged_in_cashiers_moves_register_to_target_till(
    till_service: TillService,
    terminal_service: TerminalService,
    cash_till: Till,
    terminal_token: str,
    cashier: Cashier,
    cash_register: CashRegister,
    filled_stocking: CashRegisterStocking,
    event_admin_user: tuple[User, str],
    event_admin_token: str,
    event_admin_tag: TestUserTag,
    event_node: Node,
):
    target_terminal = await terminal_service.create_terminal(
        token=event_admin_token, node_id=event_node.id, terminal=NewTerminal(name="Target terminal")
    )
    target_till = await till_service.create_till(
        token=event_admin_token,
        node_id=event_node.id,
        till=NewTill(name="target-till", active_profile_id=cash_till.active_profile_id, terminal_id=target_terminal.id),
    )
    assert target_terminal.registration_uuid is not None
    registration = await terminal_service.register_terminal(registration_uuid=target_terminal.registration_uuid)
    await terminal_service.login_user(
        token=registration.token, user_tag=UserTag(uid=event_admin_tag.uid), user_role_id=ADMIN_ROLE_ID
    )
    await terminal_service.login_user(
        token=registration.token, user_tag=UserTag(uid=cashier.user_tag_uid), user_role_id=cashier.cashier_role.id
    )
    await till_service.register.stock_up_cash_register(
        token=terminal_token,
        cashier_tag_uid=event_admin_tag.uid,
        stocking_id=filled_stocking.id,
        cash_register_id=cash_register.id,
    )

    await till_service.register.transfer_cash_register_admin(
        token=event_admin_token,
        node_id=event_node.id,
        source_cashier_id=event_admin_user[0].id,
        target_cashier_id=cashier.id,
    )

    source = await till_service.get_till(token=event_admin_token, node_id=event_node.id, till_id=cash_till.id)
    target = await till_service.get_till(token=event_admin_token, node_id=event_node.id, till_id=target_till.id)
    assert source is not None and target is not None
    assert source.active_cash_register_id is None
    assert target.active_cash_register_id == cash_register.id
    assert target.current_cash_register_balance == filled_stocking.total
