from fastapi import Depends, HTTPException
from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials
)


device_bearer = HTTPBearer(
    scheme_name="DeviceBearer",
    auto_error=False
)


def get_device_bearer(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        device_bearer
    )
) -> str:

    if not credentials:
        raise HTTPException(
            status_code=401,
            detail="Device credential required",
            headers={"WWW-Authenticate": "Bearer"}
        )

    return credentials.credentials


from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_token
from app.db.session import get_db
from app.models.agent import Agent
from app.models.asset import Asset


def get_current_agent(
    token: str = Depends(get_device_bearer),
    db: Session = Depends(get_db)
) -> Agent:

    unauthorized = HTTPException(
        status_code=401,
        detail="Invalid or revoked device token",
        headers={"WWW-Authenticate": "Bearer"}
    )

    agent = db.scalar(
        select(Agent).where(
            Agent.token_hash == hash_token(token)
        )
    )

    if not agent:
        raise unauthorized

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
        agent is None
        or asset is None
        or agent.revoked_at is not None
        or asset.status == "RETIRED"
    ):
        raise unauthorized

    return agent
