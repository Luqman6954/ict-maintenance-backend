from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.agent import Agent
from app.models.telemetry import TelemetrySample
from app.models.system_event import SystemEvent
from app.schemas.telemetry import (
    TelemetryRequest,
    EventEnvelope
)


def validate_collection_time(value: datetime) -> datetime:

    collected_at = value.astimezone(timezone.utc)

    if collected_at > (
        datetime.now(timezone.utc) + timedelta(minutes=5)
    ):
        raise HTTPException(
            422,
            "Collection timestamp is too far in the future"
        )

    return collected_at


def ingest_telemetry(
    db: Session,
    agent: Agent,
    request: TelemetryRequest
):

    if isinstance(request, EventEnvelope):
        return ingest_events(db, agent, request)

    collected_at = validate_collection_time(
        request.data.collected_at
    )

    payload = request.data.model_dump(
        mode="json",
        exclude={"collected_at"}
    )

    existing = db.scalar(
        select(TelemetrySample).where(
            TelemetrySample.agent_id == agent.id,
            TelemetrySample.telemetry_type ==
            request.telemetry_type,
            TelemetrySample.collected_at == collected_at
        )
    )

    if existing:

        if existing.payload != payload:
            raise HTTPException(
                409,
                "Conflicting telemetry with the same timestamp"
            )

        return {
            "status": "success",
            "message": "Telemetry already received",
            "sample_id": str(existing.id),
            "duplicate": True
        }

    sample = TelemetrySample(
        agent_id=agent.id,
        telemetry_type=request.telemetry_type,
        collected_at=collected_at,
        payload=payload
    )

    db.add(sample)
    db.commit()

    return {
        "status": "success",
        "message": "Telemetry received successfully",
        "sample_id": str(sample.id),
        "telemetry_type": sample.telemetry_type,
        "duplicate": False
    }


def ingest_events(
    db: Session,
    agent: Agent,
    request: EventEnvelope
):

    accepted = 0
    duplicates = 0

    for event in request.data:

        occurred_at = validate_collection_time(
            event.occurred_at
        )

        existing = db.scalar(
            select(SystemEvent).where(
                SystemEvent.agent_id == agent.id,
                SystemEvent.event_id == event.event_id
            )
        )

        if existing:

            if (
                existing.event_code != event.event_code
                or existing.source != event.source
                or existing.severity != event.severity
                or existing.occurred_at != occurred_at
            ):
                raise HTTPException(
                    409,
                    "Conflicting event identifier"
                )

            duplicates += 1
            continue

        record = SystemEvent(
            agent_id=agent.id,
            event_id=event.event_id,
            event_code=event.event_code,
            source=event.source,
            severity=event.severity,
            occurred_at=occurred_at
        )

        db.add(record)
        db.flush()

        accepted += 1

    db.commit()

    return {
        "status": "success",
        "message": "System events received",
        "accepted": accepted,
        "duplicates": duplicates
    }


from uuid import UUID
from sqlalchemy import func

from app.models.asset import Asset

from app.schemas.telemetry import (
    TelemetrySampleResponse,
    LatestReading,
    LatestTelemetryResponse,
    TelemetryPage,
    SystemEventResponse,
    SystemEventPage
)


def verify_asset(db: Session, asset_id: UUID):

    if not db.get(Asset, asset_id):
        raise HTTPException(404, "Asset not found")


def build_latest_reading(
    sample: TelemetrySample | None,
    stale_after: int
) -> LatestReading:

    if sample is None:
        return LatestReading(status="MISSING")

    age = max(
        0,
        int(
            (
                datetime.now(timezone.utc)
                - sample.collected_at
            ).total_seconds()
        )
    )

    return LatestReading(
        status="STALE" if age > stale_after else "AVAILABLE",
        age_seconds=age,
        sample=TelemetrySampleResponse.model_validate(sample)
    )


def get_latest_telemetry(
    db: Session,
    asset_id: UUID
) -> LatestTelemetryResponse:

    verify_asset(db, asset_id)

    samples = {}

    for telemetry_type in ("fast", "health"):

        samples[telemetry_type] = db.scalar(
            select(TelemetrySample)
            .join(
                Agent,
                Agent.id == TelemetrySample.agent_id
            )
            .where(
                Agent.asset_id == asset_id,
                TelemetrySample.telemetry_type == telemetry_type
            )
            .order_by(
                TelemetrySample.collected_at.desc(),
                TelemetrySample.id
            )
            .limit(1)
        )

    return LatestTelemetryResponse(
        asset_id=asset_id,
        fast=build_latest_reading(
            samples["fast"], 120
        ),
        health=build_latest_reading(
            samples["health"], 1200
        )
    )


def validate_date_range(
    start: datetime | None,
    end: datetime | None
):

    if start and end and start > end:
        raise HTTPException(
            422,
            "Start timestamp cannot be after end timestamp"
        )


def get_telemetry_history(
    db: Session,
    asset_id: UUID,
    page: int,
    page_size: int,
    telemetry_type: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None
) -> TelemetryPage:

    verify_asset(db, asset_id)
    validate_date_range(start, end)

    filters = [Agent.asset_id == asset_id]

    if telemetry_type:
        filters.append(
            TelemetrySample.telemetry_type == telemetry_type
        )

    if start:
        filters.append(
            TelemetrySample.collected_at >= start
        )

    if end:
        filters.append(
            TelemetrySample.collected_at <= end
        )

    total = db.scalar(
        select(func.count())
        .select_from(TelemetrySample)
        .join(Agent, Agent.id == TelemetrySample.agent_id)
        .where(*filters)
    )

    samples = db.scalars(
        select(TelemetrySample)
        .join(Agent, Agent.id == TelemetrySample.agent_id)
        .where(*filters)
        .order_by(
            TelemetrySample.collected_at.desc(),
            TelemetrySample.id
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return TelemetryPage(
        asset_id=asset_id,
        items=[
            TelemetrySampleResponse.model_validate(sample)
            for sample in samples
        ],
        page=page,
        page_size=page_size,
        total=total
    )


def get_system_events(
    db: Session,
    asset_id: UUID,
    page: int,
    page_size: int,
    severity: str | None = None,
    source: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None
) -> SystemEventPage:

    verify_asset(db, asset_id)
    validate_date_range(start, end)

    filters = [Agent.asset_id == asset_id]

    if severity:
        filters.append(SystemEvent.severity == severity)

    if source:
        filters.append(SystemEvent.source == source)

    if start:
        filters.append(SystemEvent.occurred_at >= start)

    if end:
        filters.append(SystemEvent.occurred_at <= end)

    total = db.scalar(
        select(func.count())
        .select_from(SystemEvent)
        .join(Agent, Agent.id == SystemEvent.agent_id)
        .where(*filters)
    )

    events = db.scalars(
        select(SystemEvent)
        .join(Agent, Agent.id == SystemEvent.agent_id)
        .where(*filters)
        .order_by(
            SystemEvent.occurred_at.desc(),
            SystemEvent.id
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return SystemEventPage(
        asset_id=asset_id,
        items=[
            SystemEventResponse.model_validate(event)
            for event in events
        ],
        page=page,
        page_size=page_size,
        total=total
    )
