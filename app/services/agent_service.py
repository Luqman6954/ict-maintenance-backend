from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select, update, func, case
from sqlalchemy.orm import Session

from app.core.security import generate_token, hash_token
from app.models.agent import Agent
from app.models.asset import Asset
from app.models.enrollment import EnrollmentCredential
from app.models.user import User
from app.schemas.agent import (
    EnrollmentResponse,
    AgentResponse,
    AgentPage
)
from app.services.audit_service import record_audit


ENROLLMENT_MINUTES = 30


def issue_enrollment(
    db: Session,
    asset_id: UUID,
    actor: User
) -> EnrollmentResponse:

    asset = db.get(
        Asset,
        asset_id,
        with_for_update=True,
        populate_existing=True
    )

    if not asset:
        raise HTTPException(404, "Asset not found")

    if asset.status == "RETIRED":
        raise HTTPException(409, "Asset is retired")

    existing = db.scalar(
        select(Agent).where(
            Agent.asset_id == asset_id,
            Agent.revoked_at.is_(None)
        )
    )

    if existing:
        raise HTTPException(
            409,
            "Asset already has an active agent"
        )

    now = datetime.now(timezone.utc)

    db.execute(
        update(EnrollmentCredential)
        .where(
            EnrollmentCredential.asset_id == asset_id,
            EnrollmentCredential.used_at.is_(None),
            EnrollmentCredential.revoked_at.is_(None)
        )
        .values(revoked_at=now)
    )

    code = generate_token()

    credential = EnrollmentCredential(
        asset_id=asset.id,
        created_by=actor.id,
        credential_hash=hash_token(code),
        expires_at=now + timedelta(minutes=ENROLLMENT_MINUTES)
    )

    db.add(credential)
    db.flush()

    record_audit(
        db=db,
        actor_id=actor.id,
        action="ENROLLMENT_ISSUED",
        entity_type="ASSET",
        entity_id=asset.id,
        details={
            "credential_id": str(credential.id)
        }
    )

    db.commit()

    return EnrollmentResponse(
        asset_id=asset.id,
        enrollment_code=code,
        expires_at=credential.expires_at
    )


def build_agent_response(
    agent: Agent,
    status: str
) -> AgentResponse:

    return AgentResponse(
        id=agent.id,
        device_id=agent.device_id,
        asset_id=agent.asset_id,
        hostname=agent.hostname,
        operating_system=agent.operating_system,
        os_version=agent.os_version,
        architecture=agent.architecture,
        agent_version=agent.agent_version,
        last_seen_at=agent.last_seen_at,
        enrolled_at=agent.enrolled_at,
        revoked_at=agent.revoked_at,
        status=status
    )


