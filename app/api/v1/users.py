from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.api.dependencies import (
    get_current_user,
    require_admin
)
from app.models.user import User
from app.schemas.user import (
    UserCreate,
    UserUpdate,
    UserResponse,
    UserDetail,
    UserPage,
    StaffDirectoryPage
)
from app.services.user_service import (
    create_user,
    list_users,
    get_user_details,
    update_user
)


router = APIRouter(
    prefix="/users",
    tags=["User Management"]
)


@router.get(
    "",
    response_model=UserPage | StaffDirectoryPage
)
def get_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = Query(None, max_length=150),
    is_active: bool | None = None,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return list_users(
        db, actor, page, page_size, search, is_active
    )


@router.post(
    "",
    response_model=UserResponse,
    status_code=201
)
def add_user(
    request: UserCreate,
    actor: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    return create_user(db, request, actor)


@router.get(
    "/{user_id}",
    response_model=UserDetail
)
def get_user(
    user_id: UUID,
    actor: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    return get_user_details(db, user_id)


@router.patch(
    "/{user_id}",
    response_model=UserResponse
)
def edit_user(
    user_id: UUID,
    request: UserUpdate,
    actor: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    return update_user(db, user_id, request, actor)
