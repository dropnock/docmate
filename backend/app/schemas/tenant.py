from datetime import date
from typing import Literal

from pydantic import BaseModel


class TenantCreate(BaseModel):
    name: str
    slug: str


class TenantOut(BaseModel):
    model_config = {"from_attributes": True}
    id: int
    name: str
    slug: str


class OrgCreate(BaseModel):
    name: str
    type: str  # "digitizing_entity" | "customer"


class OrgOut(BaseModel):
    model_config = {"from_attributes": True}
    id: int
    tenant_id: int
    name: str
    type: str
    realm_slug: str | None = None
    s3_bucket_name: str | None = None
    s3_bucket_status: str | None = None


class ProjectCreate(BaseModel):
    customer_org_id: int
    name: str
    description: str | None = None
    proposed_end_date: date | None = None
    # AQL per class of non-conformity; critical None = zero tolerance.
    critical_aql: float | None = None
    major_aql: float = 1.5
    minor_aql: float = 4.0
    # ISO 2859-1 general inspection level (Table 1 column): set by the
    # digitizing entity only; the customer sees it read-only.
    general_level: Literal["I", "II", "III"] = "II"
    # Whether the customer's QC reviewers may correct a record's data while
    # reviewing it (qc_edit_service). Off by default.
    qc_agents_can_edit: bool = False


class ProjectUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    proposed_end_date: date | None = None
    # Only the AQLs sent are changed; critical_aql null = zero tolerance.
    critical_aql: float | None = None
    major_aql: float | None = None
    minor_aql: float | None = None
    general_level: Literal["I", "II", "III"] | None = None
    qc_agents_can_edit: bool | None = None


class ProjectOut(BaseModel):
    model_config = {"from_attributes": True}
    id: int
    tenant_id: int
    digitizing_org_id: int
    customer_org_id: int
    name: str
    description: str | None
    proposed_end_date: date | None
    s3_bucket_name: str | None
    s3_bucket_status: str