def list_agents(
    db: Session,
    page: int,
    page_size: int,
    status: str | None = None,
    asset_id: UUID | None = None
) -> AgentPage:

    now = datetime.now(timezone.utc)

    agent_state = case(
        (Agent.revoked_at.is_not(None), "REVOKED"),
        (Agent.last_seen_at.is_(None), "OFFLINE"),
        (
            Agent.last_seen_at >= now - timedelta(minutes=2),
            "ONLINE"
        ),
        (
            Agent.last_seen_at >= now - timedelta(minutes=5),
            "STALE"
        ),
        else_="OFFLINE"
    )

    filters = []

    if status:
        filters.append(agent_state == status)

    if asset_id:
        filters.append(Agent.asset_id == asset_id)

    total = db.scalar(
        select(func.count())
        .select_from(Agent)
        .where(*filters)
    )

    rows = db.execute(
        select(Agent, agent_state)
        .where(*filters)
        .order_by(Agent.enrolled_at.desc(), Agent.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return AgentPage(
        items=[
            build_agent_response(agent, state)
            for agent, state in rows
        ],
        page=page,
        page_size=page_size,
        total=total
    )


def revoke_agent(
    db: Session,
    agent_id: UUID,
    actor: User
) -> AgentResponse:

    agent = db.get(Agent, agent_id)

    if not agent:
        raise HTTPException(404, "Agent not found")

    db.get(
        Asset,
        agent.asset_id,
        with_for_update=True
    )

    agent = db.get(
        Agent,
        agent_id,
        with_for_update=True,
        populate_existing=True
    )

    if agent.revoked_at is None:

        agent.revoked_at = datetime.now(timezone.utc)

        record_audit(
            db=db,
            actor_id=actor.id,
            action="AGENT_REVOKED",
            entity_type="ASSET",
            entity_id=agent.asset_id,
            details={
                "agent_id": str(agent.id)
            }
        )

        db.commit()

    return build_agent_response(agent, "REVOKED")


from sqlalchemy.exc import IntegrityError

from app.schemas.agent import (
    AgentRegisterRequest,
    AgentRegisterResponse
)


def register_agent(
    db: Session,
    request: AgentRegisterRequest,
    bearer_token: str
) -> AgentRegisterResponse:

    credential_hash = hash_token(bearer_token)

    # Returning device: authenticate existing device token.
    agent = db.scalar(
        select(Agent).where(
            Agent.token_hash == credential_hash
        )
    )

    if agent:

        asset = db.get(
            Asset,
            agent.asset_id,
            with_for_update=True,
            populate_existing=True
        )

        agent = db.get(
            Agent,
            agent.id,
            with_for_update=True,
            populate_existing=True
        )

        if (
            agent.revoked_at is not None
            or asset.status == "RETIRED"
            or agent.device_id != request.device_id
        ):
            raise HTTPException(
                401,
                "Device authorization failed"
            )

        agent.hostname = request.computer_name
        agent.operating_system = request.operating_system
        agent.os_version = request.os_version
        agent.architecture = request.architecture
        agent.agent_version = request.agent_version
        agent.last_seen_at = datetime.now(timezone.utc)

        db.commit()

        return AgentRegisterResponse(
            agent_id=agent.id,
            asset_id=asset.id
        )

    # First registration: validate enrollment credential.
    enrollment = db.scalar(
        select(EnrollmentCredential).where(
            EnrollmentCredential.credential_hash == credential_hash
        )
    )

    if not enrollment:
        raise HTTPException(
            401,
            "Invalid device or enrollment credential"
        )

    # Lock the asset before consuming its enrollment credential.
    asset = db.get(
        Asset,
        enrollment.asset_id,
        with_for_update=True,
        populate_existing=True
    )

    enrollment = db.get(
        EnrollmentCredential,
        enrollment.id,
        with_for_update=True,
        populate_existing=True
    )

    now = datetime.now(timezone.utc)

    if (
        enrollment.used_at is not None
        or enrollment.revoked_at is not None
        or enrollment.expires_at <= now
    ):
        raise HTTPException(
            401,
            "Enrollment credential is expired or invalid"
        )

    if asset.status == "RETIRED":
        raise HTTPException(409, "Asset is retired")

    existing = db.scalar(
        select(Agent).where(
            Agent.revoked_at.is_(None),
            (
                (Agent.asset_id == asset.id)
                | (Agent.device_id == request.device_id)
            )
        ).limit(1)
    )

    if existing:
        raise HTTPException(
            409,
            "Asset or device already has an active enrollment"
        )

    device_token = generate_token()

    agent = Agent(
        device_id=request.device_id,
        asset_id=asset.id,
        hostname=request.computer_name,
        operating_system=request.operating_system,
        os_version=request.os_version,
        architecture=request.architecture,
        agent_version=request.agent_version,
        token_hash=hash_token(device_token),
        last_seen_at=now
    )

    enrollment.used_at = now

    try:
        db.add(agent)
        db.commit()

    except IntegrityError as exc:
        db.rollback()

        if getattr(exc.orig, "sqlstate", None) == "23505":
            raise HTTPException(
                409,
                "Device enrollment conflict"
            ) from exc

        raise

    return AgentRegisterResponse(
        agent_id=agent.id,
        asset_id=asset.id,
        device_token=device_token
    )


from app.schemas.agent import HeartbeatRequest


def process_heartbeat(
    db: Session,
    agent: Agent,
    request: HeartbeatRequest
):

    if request.device_id != agent.device_id:
        raise HTTPException(
            403,
            "Device identity mismatch"
        )

    now = datetime.now(timezone.utc)

    agent.last_seen_at = now

    db.commit()

    return {
        "status": "success",
        "message": "Heartbeat received",
        "agent_id": str(agent.id),
        "timestamp": now.isoformat()
    }
