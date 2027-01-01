from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select, update, func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.user import User
from app.models.audit_log import AuditLog
from app.models.auth_session import AuthSession
from app.schemas.user import (
    UserCreate,
    UserUpdate,
    UserResponse,
    UserPage,
    UserDetail,
    StaffDirectoryEntry,
    StaffDirectoryPage,
    AuditEntryResponse
)
from app.services.audit_service import record_audit


def create_user(
    db: Session,
    request: UserCreate,
    actor: User
) -> User:

    actor = db.get(
        User,
        actor.id,
        with_for_update=True,
        populate_existing=True
    )

    if not actor or not actor.is_active or actor.role != "ADMIN":
        raise HTTPException(403, "Administrator access required")

    email = request.email.lower()

    existing = db.scalar(
        select(User).where(User.email == email)
    )

    if existing:
        raise HTTPException(409, "Email already registered")

    user = User(
        full_name=request.full_name,
        email=email,
        password_hash=hash_password(
            request.password.get_secret_value()
        ),
        role=request.role,
        is_active=True
    )

    try:
        db.add(user)
        db.flush()

        record_audit(
            db=db,
            actor_id=actor.id,
            action="USER_CREATED",
            entity_type="USER",
            entity_id=user.id,
            details={"role": user.role}
        )

        db.commit()

    except IntegrityError as exc:
        db.rollback()

        if getattr(exc.orig, "sqlstate", None) == "23505":
            raise HTTPException(
                409,
                "User already exists"
            ) from exc

        raise

    return user


def list_users(
    db: Session,
    actor: User,
    page: int,
    page_size: int,
    search: str | None = None,
    is_active: bool | None = None
):

    filters = []

    if actor.role == "TECHNICIAN":

        if is_active is not None:
            raise HTTPException(403, "Filter not permitted")

        filters.append(User.is_active.is_(True))

        if search:
            filters.append(
                User.full_name.icontains(search, autoescape=True)
            )

    else:

        if is_active is not None:
            filters.append(User.is_active == is_active)

        if search:
            filters.append(
                or_(
                    User.full_name.icontains(search, autoescape=True),
                    User.email.icontains(search, autoescape=True)
                )
            )

    total = db.scalar(
        select(func.count())
        .select_from(User)
        .where(*filters)
    )

    users = db.scalars(
        select(User)
        .where(*filters)
        .order_by(User.full_name, User.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    if actor.role == "TECHNICIAN":

        return StaffDirectoryPage(
            items=[
                StaffDirectoryEntry.model_validate(user)
                for user in users
            ],
            page=page,
            page_size=page_size,
            total=total
        )

    return UserPage(
        items=[
            UserResponse.model_validate(user)
            for user in users
        ],
        page=page,
        page_size=page_size,
        total=total
    )


def get_user_details(
    db: Session,
    user_id: UUID
) -> UserDetail:

    user = db.get(User, user_id)

    if not user:
        raise HTTPException(404, "User not found")

    logs = db.scalars(
        select(AuditLog)
        .where(
            AuditLog.entity_type == "USER",
            AuditLog.entity_id == user_id
        )
        .order_by(AuditLog.created_at.desc(), AuditLog.id)
        .limit(20)
    ).all()

    return UserDetail(
        **UserResponse.model_validate(user).model_dump(),
        audit_logs=[
            AuditEntryResponse.model_validate(log)
            for log in logs
        ]
    )


def update_user(
    db: Session,
    user_id: UUID,
    request: UserUpdate,
    actor: User
) -> User:

    # Serialize administrative changes.
    admins = db.scalars(
        select(User)
        .where(
            User.role == "ADMIN",
            User.is_active.is_(True)
        )
        .order_by(User.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).all()

    if actor.id not in {admin.id for admin in admins}:
        raise HTTPException(403, "Administrator access required")

    user = db.get(
        User,
        user_id,
        with_for_update=True,
        populate_existing=True
    )

    if not user:
        raise HTTPException(404, "User not found")

    updates = request.model_dump(exclude_unset=True)

    changes = {
        field: {
            "old": getattr(user, field),
            "new": value
        }
        for field, value in updates.items()
        if getattr(user, field) != value
    }

    if actor.id == user.id and (
        "role" in changes or "is_active" in changes
    ):
        raise HTTPException(
            409,
            "You cannot change your own role or account status"
        )

    if not changes:
        return user

    for field, change in changes.items():
        setattr(user, field, change["new"])

    if "role" in changes or "is_active" in changes:

        db.execute(
            update(AuthSession)
            .where(
                AuthSession.user_id == user.id,
                AuthSession.revoked_at.is_(None)
            )
            .values(revoked_at=datetime.now(timezone.utc))
        )

    record_audit(
        db=db,
        actor_id=actor.id,
        action="USER_UPDATED",
        entity_type="USER",
        entity_id=user.id,
        details=changes
    )

    db.commit()

    return user
