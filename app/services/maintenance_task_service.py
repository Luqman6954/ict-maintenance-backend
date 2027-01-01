from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select, func, and_
from sqlalchemy.orm import Session

from app.models.asset import Asset
from app.models.user import User
from app.models.incident import Incident
from app.models.audit_log import AuditLog
from app.models.maintenance_task import MaintenanceTask

from app.schemas.maintenance_task import (
    TaskCreate,
    TaskUpdate,
    TaskComplete,
    TaskResponse,
    TaskDetail,
    TaskPage
)

from app.schemas.user import AuditEntryResponse
from app.services.audit_service import record_audit
from app.services.alert_links import validate_alert


def validate_assignee(
    db: Session,
    user_id: UUID
):

    user = db.get(User, user_id)

    if user is None or not user.is_active:
        raise HTTPException(
            422,
            "Assignee must be an active staff member"
        )


def validate_incident(
    db: Session,
    asset_id: UUID,
    incident_id: UUID | None
):

    if incident_id is None:
        return

    incident = db.get(Incident, incident_id)

    if (
        incident is None
        or incident.asset_id != asset_id
    ):
        raise HTTPException(
            422,
            "Incident does not belong to this asset"
        )


def create_task(
    db: Session,
    request: TaskCreate,
    actor: User
):

    asset = db.get(
        Asset,
        request.asset_id,
        with_for_update=True,
        populate_existing=True
    )

    if asset is None:
        raise HTTPException(404, "Asset not found")

    if asset.status == "RETIRED":
        raise HTTPException(409, "Asset is retired")

    validate_assignee(db, request.assigned_to)

    validate_incident(
        db, asset.id, request.incident_id
    )

    validate_alert(db, asset.id, request.alert_id)

    task = MaintenanceTask(
        **request.model_dump(),
        created_by=actor.id,
        status="PENDING"
    )

    db.add(task)
    db.flush()

    record_audit(
        db=db,
        actor_id=actor.id,
        action="TASK_CREATED",
        entity_type="TASK",
        entity_id=task.id,
        details={
            "asset_id": str(task.asset_id),
            "assigned_to": str(task.assigned_to),
            "priority": task.priority
        }
    )

    db.commit()

    return task


def list_tasks(
    db: Session,
    page: int,
    page_size: int,
    asset_id: UUID | None = None,
    assigned_to: UUID | None = None,
    status: str | None = None,
    priority: str | None = None,
    overdue: bool | None = None
):

    filters = []

    if asset_id:
        filters.append(
            MaintenanceTask.asset_id == asset_id
        )

    if assigned_to:
        filters.append(
            MaintenanceTask.assigned_to == assigned_to
        )

    if status:
        filters.append(
            MaintenanceTask.status == status
        )

    if priority:
        filters.append(
            MaintenanceTask.priority == priority
        )

    if overdue is not None:

        overdue_condition = and_(
            MaintenanceTask.status.in_(
                ["PENDING", "IN_PROGRESS"]
            ),
            MaintenanceTask.due_at <
            datetime.now(timezone.utc)
        )

        filters.append(
            overdue_condition
            if overdue
            else ~overdue_condition
        )

    total = db.scalar(
        select(func.count())
        .select_from(MaintenanceTask)
        .where(*filters)
    )

    tasks = db.scalars(
        select(MaintenanceTask)
        .where(*filters)
        .order_by(
            MaintenanceTask.created_at.desc(),
            MaintenanceTask.id
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return TaskPage(
        items=[
            TaskResponse.model_validate(task)
            for task in tasks
        ],
        page=page,
        page_size=page_size,
        total=total
    )


def get_task(
    db: Session,
    task_id: UUID,
    lock: bool = False
):

    task = db.get(
        MaintenanceTask,
        task_id,
        with_for_update=True if lock else None,
        populate_existing=lock
    )

    if task is None:
        raise HTTPException(404, "Maintenance task not found")

    return task


def get_task_details(
    db: Session,
    task_id: UUID
):

    task = get_task(db, task_id)

    logs = db.scalars(
        select(AuditLog)
        .where(
            AuditLog.entity_type == "TASK",
            AuditLog.entity_id == task.id
        )
        .order_by(AuditLog.created_at.desc(), AuditLog.id)
        .limit(50)
    ).all()

    return TaskDetail(
        **TaskResponse.model_validate(task).model_dump(),
        audit_logs=[
            AuditEntryResponse.model_validate(log)
            for log in logs
        ]
    )


def update_task(
    db: Session,
    task_id: UUID,
    request: TaskUpdate,
    actor: User
):

    task = get_task(
        db, task_id, lock=True
    )

    if task.status in ("COMPLETED", "CANCELLED"):
        raise HTTPException(
            409,
            "Closed maintenance tasks cannot be modified"
        )

    if actor.role != "ADMIN" and actor.id not in (
        task.created_by, task.assigned_to
    ):
        raise HTTPException(
            403, "Task modification not permitted"
        )

    updates = request.model_dump(exclude_unset=True)

    cancellation_reason = updates.pop(
        "cancellation_reason", None
    )

    if (
        task.status == "IN_PROGRESS"
        and updates.get("status") == "PENDING"
    ):
        raise HTTPException(
            409, "Invalid task status transition"
        )

    if "assigned_to" in updates:
        validate_assignee(db, updates["assigned_to"])

    if "incident_id" in updates:
        validate_incident(
            db,
            task.asset_id,
            updates["incident_id"]
        )

    if "alert_id" in updates:
        validate_alert(
            db, task.asset_id, updates["alert_id"]
        )

    changes = {
        field: value
        for field, value in updates.items()
        if getattr(task, field) != value
    }

    if not changes:
        return task

    previous_status = task.status

    for field, value in changes.items():
        setattr(task, field, value)

    if task.status == "CANCELLED":

        task.cancellation_reason = cancellation_reason
        task.cancelled_by = actor.id
        task.cancelled_at = datetime.now(timezone.utc)

    record_audit(
        db=db,
        actor_id=actor.id,
        action="TASK_UPDATED",
        entity_type="TASK",
        entity_id=task.id,
        details={
            "changed_fields": list(changes),
            "previous_status": previous_status,
            "current_status": task.status
        }
    )

    db.commit()

    return task


def complete_task(
    db: Session,
    task_id: UUID,
    request: TaskComplete,
    actor: User
):

    task = get_task(db, task_id, lock=True)

    if task.status != "IN_PROGRESS":
        raise HTTPException(
            409,
            "Only in-progress tasks can be completed"
        )

    if (
        actor.role != "ADMIN"
        and actor.id != task.assigned_to
    ):
        raise HTTPException(
            403,
            "Only the assignee or administrator can complete this task"
        )

    task.diagnosed_fault = request.diagnosed_fault
    task.actions_taken = request.actions_taken
    task.confirmed_outcome = request.confirmed_outcome
    task.fault_confirmed = request.fault_confirmed

    task.completed_by = actor.id
    task.completed_at = datetime.now(timezone.utc)
    task.status = "COMPLETED"

    record_audit(
        db=db,
        actor_id=actor.id,
        action="TASK_COMPLETED",
        entity_type="TASK",
        entity_id=task.id,
        details={
            "fault_confirmed": task.fault_confirmed
        }
    )

    db.commit()

    return task
