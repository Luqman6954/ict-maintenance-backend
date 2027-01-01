import re

from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select, update, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_token

from app.models.agent import Agent
from app.models.asset import Asset
from app.models.enrollment import EnrollmentCredential
from app.models.registration_request import RegistrationRequest
from app.models.user import User

from app.schemas.registration_request import (
    RegistrationRequestCreate,
    RegistrationDecision,
    RegistrationStatusResponse,
    RegistrationRequestResponse,
    RegistrationRequestPage
)

from app.services.audit_service import record_audit


REGISTRATION_EXPIRY_HOURS = 24


def validate_registration_token(token: str):

    if not re.fullmatch(r"[A-Za-z0-9_-]{64}", token):

        raise HTTPException(
            401,
            "Invalid registration credential"
        )


def build_status_response(registration):

    return RegistrationStatusResponse.model_validate(
        registration,
        from_attributes=True
    )


def expire_requests(db: Session):

    now = datetime.now(timezone.utc)

    db.execute(
        update(RegistrationRequest)
        .where(
            RegistrationRequest.status == "PENDING",
            RegistrationRequest.expires_at <= now
        )
        .values(status="EXPIRED")
    )


def handle_conflict(db, error):

    db.rollback()

    if getattr(error.orig, "sqlstate", None) == "23505":

        raise HTTPException(
            409,
            "Registration or asset identity conflict"
        ) from error

    raise error


def submit_registration(
    db: Session,
    request: RegistrationRequestCreate,
    registration_token: str
):

    validate_registration_token(registration_token)

    device_token = request.device_token.get_secret_value()

    if registration_token == device_token:

        raise HTTPException(
            422,
            "Registration and device credentials must be different"
        )

    registration_hash = hash_token(registration_token)
    device_hash = hash_token(device_token)

    now = datetime.now(timezone.utc)

    # A repeated submission returns the original request.
    existing = db.scalar(
        select(RegistrationRequest)
        .where(
            RegistrationRequest.request_token_hash ==
            registration_hash
        )
        .with_for_update()
    )

    if existing:

        if (
            existing.device_id != request.device_id
            or existing.device_token_hash != device_hash
        ):

            raise HTTPException(
                409,
                "Registration credential conflict"
            )

        if (
            existing.status == "PENDING"
            and existing.expires_at <= now
        ):

            existing.status = "EXPIRED"

        db.commit()

        return build_status_response(existing)

    # Do not create duplicate enrollments for active devices.
    active_agent = db.scalar(
        select(Agent).where(
            Agent.device_id == request.device_id,
            Agent.revoked_at.is_(None)
        )
    )

    if active_agent:

        raise HTTPException(
            409,
            "Device already has an active registration"
        )

    # Expired requests must not prevent new requests.
    pending = db.scalar(
        select(RegistrationRequest)
        .where(
            RegistrationRequest.device_id == request.device_id,
            RegistrationRequest.status == "PENDING"
        )
        .with_for_update()
    )

    if pending:

        if pending.expires_at <= now:

            pending.status = "EXPIRED"
            db.flush()

        else:

            raise HTTPException(
                409,
                "Device already has a pending registration"
            )

    registration = RegistrationRequest(
        device_id=request.device_id,
        device_name=request.device_name,
        computer_name=request.computer_name,
        location=request.location,
        manufacturer=request.manufacturer,
        model=request.model,
        processor=request.processor,
        ram_gb=request.ram_gb,
        operating_system=request.operating_system,
        os_version=request.os_version,
        architecture=request.architecture,
        agent_version=request.agent_version,
        request_token_hash=registration_hash,
        device_token_hash=device_hash,
        status="PENDING",
        expires_at=now + timedelta(
            hours=REGISTRATION_EXPIRY_HOURS
        )
    )

    try:

        db.add(registration)
        db.commit()

    except IntegrityError as error:

        handle_conflict(db, error)

    return build_status_response(registration)


def get_registration_status(
    db: Session,
    registration_token: str
):

    validate_registration_token(registration_token)

    registration = db.scalar(
        select(RegistrationRequest)
        .where(
            RegistrationRequest.request_token_hash ==
            hash_token(registration_token)
        )
        .with_for_update()
    )

    if registration is None:

        raise HTTPException(
            401,
            "Invalid registration credential"
        )

    now = datetime.now(timezone.utc)

    if (
        registration.status == "PENDING"
        and registration.expires_at <= now
    ):

        registration.status = "EXPIRED"

    if registration.status == "APPROVED":

        agent = db.get(Agent, registration.agent_id)
        asset = db.get(Asset, registration.asset_id)

        if (
            agent is None
            or asset is None
            or agent.revoked_at is not None
            or asset.status == "RETIRED"
        ):

            raise HTTPException(
                403,
                "Device authorization is no longer active"
            )

    db.commit()

    return build_status_response(registration)


