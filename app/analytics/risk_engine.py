import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models.asset import Asset
from app.models.agent import Agent
from app.models.telemetry import TelemetrySample
from app.models.system_event import SystemEvent
from app.models.incident import Incident
from app.models.risk_assessment import RiskAssessment
from app.models.risk_alert import RiskAlert


from app.analytics.assessment_policy import classify_assessment


from app.analytics.hardware_rules import (
    native_storage_rules, cpu_temperature_rule, battery_trend_rule,
)


from app.analytics.ml_service import assess_workload, unavailable


METHOD_VERSION = "rules-1.2"
logger = logging.getLogger(__name__)


def nested_value(data, *keys):

    for key in keys:

        if not isinstance(data, dict):
            return None

        data = data.get(key)

    return data


def evaluate_asset(
    db: Session,
    asset_id
):

    asset = db.get(
        Asset,
        asset_id,
        with_for_update=True,
        populate_existing=True
    )

    if asset is None or asset.status == "RETIRED":
        return None

    now = datetime.now(timezone.utc)
    history_start = now - timedelta(days=7)

    reasons = []
    coverage = {}
    states = {}

    def rule(
        code,
        state,
        evidence,
        level=None,
        title=None,
        explanation=None,
        recommendation=None
    ):

        states[code] = state

        coverage[code] = {
            "state": state,
            "evidence": evidence
        }

        if state == "TRIGGERED":

            reasons.append({
                "code": code,
                "risk_level": level,
                "title": title,
                "explanation": explanation,
                "recommendation": recommendation,
                "evidence": evidence
            })

    agent = db.scalar(
        select(Agent).where(
            Agent.asset_id == asset.id,
            Agent.revoked_at.is_(None)
        )
    )

    fast_samples = []
    latest_fast = None
    latest_health = None

    if agent:

        fast_samples = db.scalars(
            select(TelemetrySample)
            .where(
                TelemetrySample.agent_id == agent.id,
                TelemetrySample.telemetry_type == "fast",
                TelemetrySample.collected_at >=
                now - timedelta(minutes=5),
                TelemetrySample.collected_at <= now
            )
            .order_by(
                TelemetrySample.collected_at.desc()
            )
        ).all()

        latest_fast = db.scalar(
            select(TelemetrySample)
            .where(
                TelemetrySample.agent_id == agent.id,
                TelemetrySample.telemetry_type == "fast",
                TelemetrySample.collected_at <= now
            )
            .order_by(TelemetrySample.collected_at.desc())
            .limit(1)
        )

        latest_health = db.scalar(
            select(TelemetrySample)
            .where(
                TelemetrySample.agent_id == agent.id,
                TelemetrySample.telemetry_type == "health",
                TelemetrySample.collected_at <= now
            )
            .order_by(TelemetrySample.collected_at.desc())
            .limit(1)
        )

    fast_fresh = (
        latest_fast is not None
        and latest_fast.collected_at >=
        now - timedelta(minutes=2)
    )

    health_fresh = (
        latest_health is not None
        and latest_health.collected_at >=
        now - timedelta(minutes=20)
    )

    coverage["fast_telemetry_fresh"] = fast_fresh
    coverage["health_telemetry_fresh"] = health_fresh

    # CPU and RAM utilization trends.
    for code, path, title, recommendation in (
        (
            "HIGH_CPU_USAGE",
            ("cpu", "usage_percent"),
            "Sustained high CPU utilization",
            "Inspect resource-intensive processes and workload."
        ),
        (
            "HIGH_MEMORY_USAGE",
            ("memory", "ram", "usage_percent"),
            "Sustained high memory utilization",
            "Review memory usage and investigate workload pressure."
        )
    ):

        observations = []

        for sample in fast_samples:

            value = nested_value(
                sample.payload, *path
            )

            if isinstance(value, (int, float)):

                observations.append(
                    (sample.collected_at, value)
                )

        span_seconds = 0

        if observations:

            timestamps = [
                item[0] for item in observations
            ]

            span_seconds = (
                max(timestamps) - min(timestamps)
            ).total_seconds()

        evidence = {
            "sample_count": len(observations),
            "span_seconds": span_seconds,
            "window_minutes": 5,
            "threshold_percent": 90
        }

        if (
            not fast_fresh
            or len(observations) < 6
            or span_seconds < 180
        ):

            rule(code, "UNKNOWN", evidence)
            continue

        values = [
            item[1] for item in observations
        ]

        high_ratio = sum(
            value >= 90 for value in values
        ) / len(values)

        evidence["average_percent"] = round(
            sum(values) / len(values), 2
        )

        evidence["high_sample_ratio"] = round(
            high_ratio, 3
        )

        if high_ratio >= 0.8:

            rule(
                code,
                "TRIGGERED",
                evidence,
                "MEDIUM",
                title,
                "Repeated high utilization was observed "
                "during the monitoring window.",
                recommendation
            )

        else:
            rule(code, "CLEAR", evidence)

    # Temperature evidence is only accepted when a collector actually
    # reports CPU temperature. No substitution of ACPI zone readings.
    rule(**cpu_temperature_rule(
        [(sample.collected_at, nested_value(sample.payload, "cpu", "temperature_celsius"))
         for sample in fast_samples],
        fast_fresh,
    ))

    # Battery degradation.
    battery_health = (
        nested_value(
            latest_health.payload,
            "battery_health",
            "health_percent"
        )
        if health_fresh
        else None
    )

    if not isinstance(battery_health, (int, float)):

        rule(
            "BATTERY_DEGRADATION",
            "UNKNOWN",
            {"health_percent": None}
        )

    elif battery_health < 60:

        rule(
            "BATTERY_DEGRADATION",
            "TRIGGERED",
            {"health_percent": battery_health},
            "MEDIUM",
            "Battery degradation detected",
            "Reported full-charge capacity is below "
            "60% of design capacity.",
            "Inspect battery condition and plan replacement "
            "if reduced runtime affects operations."
        )

    else:

        rule(
            "BATTERY_DEGRADATION",
            "CLEAR",
            {"health_percent": battery_health}
        )

    # Compare multiple recent readings with an older baseline, using
    # the same reported capacity units/design capacity and agent.
    # No trend is inferred from a single reading.
    recent_battery = []
    baseline_battery = []
    battery = latest_health.payload.get("battery_health") if health_fresh else None
    if isinstance(battery, dict):
        design = battery.get("design_capacity")
        unit = battery.get("capacity_unit")
        if isinstance(design, (int, float)) and design > 0 and unit:
            for group, lower, upper in (
                (recent_battery, now - timedelta(hours=1), now),
                (baseline_battery, history_start, now - timedelta(hours=25)),
            ):
                samples = db.scalars(
                    select(TelemetrySample).where(
                        TelemetrySample.agent_id == agent.id,
                        TelemetrySample.telemetry_type == "health",
                        TelemetrySample.collected_at >= lower,
                        TelemetrySample.collected_at <= upper,
                    ).order_by(TelemetrySample.collected_at.desc()).limit(24)
                ).all()
                for sample in samples:
                    observed = sample.payload.get("battery_health")
                    if (isinstance(observed, dict)
                        and observed.get("design_capacity") == design
                        and observed.get("capacity_unit") == unit):
                        group.append((sample.collected_at, observed.get("health_percent")))

    rule(**battery_trend_rule(recent_battery, baseline_battery, health_fresh))

    # Storage capacity.
    disks = (
        latest_fast.payload.get("disk_capacity")
        if fast_fresh
        else None
    ) or []

    capacities = [
        disk.get("usage_percent")
        for disk in disks
        if isinstance(
            disk.get("usage_percent"),
            (int, float)
        )
    ]

    if capacities and max(capacities) >= 90:

        maximum = max(capacities)

        rule(
            "LOW_DISK_CAPACITY",
            "TRIGGERED",
            {"maximum_usage_percent": maximum},
            "HIGH" if maximum >= 95 else "MEDIUM",
            "Low available storage capacity",
            "One or more monitored disks are nearly full.",
            "Review storage utilization and remove or archive "
            "unnecessary data with authorization."
        )

    elif capacities and len(capacities) == len(disks):

        rule(
            "LOW_DISK_CAPACITY",
            "CLEAR",
            {"maximum_usage_percent": max(capacities)}
        )

    else:

        rule("LOW_DISK_CAPACITY", "UNKNOWN", {})

    # SMART storage-health indicators.
    storage = (
        latest_health.payload.get("storage_health")
        if health_fresh
        else None
    ) or []

    smart_results = [
        nested_value(disk, "smart_health", "smart_passed")
        for disk in storage
    ]

    if any(result is False for result in smart_results):

        rule(
            "SMART_FAILURE",
            "TRIGGERED",
            {
                "failed_disks": sum(
                    result is False
                    for result in smart_results
                )
            },
            "HIGH",
            "Storage SMART warning",
            "SMART reported a failed health assessment.",
            "Verify backups and arrange technician-led "
            "storage diagnostics."
        )

    elif smart_results and all(
        result is True for result in smart_results
    ):

        rule(
            "SMART_FAILURE",
            "CLEAR",
            {"checked_disks": len(smart_results)}
        )

    else:

        rule(
            "SMART_FAILURE", "UNKNOWN",
            {
                "health_telemetry_fresh": health_fresh,
                "disks_reported": len(storage),
                "checked_disks": sum(
                    result is True or result is False
                    for result in smart_results
                ),
                "unavailable_disk_checks": [
                    {
                        "device": nested_value(disk, "storage", "device"),
                        "status": nested_value(disk, "smart_health", "status"),
                    }
                    for disk, result in zip(storage, smart_results)
                    if result is None
                ],
            }
        )

    # Independent native diagnostics. A Windows health result never
    # replaces an actual SMART test or sets SMART_FAILURE to CLEAR.
    for finding in native_storage_rules(storage):
        rule(**finding)

    # Storage-specific errors from the Windows System log.
    storage_sources = (
        "disk", "ntfs", "microsoft-windows-ntfs", "storahci", "stornvme",
        "storport", "microsoft-windows-storage-storport",
        "microsoft-windows-storage-classpnp", "iastora", "iastorac", "iastorvd",
    )
    storage_errors = db.scalar(
        select(func.count())
        .select_from(SystemEvent)
        .join(Agent, Agent.id == SystemEvent.agent_id)
        .where(
            Agent.asset_id == asset.id,
            func.lower(SystemEvent.source).in_(storage_sources),
            SystemEvent.severity.in_(["ERROR", "CRITICAL"]),
            SystemEvent.occurred_at >= history_start,
            SystemEvent.occurred_at <= now,
        )
    )
    if storage_errors >= 2:
        rule(
            "RECURRING_STORAGE_ERRORS", "TRIGGERED",
            {"reported_errors": storage_errors, "window_days": 7},
            "MEDIUM",
            "Repeated storage-related system errors",
            "Multiple storage or file-system errors were recorded in the system log.",
            "Inspect the system events, storage devices and controller; verify backups.",
        )
    else:
        rule("RECURRING_STORAGE_ERRORS", "UNKNOWN",
             {"reported_errors": storage_errors, "window_days": 7})

    # Recorded system errors.
    event_count = db.scalar(
        select(func.count())
        .select_from(SystemEvent)
        .join(Agent, Agent.id == SystemEvent.agent_id)
        .where(
            Agent.asset_id == asset.id,
            SystemEvent.severity.in_(
                ["ERROR", "CRITICAL"]
            ),
            SystemEvent.occurred_at >= history_start,
            SystemEvent.occurred_at <= now
        )
    )

    if event_count >= 3:

        rule(
            "RECURRING_SYSTEM_ERRORS",
            "TRIGGERED",
            {"reported_errors": event_count, "window_days": 7},
            "MEDIUM",
            "Repeated system errors",
            "Multiple system errors were recorded recently.",
            "Review the associated fault events."
        )

    else:

        # Complete event collection is not yet verified.
        rule(
            "RECURRING_SYSTEM_ERRORS",
            "UNKNOWN",
            {"reported_errors": event_count}
        )

    # Technician-confirmed incidents.
    confirmed_incidents = db.scalar(
        select(func.count())
        .select_from(Incident)
        .where(
            Incident.asset_id == asset.id,
            Incident.status == "RESOLVED",
            Incident.fault_confirmed.is_(True),
            Incident.resolved_at >= history_start,
            Incident.resolved_at <= now
        )
    )

    if confirmed_incidents >= 3:

        rule(
            "RECURRING_CONFIRMED_FAULTS",
            "TRIGGERED",
            {
                "confirmed_incidents": confirmed_incidents,
                "window_days": 7
            },
            "MEDIUM",
            "Recurring confirmed faults",
            "Technicians have confirmed repeated faults recently.",
            "Review maintenance history and recurring causes."
        )

    else:

        rule(
            "RECURRING_CONFIRMED_FAULTS",
            "CLEAR",
            {"confirmed_incidents": confirmed_incidents}
        )

    # Model errors must not prevent collection of ordinary rule-based risks.
    try:
        with db.begin_nested():
            ml_finding = assess_workload(
                db, agent.id if agent else None, now, fast_fresh
            )
    except Exception as error:
        logger.warning("Workload model unavailable: %s", type(error).__name__)
        ml_finding = unavailable("MODEL_ERROR")

    rule(**ml_finding)
    ml_scored = ml_finding["evidence"]["scored"]

    # Partial evidence can establish a preliminary LOW risk for the
    # observed core checks, but not confirm unmeasured hardware is healthy.
    missing = [code for code, state in states.items() if state == "UNKNOWN"]
    previous_alerts = []

    if missing:
        previous_alerts = [
            {
                "reason_code": alert.reason_code,
                "risk_level": alert.risk_level,
                "title": alert.title,
            }
            for alert in db.scalars(
                select(RiskAlert).where(
                    RiskAlert.asset_id == asset.id,
                    RiskAlert.cleared_at.is_(None),
                    RiskAlert.reason_code.in_(missing),
                )
            ).all()
        ]

    risk_level, summary = classify_assessment(
        states, reasons, previous_alerts
    )
    coverage["assessment_summary"] = summary

    assessment = RiskAssessment(
        asset_id=asset.id,
        risk_level=risk_level,
        method="HYBRID" if ml_scored else "RULE_BASED",
        method_version="hybrid-1.0" if ml_scored else METHOD_VERSION,
        reasons=reasons,
        coverage=coverage,
        observation_start=history_start,
        observation_end=now,
        assessed_at=now
    )

    db.add(assessment)
    db.flush()

    reconcile_alerts(
        db, assessment, reasons, states, now
    )

    db.commit()

    return assessment


