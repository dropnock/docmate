"""Project details and the quality settings set up with them, audited.

The AQLs set here are the project's settings for lots and inspections from
now on. Each customer sample and outgoing inspection keeps its own copy of
the plan it was started with (Lot.class_plan / LotInspection.class_plan),
so changing them mid-project never changes an earlier verdict.
"""
from datetime import date
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.aql import AQLConfig, GeneralLevel
from app.models.audit_log import AuditAction, AuditEntityType
from app.models.notification import NotificationKind
from app.models.project import Project
from app.models.user import User
from app.services import aql_service, audit_service, notification_service

PROJECT_FIELDS = ("name", "description", "proposed_end_date")
AQL_FIELDS = ("critical_aql", "major_aql", "minor_aql", "general_level", "qc_agents_can_edit")


def _plain(v: Any) -> Any:
    return v.isoformat() if isinstance(v, date) else v


async def log_created(
    db: AsyncSession, *, project: Project, config: AQLConfig, user_id: int, tenant_id: int,
) -> None:
    await audit_service.write_event(
        db,
        tenant_id=tenant_id,
        entity_type=AuditEntityType.project,
        entity_id=project.id,
        action=AuditAction.created,
        performed_by=user_id,
        new_value={
            "name": project.name,
            "description": project.description,
            "customer_org_id": project.customer_org_id,
            "proposed_end_date": _plain(project.proposed_end_date),
            "critical_aql": config.critical_aql,
            "major_aql": config.normal_aql,
            "minor_aql": config.minor_aql,
            "general_level": GeneralLevel(config.general_level or GeneralLevel.II).value,
            "qc_agents_can_edit": bool(config.qc_agents_can_edit),
        },
    )


async def update_project(
    db: AsyncSession,
    *,
    project: Project,
    fields: dict[str, Any],
    aql_updates: dict[str, Any],
    user_id: int,
    tenant_id: int,
) -> Project:
    """Apply an edit: one settings_changed event with the project fields that
    changed (old and new), and the AQL changes as aql_service.update_config's
    own event. The general inspection level and whether QC reviewers may
    correct data are the digitizing entity's to set (the customer only sees
    them), so a change to either notifies the project's supervisors on both
    sides."""
    old_value: dict[str, Any] = {}
    new_value: dict[str, Any] = {}
    for field in PROJECT_FIELDS:
        if field not in fields:
            continue
        value = fields[field]
        if getattr(project, field) == value:
            continue
        old_value[field] = _plain(getattr(project, field))
        new_value[field] = _plain(value)
        setattr(project, field, value)
    if new_value:
        await audit_service.write_event(
            db,
            tenant_id=tenant_id,
            entity_type=AuditEntityType.project,
            entity_id=project.id,
            action=AuditAction.settings_changed,
            performed_by=user_id,
            old_value=old_value,
            new_value=new_value,
        )
    aql_updates = {k: v for k, v in aql_updates.items() if not (k == "qc_agents_can_edit" and v is None)}
    if aql_updates:
        config = await aql_service.get_config(db, project.id)
        old_level = config.general_level if config else None
        old_can_edit = bool(config.qc_agents_can_edit) if config else None
        config = await aql_service.update_config(
            db, project_id=project.id, updates=dict(aql_updates), user_id=user_id, tenant_id=tenant_id,
        )
        if old_level is not None and config.general_level != old_level:
            actor = await db.get(User, user_id)
            await notification_service.notify_project_supervisors(
                db, project=project, kind=NotificationKind.general_level_changed, actor_id=user_id,
                message=(
                    f"{actor.full_name if actor else 'The digitizing team'} changed {project.name}'s general "
                    f"inspection level from {GeneralLevel(old_level).value} to "
                    f"{GeneralLevel(config.general_level).value}. It applies to lots inspected from now on."
                ),
            )
        if old_can_edit is not None and bool(config.qc_agents_can_edit) != old_can_edit:
            actor = await db.get(User, user_id)
            who = actor.full_name if actor else "The digitizing team"
            await notification_service.notify_project_supervisors(
                db, project=project, kind=NotificationKind.qc_edit_setting_changed, actor_id=user_id,
                message=(
                    f"{who} {'allowed' if config.qc_agents_can_edit else 'stopped'} QC reviewers "
                    f"{'to correct' if config.qc_agents_can_edit else 'from correcting'} record data on "
                    f"{project.name}."
                    + (" Their changes are shown to the QC supervisor when the lot is reviewed."
                       if config.qc_agents_can_edit else "")
                ),
            )
    return project