def list_registration_requests(
    db: Session,
    page: int,
    page_size: int,
    status: str | None = None
):

    expire_requests(db)

    filters = []

    if status:

        filters.append(
            RegistrationRequest.status == status
        )

    total = db.scalar(
        select(func.count())
        .select_from(RegistrationRequest)
        .where(*filters)
    )

    registrations = db.scalars(
        select(RegistrationRequest)
        .where(*filters)
        .order_by(
            RegistrationRequest.created_at.desc(),
            RegistrationRequest.id
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    result = RegistrationRequestPage(
        items=[
            RegistrationRequestResponse.model_validate(item)
            for item in registrations
        ],
        page=page,
        page_size=page_size,
        total=total
    )

    db.commit()

    return result


def decide_registration(
    db: Session,
    registration_id: UUID,
    decision: RegistrationDecision,
    actor: User
):

    if actor.role != "ADMIN":

        raise HTTPException(
            403,
            "Administrator access required"
        )

    registration = db.get(
        RegistrationRequest,
        registration_id,
        with_for_update=True
    )

    if registration is None:

        raise HTTPException(
            404,
            "Registration request not found"
        )

    if registration.status != "PENDING":

        raise HTTPException(
            409,
            "Registration request has already been processed"
        )

    now = datetime.now(timezone.utc)

    if registration.expires_at <= now:

        registration.status = "EXPIRED"

        db.commit()

        raise HTTPException(
            409,
            "Registration request has expired"
        )

    # Administrator rejects the request.
    if decision.decision == "REJECTED":

        registration.status = "REJECTED"
        registration.decided_by = actor.id
        registration.decided_at = now
        registration.decision_reason = decision.reason

        record_audit(
            db=db,
            actor_id=actor.id,
            action="REGISTRATION_REJECTED",
            entity_type="REGISTRATION_REQUEST",
            entity_id=registration.id,
            details={"reason": decision.reason}
        )

        db.commit()

        return RegistrationRequestResponse.model_validate(
            registration
        )

    # Administrator approves the request.
    existing_agent = db.scalar(
        select(Agent).where(
            Agent.device_id == registration.device_id,
            Agent.revoked_at.is_(None)
        )
    )

    if existing_agent:

        raise HTTPException(
            409,
            "Device already has an active agent"
        )

    try:

        if decision.asset_id:

            asset = db.get(
                Asset,
                decision.asset_id,
                with_for_update=True
            )

            if asset is None:

                raise HTTPException(
                    404,
                    "Asset not found"
                )

            if asset.status == "RETIRED":

                raise HTTPException(
                    409,
                    "Cannot register a retired asset"
                )

            active_agent = db.scalar(
                select(Agent).where(
                    Agent.asset_id == asset.id,
                    Agent.revoked_at.is_(None)
                )
            )

            if active_agent:

                raise HTTPException(
                    409,
                    "Asset already has an active agent"
                )

        else:

            asset = Asset(
                asset_tag=decision.asset_tag,
                name=registration.device_name,
                location=registration.location,
                manufacturer=registration.manufacturer,
                model=registration.model,
                operating_system=registration.operating_system,
                status="ACTIVE"
            )

            db.add(asset)
            db.flush()

            record_audit(
                db=db,
                actor_id=actor.id,
                action="ASSET_CREATED",
                entity_type="ASSET",
                entity_id=asset.id,
                details={
                    "source": "AGENT_REGISTRATION",
                    "registration_id": str(registration.id)
                }
            )

        # Disable unused manual enrollment credentials.
        db.execute(
            update(EnrollmentCredential)
            .where(
                EnrollmentCredential.asset_id == asset.id,
                EnrollmentCredential.used_at.is_(None),
                EnrollmentCredential.revoked_at.is_(None)
            )
            .values(revoked_at=now)
        )

        agent = Agent(
            device_id=registration.device_id,
            asset_id=asset.id,
            hostname=registration.computer_name,
            operating_system=registration.operating_system,
            os_version=registration.os_version,
            architecture=registration.architecture,
            agent_version=registration.agent_version,
            token_hash=registration.device_token_hash,
            last_seen_at=None
        )

        db.add(agent)
        db.flush()

        registration.status = "APPROVED"
        registration.asset_id = asset.id
        registration.agent_id = agent.id
        registration.decided_by = actor.id
        registration.decided_at = now
        registration.decision_reason = decision.reason

        record_audit(
            db=db,
            actor_id=actor.id,
            action="REGISTRATION_APPROVED",
            entity_type="ASSET",
            entity_id=asset.id,
            details={
                "registration_id": str(registration.id),
                "agent_id": str(agent.id)
            }
        )

        db.commit()

    except IntegrityError as error:

        handle_conflict(db, error)

    return RegistrationRequestResponse.model_validate(
        registration
    )