def reconcile_alerts(
    db,
    assessment,
    reasons,
    states,
    now
):

    existing = db.scalars(
        select(RiskAlert).where(
            RiskAlert.asset_id == assessment.asset_id,
            RiskAlert.cleared_at.is_(None)
        )
    ).all()

    active = {
        alert.reason_code: alert
        for alert in existing
    }

    for reason in reasons:

        code = reason["code"]
        alert = active.get(code)

        if alert is None:

            alert = RiskAlert(
                asset_id=assessment.asset_id,
                opened_assessment_id=assessment.id,
                latest_assessment_id=assessment.id,
                reason_code=code,
                risk_level=reason["risk_level"],
                title=reason["title"],
                explanation=reason["explanation"],
                recommendation=reason["recommendation"],
                evidence=reason["evidence"],
                status="OPEN",
                last_detected_at=now
            )

            db.add(alert)

        else:

            alert.latest_assessment_id = assessment.id
            alert.risk_level = reason["risk_level"]
            alert.explanation = reason["explanation"]
            alert.recommendation = reason["recommendation"]
            alert.evidence = reason["evidence"]
            alert.last_detected_at = now

    # Clear alerts only when observations establish
    # that the triggering condition is no longer present.
    for code, alert in active.items():

        if states.get(code) == "CLEAR":

            alert.status = "CLEARED"
            alert.cleared_at = now
            alert.latest_assessment_id = assessment.id
