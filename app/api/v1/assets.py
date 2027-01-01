from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_admin
from app.db.session import get_db
from app.models.user import User

from app.schemas.asset import (
    AssetCreate,
    AssetUpdate,
    AssetResponse,
    AssetPage,
    AssetStatus,
    AssetHistoryResponse
)

from app.services.asset_service import (
    create_asset,
    list_assets,
    get_asset,
    update_asset,
    get_asset_history
)


router = APIRouter(
    prefix="/assets",
    tags=["Asset Management"]
)


@router.get("", response_model=AssetPage)
def assets(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = Query(None, max_length=150),
    status: AssetStatus | None = None,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return list_assets(
        db, page, page_size, search, status
    )


@router.post(
    "",
    response_model=AssetResponse,
    status_code=201
)
def register_asset(
    request: AssetCreate,
    actor: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    return create_asset(db, request, actor)


@router.get("/{asset_id}", response_model=AssetResponse)
def asset_details(
    asset_id: UUID,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return get_asset(db, asset_id)


@router.patch("/{asset_id}", response_model=AssetResponse)
def edit_asset(
    asset_id: UUID,
    request: AssetUpdate,
    actor: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    return update_asset(db, asset_id, request, actor)


@router.get(
    "/{asset_id}/history",
    response_model=AssetHistoryResponse
)
def asset_history(
    asset_id: UUID,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return get_asset_history(db, asset_id)
