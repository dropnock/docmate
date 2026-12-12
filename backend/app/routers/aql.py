from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import check_project_access, get_current_user, require_roles
from app.models.project import Project
from app.models.aql import AQLStatus, GeneralLevel
from app.schemas.aql import AQLConfigOut, AQLConfigUpdate
from app.services import aql_service, defect_class_service
from app.services.aql_service import compute_sample_size, get_current_aql_level

router = APIRouter(prefix="/api", tags=["aql"])


@router.get("/projects/{project_id}/aql", response_model=AQLConfigOut | dict)
async def get_aql_status(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    project = await db.get(Project, project_id)
    check_project_access(project, current_user)
    config = await aql_service.get_config(db, project_id)
    if not config:
        return {"status": "not_configured"}
    current_level = await get_current_aql_level(db, project_id)
    return AQLConfigOut(
        current_status=config.current_status.value,
        current_aql_level=current_level,
        consecutive_passes=config.consecutive_passes,
        consecutive_failures=config.consecutive_failures,
        normal_aql=config.normal_aql,
        tightened_aql=config.tightened_aql,
        reduced_aql=config.reduced_aql,
        passes_to_reduce=config.passes_to_reduce,
        failures_to_tighten=config.failures_to_tighten,
        sampling_mode=config.sampling_mode.value,
        general_level=config.general_level.value,
        critical_aql=config.critical_aql,
        major_aql=config.normal_aql,
        minor_aql=config.minor_aql,
        error_classes=defect_class_service.error_classes_of(config),
        qc_agents_can_edit=bool(config.qc_agents_can_edit),
    )


@router.patch("/projects/{project_id}/aql", response_model=AQLConfigOut)
async def update_aql_config(
    project_id: int,
    body: AQLConfigUpdate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(require_roles("customer_supervisor", "admin")),
):
    project = await db.get(Project, project_id)
    check_project_access(project, current_user)
    updates = body.model_dump(exclude_unset=True)
    if "general_level" in updates:
        raise HTTPException(
            status_code=403,
            detail="The general inspection level is set by the digitizing team in the project's settings",
        )
    if "qc_agents_can_edit" in updates:
        raise HTTPException(
            status_code=403,
            detail="Whether QC reviewers may correct data is set by the digitizing team in the project's settings",
        )
    config = await aql_service.update_config(
        db,
        project_id=project_id,
        updates=updates,
        user_id=current_user.id,
        tenant_id=current_user._tenant_id,
    )
    await db.commit()
    current_level = await get_current_aql_level(db, project_id)
    return AQLConfigOut(
        current_status=config.current_status.value,
        current_aql_level=current_level,
        consecutive_passes=config.consecutive_passes,
        consecutive_failures=config.consecutive_failures,
        normal_aql=config.normal_aql,
        tightened_aql=config.tightened_aql,
        reduced_aql=config.reduced_aql,
        passes_to_reduce=config.passes_to_reduce,
        failures_to_tighten=config.failures_to_tighten,
        sampling_mode=config.sampling_mode.value,
        general_level=config.general_level.value,
        critical_aql=config.critical_aql,
        major_aql=config.normal_aql,
        minor_aql=config.minor_aql,
        error_classes=defect_class_service.error_classes_of(config),
        qc_agents_can_edit=bool(config.qc_agents_can_edit),
    )


@router.get("/aql/sample-size")
async def calc_sample_size(
    batch_size: int,
    aql_level: float = 1.5,
    inspection_level: Literal["normal", "tightened", "reduced"] = "normal",
    general_level: Literal["I", "II", "III"] = "II",
    current_user=Depends(get_current_user),
):
    size, acceptance = compute_sample_size(
        batch_size, aql_level, AQLStatus(inspection_level), GeneralLevel(general_level),
    )
    return {
        "sample_size": min(size, batch_size) if batch_size > 0 else 0,
        "acceptance_number": acceptance,
        "aql_level": aql_level,
        "inspection_level": inspection_level,
        "general_level": general_level,
    }


@router.get("/aql/class-plan")
async def calc_class_plan(
    lot_size: int,
    major_aql: float,
    minor_aql: float,
    critical_aql: float | None = None,
    inspection_level: Literal["normal", "tightened", "reduced"] = "normal",
    general_level: Literal["I", "II", "III"] = "II",
    current_user=Depends(get_current_user),
):
    """Preview of the single sample and per-class Ac/Re a lot of lot_size
    would get (aql_service.class_plans); omit critical_aql for zero
    tolerance."""
    if lot_size < 1:
        return {"sample_size": 0, "classes": {}}
    return aql_service.class_plans(
        lot_size,
        {"critical": critical_aql, "major": major_aql, "minor": minor_aql},
        AQLStatus(inspection_level),
        GeneralLevel(general_level),
    )
