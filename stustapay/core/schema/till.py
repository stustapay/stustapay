from datetime import datetime
from typing import Optional

from pydantic import BaseModel, computed_field

from stustapay.core.schema.user import EventPrivilege, NodePrivilege
from stustapay.core.schema.user_tag import format_user_tag_uid


class NewTillButton(BaseModel):
    name: str
    product_ids: list[int]


class TillButton(NewTillButton):
    node_id: int
    id: int
    price: float


class NewTillLayout(BaseModel):
    name: str
    description: str | None = None
    button_ids: Optional[list[int]] = None
    ticket_ids: Optional[list[int]] = None


class TillLayout(NewTillLayout):
    node_id: int
    id: int


class NewTillProfile(BaseModel):
    name: str
    description: Optional[str] = None
    layout_id: int
    allow_top_up: bool
    allow_cash_out: bool
    allow_ticket_sale: bool
    allow_ticket_vouchers: bool
    enable_ssp_payment: bool
    enable_cash_payment: bool
    enable_card_payment: bool
    use_ttp_for_card_payment: bool


class TillProfile(NewTillProfile):
    node_id: int
    id: int


class NewTill(BaseModel):
    name: str
    description: Optional[str] = None
    active_shift: Optional[str] = None
    active_profile_id: int
    terminal_id: int | None = None


class Till(NewTill):
    node_id: int
    id: int
    z_nr: int

    active_cash_register_id: Optional[int] = None
    current_cash_register_name: Optional[str] = None
    current_cash_register_balance: Optional[float] = None

    tse_id: Optional[int] = None
    tse_serial: Optional[str] = None

    # only set when listing tills
    terminal_name: Optional[str] = None
    terminal_node_id: Optional[int] = None
    terminal_last_seen: Optional[datetime] = None
    active_user_id: Optional[int] = None
    active_user_login: Optional[str] = None
    active_user_display_name: Optional[str] = None
    active_user_node_id: Optional[int] = None


class NewCashRegister(BaseModel):
    name: str


class CashRegister(NewCashRegister):
    node_id: int
    id: int
    current_cashier_id: Optional[int]
    current_till_id: Optional[int]
    balance: float
    account_id: int


class NewCashRegisterStocking(BaseModel):
    name: str
    euro200: int = 0
    euro100: int = 0
    euro50: int = 0
    euro20: int = 0
    euro10: int = 0
    euro5: int = 0
    euro2: int = 0
    euro1: int = 0
    cent50: int = 0
    cent20: int = 0
    cent10: int = 0
    cent5: int = 0
    cent2: int = 0
    cent1: int = 0
    variable_in_euro: float = 0.0


class CashRegisterStocking(NewCashRegisterStocking):
    node_id: int
    id: int
    total: float


class UserRoleInfo(BaseModel):
    id: int
    name: str
    event_privileges: list[EventPrivilege]
    node_privileges: list[NodePrivilege]

    node_id: int
    node_name: str

    is_at_current_node: bool


class UserInfo(BaseModel):
    id: int
    login: str
    node_id: int
    display_name: str
    description: Optional[str] = None

    user_tag_id: int
    user_tag_pin: str
    user_tag_uid: int

    cash_register_id: Optional[int] = None
    cash_register_name: Optional[str] = None
    cash_drawer_balance: Optional[float] = None
    transport_account_balance: Optional[float] = None
    transport_account_id: Optional[int] = None

    assigned_roles: list[UserRoleInfo]

    @computed_field  # type: ignore[misc]
    @property
    def user_tag_uid_hex(self) -> Optional[str]:
        return format_user_tag_uid(self.user_tag_uid)
