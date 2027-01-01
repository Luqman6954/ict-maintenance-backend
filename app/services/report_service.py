from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException

from sqlalchemy import (
    select,
    func,
    case,
    and_,
    cast,
    literal
)

from sqlalchemy.dialects.postgresql import JSONPATH
from sqlalchemy.orm import Session

from app.models.asset import Asset
from app.models.agent import Agent
from app.models.incident import Incident
from app.models.maintenance_task import MaintenanceTask
from app.models.telemetry import TelemetrySample
from app.models.risk_assessment import RiskAssessment
from app.models.risk_alert import RiskAlert


def count_records(db, model, *filters):

    return db.scalar(
        select(func.count())
        .select_from(model)
        .where(*filters)
    )


def group_counts(db, column, *filters):

    rows = db.execute(
        select(column, func.count())
        .where(*filters)
        .group_by(column)
    ).all()

    return {
        str(value): count
        for value, count in rows
    }


def validate_asset(db, asset_id):

    if asset_id and db.get(Asset, asset_id) is None:
        raise HTTPException(404, "Asset not found")


def report_period(start, end, default_days, max_days):

    end = end or datetime.now(timezone.utc)

    start = start or (
        end - timedelta(days=default_days)
    )

    if start >= end:
        raise HTTPException(422, "Invalid report date range")

    if end - start > timedelta(days=max_days):
        raise HTTPException(
            422,
            f"Report range cannot exceed {max_days} days"
        )

    return start, end


def utc_string(value):

    if value is None:
        return None

    return value.astimezone(timezone.utc).isoformat()


