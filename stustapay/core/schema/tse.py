import enum
from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class TseStatus(enum.Enum):
    new = "new"
    active = "active"
    disabled = "disabled"
    failed = "failed"


class TseType(enum.Enum):
    diebold_nixdorf = "diebold_nixdorf"


class TseFormFactor(enum.Enum):
    sd_card = "sd_card"
    usb = "usb"
    cloud = "cloud"


TSE_TYPE_TO_FORM_FACTOR: dict[TseType, TseFormFactor] = {
    TseType.diebold_nixdorf: TseFormFactor.usb,
}


def form_factor_for_tse_type(tse_type: TseType) -> TseFormFactor:
    try:
        return TSE_TYPE_TO_FORM_FACTOR[tse_type]
    except KeyError as exc:
        raise RuntimeError(f"unmapped TSE type for form factor: {tse_type!r}") from exc


class TseSignatureStatus(enum.Enum):
    new = "new"
    pending = "pending"
    done = "done"
    failure = "failure"


class TseHealth(BaseModel):
    tse_id: int
    tse_name: str
    status: TseStatus
    unsigned_count: int
    oldest_unsigned_at: Optional[datetime]
    failures_last_hour: int
    avg_duration_last_hour: Optional[float]
    last_success_at: Optional[datetime]


class TseSignatureEntry(BaseModel):
    order_id: int
    created: datetime
    status: TseSignatureStatus
    till_id: int
    till_name: str
    till_node_id: int
    till_is_virtual: bool
    tse_id: Optional[int]
    tse_name: Optional[str]
    tse_transaction: Optional[str]
    duration: Optional[float]
    error_message: Optional[str]


class TseMonitor(BaseModel):
    tses: list[TseHealth]
    # orders waiting for a signature whose till has no TSE at all
    unassigned_count: int
    oldest_unassigned_at: Optional[datetime]
    signatures: list[TseSignatureEntry]


class UpdateTse(BaseModel):
    name: str
    ws_url: str
    ws_timeout: float
    password: str
    first_operation: Optional[datetime]


class NewTse(UpdateTse):
    type: TseType
    serial: Optional[str]


class Tse(NewTse):
    node_id: int
    id: int
    status: TseStatus
    hashalgo: Optional[str]
    time_format: Optional[str]
    public_key: Optional[str]
    certificate: Optional[str]
    process_data_encoding: Optional[str]
    tse_description: Optional[str]
    certificate_date: Optional[str]
