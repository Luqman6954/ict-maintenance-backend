"""Combine observed risk factors without treating missing data as healthy."""

CORE_CHECKS = ("HIGH_CPU_USAGE", "HIGH_MEMORY_USAGE", "LOW_DISK_CAPACITY")


def classify_assessment(states, reasons, previous_alerts=()):
    missing = sorted(code for code, state in states.items() if state == "UNKNOWN")
    core_clear = all(states.get(code) == "CLEAR" for code in CORE_CHECKS)
    # Keep a previously detected, uncleared risk when its sensor can no
    # longer be evaluated. Do not reopen or update timestamps for that alert.
    retained = [
        alert for alert in previous_alerts
        if alert["reason_code"] in missing
        and alert["risk_level"] in ("MEDIUM", "HIGH")
    ]
    current_levels = [reason["risk_level"] for reason in reasons]

    if core_clear or current_levels:
        levels = current_levels + [alert["risk_level"] for alert in retained]
        risk = "HIGH" if "HIGH" in levels else "MEDIUM" if "MEDIUM" in levels else "LOW"
        quality = "PARTIAL" if missing else "COMPLETE"
    else:
        risk = "UNKNOWN"
        quality = "INSUFFICIENT"

    if risk == "UNKNOWN":
        message = "Insufficient recent evidence to assign a current risk level. Continue monitoring and check unavailable metrics."
    elif risk == "LOW":
        message = "No elevated risk detected in the measured CPU, memory and storage-capacity checks."
    else:
        message = "Elevated risk identified. Review the observed findings and any previously reported alerts."

    if missing:
        message += " Unmeasured checks are not confirmed healthy."
    if retained:
        message += " Previously reported risks remain unresolved because their checks could not be repeated."

    return risk, {
        "quality": quality,
        "message": message,
        "unassessed_checks": missing,
        "unverified_previous_alerts": retained,
    }
