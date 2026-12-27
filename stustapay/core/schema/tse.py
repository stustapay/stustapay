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


class TseExportStatus(enum.Enum):
    pending = "pending"
    running = "running"
    done = "done"
    failed = "failed"


class TseExport(BaseModel):
    id: int
    tse_id: int
    status: TseExportStatus
    requested_at: datetime
    is_full: bool
    started_at: Optional[datetime]
    finished_at: Optional[datetime]
    n_bytes: int
    error_message: Optional[str]


class TseExportState(BaseModel):
    latest_export: Optional[TseExport]
    # everything signed before this point in time is part of the stored export, None if there is none
    synced_until: Optional[datetime]
    stored_bytes: int
    # there may be data on the TSE which is not part of the stored export
    needs_sync: bool