def agent_status_counts(
    db: Session,
    asset_id: UUID | None = None
):

    now = datetime.now(timezone.utc)

    state = case(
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

    if asset_id:
        filters.append(Agent.asset_id == asset_id)

    counts = {
        "ONLINE": 0,
        "STALE": 0,
        "OFFLINE": 0,
        "REVOKED": 0
    }

    counts.update(
        group_counts(db, state, *filters)
    )

    return counts


def current_risk_counts(db: Session):

    now = datetime.now(timezone.utc)

    latest = (
        select(
            RiskAssessment.asset_id,
            RiskAssessment.risk_level,
            RiskAssessment.assessed_at,

            func.row_number().over(
                partition_by=RiskAssessment.asset_id,
                order_by=(
                    RiskAssessment.assessed_at.desc(),
                    RiskAssessment.id.desc()
                )
            ).label("row_number")
        )
        .subquery()
    )

    effective_risk = case(

        (
            latest.c.assessed_at.is_(None),
            "UNKNOWN"
        ),

        (
            latest.c.assessed_at <
            now - timedelta(minutes=2),
            "UNKNOWN"
        ),

        else_=latest.c.risk_level
    )

    rows = db.execute(
        select(effective_risk, func.count(Asset.id))
        .select_from(Asset)
        .outerjoin(
            latest,
            and_(
                latest.c.asset_id == Asset.id,
                latest.c.row_number == 1
            )
        )
        .where(Asset.status != "RETIRED")
        .group_by(effective_risk)
    ).all()

    counts = {
        "LOW": 0,
        "MEDIUM": 0,
        "HIGH": 0,
        "UNKNOWN": 0
    }

    counts.update(dict(rows))

    return counts


def get_dashboard_overview(db: Session):

    return {

        "assets": {
            "total": count_records(db, Asset),
            "by_status": group_counts(
                db, Asset.status
            )
        },

        "agents": {
            "total": count_records(db, Agent),
            "by_status": agent_status_counts(db)
        },

        "risk": current_risk_counts(db),

        "incidents": {
            "total": count_records(db, Incident),
            "by_status": group_counts(
                db, Incident.status
            )
        },

        "maintenance_tasks": {
            "total": count_records(db, MaintenanceTask),

            "by_status": group_counts(
                db, MaintenanceTask.status
            ),

            "overdue": count_records(
                db,
                MaintenanceTask,
                MaintenanceTask.status.in_(
                    ["PENDING", "IN_PROGRESS"]
                ),
                MaintenanceTask.due_at <
                datetime.now(timezone.utc)
            )
        },

        "alerts": {
            "total": count_records(db, RiskAlert),
            "by_status": group_counts(
                db, RiskAlert.status
            )
        },

        "generated_at": utc_string(
            datetime.now(timezone.utc)
        )
    }


def get_maintenance_report(
    db: Session,
    asset_id=None,
    start=None,
    end=None,
    fault_confirmed=None
):

    validate_asset(db, asset_id)

    start, end = report_period(
        start, end, 30, 365
    )

    incident_scope = []
    task_scope = []

    if asset_id:
        incident_scope.append(
            Incident.asset_id == asset_id
        )

        task_scope.append(
            MaintenanceTask.asset_id == asset_id
        )

    reported = [
        *incident_scope,
        Incident.reported_at >= start,
        Incident.reported_at <= end
    ]

    created_tasks = [
        *task_scope,
        MaintenanceTask.created_at >= start,
        MaintenanceTask.created_at <= end
    ]

    resolved = [
        *incident_scope,
        Incident.status == "RESOLVED",
        Incident.resolved_at >= start,
        Incident.resolved_at <= end
    ]

    completed = [
        *task_scope,
        MaintenanceTask.status == "COMPLETED",
        MaintenanceTask.completed_at >= start,
        MaintenanceTask.completed_at <= end
    ]

    if fault_confirmed is not None:

        resolved.append(
            Incident.fault_confirmed == fault_confirmed
        )

        completed.append(
            MaintenanceTask.fault_confirmed == fault_confirmed
        )

    recurring = db.execute(

        select(
            Incident.asset_id,
            Incident.category,
            func.count().label("fault_count")
        )

        .where(
            *incident_scope,
            Incident.status == "RESOLVED",
            Incident.fault_confirmed.is_(True),
            Incident.resolved_at >= start,
            Incident.resolved_at <= end
        )

        .group_by(
            Incident.asset_id,
            Incident.category
        )

        .having(func.count() >= 2)

        .order_by(
            func.count().desc(),
            Incident.asset_id,
            Incident.category
        )

        .limit(100)

    ).all()

    return {

        "asset_id": asset_id,

        "period": {
            "start": utc_string(start),
            "end": utc_string(end)
        },

        "incidents": {

            "reported": count_records(
                db, Incident, *reported
            ),

            "by_current_status": group_counts(
                db, Incident.status, *reported
            ),

            "resolved": count_records(
                db, Incident, *resolved
            ),

            "confirmed_faults": count_records(
                db,
                Incident,
                *resolved,
                Incident.fault_confirmed.is_(True)
            )
        },

        "maintenance_tasks": {

            "created": count_records(
                db, MaintenanceTask, *created_tasks
            ),

            "by_current_status": group_counts(
                db,
                MaintenanceTask.status,
                *created_tasks
            ),

            "completed": count_records(
                db, MaintenanceTask, *completed
            ),

            "confirmed_faults": count_records(
                db,
                MaintenanceTask,
                *completed,
                MaintenanceTask.fault_confirmed.is_(True)
            )
        },

        "recurring_confirmed_faults": [

            {
                "asset_id": str(asset_id),
                "category": category,
                "fault_count": count
            }
            for asset_id, category, count in recurring

        ],

        "outcome_filter": fault_confirmed,

        "data_note": (
            "Development records may include simulated maintenance. "
            "These counts are not validated prediction outcomes."
        )
    }


def get_monitoring_report(
    db: Session,
    asset_id=None,
    start=None,
    end=None
):

    validate_asset(db, asset_id)

    start, end = report_period(
        start, end, 1, 30
    )

    filters = [
        TelemetrySample.collected_at >= start,
        TelemetrySample.collected_at <= end
    ]

    if asset_id:
        filters.append(Agent.asset_id == asset_id)

    samples = db.execute(

        select(
            TelemetrySample.telemetry_type,
            func.count(),
            func.min(TelemetrySample.collected_at),
            func.max(TelemetrySample.collected_at)
        )

        .join(
            Agent,
            Agent.id == TelemetrySample.agent_id
        )

        .where(*filters)

        .group_by(
            TelemetrySample.telemetry_type
        )

    ).all()

    coverage = {

        "fast": {
            "samples": 0,
            "first_sample": None,
            "last_sample": None
        },

        "health": {
            "samples": 0,
            "first_sample": None,
            "last_sample": None
        }
    }

    for kind, count, first, last in samples:

        coverage[kind] = {
            "samples": count,
            "first_sample": utc_string(first),
            "last_sample": utc_string(last)
        }

    sample = TelemetrySample

    has_disk_usage = func.jsonb_path_exists(
        sample.payload,
        cast(
            literal(
                '$.disk_capacity[*].usage_percent '
                '? (@.type() == "number")'
            ),
            JSONPATH
        )
    )

    has_smart = func.jsonb_path_exists(
        sample.payload,
        cast(
            literal(
                '$.storage_health[*].smart_health.smart_passed '
                '? (@.type() == "boolean")'
            ),
            JSONPATH
        )
    )

    missing = db.execute(

        select(

            func.count().filter(
                sample.telemetry_type == "fast",
                sample.payload["cpu"]["usage_percent"]
                .as_float().is_(None)
            ).label("missing_cpu"),

            func.count().filter(
                sample.telemetry_type == "fast",
                sample.payload["memory"]["ram"]["usage_percent"]
                .as_float().is_(None)
            ).label("missing_memory"),

            func.count().filter(
                sample.telemetry_type == "fast",
                ~has_disk_usage
            ).label("missing_disk_capacity"),

            func.count().filter(
                sample.telemetry_type == "health",
                sample.payload["battery_health"]["health_percent"]
                .as_float().is_(None)
            ).label("missing_battery_health"),

            func.count().filter(
                sample.telemetry_type == "health",
                ~has_smart
            ).label("missing_smart")

        )

        .select_from(sample)

        .join(Agent, Agent.id == sample.agent_id)

        .where(*filters)

    ).one()

    return {

        "asset_id": asset_id,

        "period": {
            "start": utc_string(start),
            "end": utc_string(end)
        },

        "agents_by_current_status": agent_status_counts(
            db, asset_id
        ),

        "telemetry": coverage,

        "missing_metric_samples": dict(
            missing._mapping
        ),

        "configured_intervals_seconds": {
            "fast": 30,
            "health": 600,
            "heartbeat": 60
        },

        "collection_reliability_percent": None,

        "reliability_note": (
            "Reliable connected-time measurement requires "
            "historical heartbeat or availability records. "
            "Current report shows observed sample coverage only."
        )
    }


def get_analytics_report(db: Session):

    methods = db.execute(

        select(
            RiskAssessment.method,
            RiskAssessment.method_version,
            func.count()
        )

        .group_by(
            RiskAssessment.method,
            RiskAssessment.method_version
        )

        .order_by(
            RiskAssessment.method,
            RiskAssessment.method_version
        )

    ).all()

    return {

        "total_assessments": count_records(
            db, RiskAssessment
        ),

        "historical_risk_distribution": group_counts(
            db, RiskAssessment.risk_level
        ),

        "current_asset_risk_distribution": current_risk_counts(
            db
        ),

        "methods": [
            {
                "method": method,
                "version": version,
                "assessment_count": count
            }

            for method, version, count in methods
        ],

        "alerts": {

            "total": count_records(db, RiskAlert),

            "by_status": group_counts(
                db, RiskAlert.status
            )
        },

        "recorded_confirmed_incidents": count_records(
            db,
            Incident,
            Incident.status == "RESOLVED",
            Incident.fault_confirmed.is_(True)
        ),

        "evaluation": {
            "status": "NOT_EVALUATED",
            "trained_ml_model": (
                "Isolation Forest (per-device workload baseline)"
                if any(method == "HYBRID" for method, _, _ in methods)
                else None
            ),
            "hybrid_assessments": sum(
                count for method, _, count in methods if method == "HYBRID"
            ),
            "precision": None,
            "recall": None,
            "f1_score": None,
            "confusion_matrix": None,
            "limitation": (
                "A real labelled evaluation dataset has not "
                "yet been established. Development records "
                "must not be used to claim predictive accuracy."
            )
        }
    }
