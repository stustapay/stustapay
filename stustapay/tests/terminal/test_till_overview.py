from stustapay.core.schema.terminal import NewTerminal
from stustapay.core.schema.till import NewTill, Till, TillProfile
from stustapay.core.schema.tree import NewNode, Node
from stustapay.core.schema.user import ADMIN_ROLE_ID, User, UserTag
from stustapay.core.service.terminal import TerminalService
from stustapay.core.service.till.till import TillService
from stustapay.core.service.tree.service import TreeService

from ..conftest import UserTag as TestUserTag


async def test_tills_of_child_nodes_contain_terminal_and_logged_in_user(
    tree_service: TreeService,
    till_service: TillService,
    terminal_service: TerminalService,
    till_profile: TillProfile,
    event_admin_user: tuple[User, str],
    event_admin_token: str,
    event_admin_tag: TestUserTag,
    event_node: Node,
):
    admin, _ = event_admin_user
    child_node = await tree_service.create_node(
        token=event_admin_token, node_id=event_node.id, new_node=NewNode(name="Bar tent", description="")
    )
    terminal = await terminal_service.create_terminal(
        token=event_admin_token, node_id=child_node.id, terminal=NewTerminal(name="Bar terminal")
    )
    till: Till = await till_service.create_till(
        token=event_admin_token,
        node_id=child_node.id,
        till=NewTill(name="Bar till", active_profile_id=till_profile.id, terminal_id=terminal.id),
    )
    empty_till = await till_service.create_till(
        token=event_admin_token,
        node_id=child_node.id,
        till=NewTill(name="Unused till", active_profile_id=till_profile.id),
    )
    assert terminal.registration_uuid is not None
    registration = await terminal_service.register_terminal(registration_uuid=terminal.registration_uuid)
    await terminal_service.login_user(
        token=registration.token, user_tag=UserTag(uid=event_admin_tag.uid), user_role_id=ADMIN_ROLE_ID
    )

    tills = {t.id: t for t in await till_service.list_tills(token=event_admin_token, node_id=event_node.id)}

    occupied = tills[till.id]
    assert occupied.terminal_name == "Bar terminal"
    assert occupied.terminal_node_id == child_node.id
    assert occupied.terminal_last_seen is not None
    assert occupied.active_user_id == admin.id
    assert occupied.active_user_login == admin.login
    assert occupied.active_user_display_name == admin.display_name
    assert occupied.active_user_node_id == admin.node_id

    empty = tills[empty_till.id]
    assert empty.terminal_name is None
    assert empty.terminal_last_seen is None
    assert empty.active_user_id is None
    assert empty.active_user_login is None
