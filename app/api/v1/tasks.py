from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.user import User

from app.schemas.maintenance_task import (
    TaskCreate,
    TaskUpdate,
    TaskComplete,
    TaskResponse,
    TaskDetail,
    TaskPage,
    TaskStatus,
    TaskPriority
)

from app.services.maintenance_task_service import (
    create_task,
    list_tasks,
    get_task_details,
    update_task,
    complete_task
)


router = APIRouter(
    prefix="/tasks",
    tags=["Maintenance Tasks"]
)


@router.get("", response_model=TaskPage)
def tasks(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    asset_id: UUID | None = None,
    assigned_to: UUID | None = None,
    status: TaskStatus | None = None,
    priority: TaskPriority | None = None,
    overdue: bool | None = None,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return list_tasks(
        db, page, page_size, asset_id,
        assigned_to, status, priority, overdue
    )


@router.post(
    "",
    response_model=TaskResponse,
    status_code=201
)
def add_task(
    request: TaskCreate,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return create_task(db, request, actor)


@router.get(
    "/{task_id}",
    response_model=TaskDetail
)
def task_details(
    task_id: UUID,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return get_task_details(db, task_id)


@router.patch(
    "/{task_id}",
    response_model=TaskResponse
)
def edit_task(
    task_id: UUID,
    request: TaskUpdate,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return update_task(
        db, task_id, request, actor
    )


@router.post(
    "/{task_id}/complete",
    response_model=TaskResponse
)
def complete(
    task_id: UUID,
    request: TaskComplete,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return complete_task(
        db, task_id, request, actor
    )
