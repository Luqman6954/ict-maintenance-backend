"""Conservative, evidence-based hardware warning rules.

Thresholds are provisional engineering heuristics, not validated failure
probabilities or manufacturer-specific operating limits.
"""
from statistics import median
from math import isfinite


def _finding(code, state, evidence, level=None, title=None, explanation=None,
             recommendation=None):
    return dict(code=code, state=state, evidence=evidence, level=level,
                title=title, explanation=explanation,
                recommendation=recommendation)


def _number(value):
    return type(value) in (int, float) and isfinite(value)


def native_storage_rules(storage):
    native = []
    for item in storage:
        health = item.get("native_health")
        if not isinstance(health, dict):
            health = {}
        device = (item.get("storage") or {}).get("device")
        native.append({"device": device, **health})

    # OS-reported health is not the same as a SMART test result.
    known = [
        x for x in native
        if x.get("source") == "WINDOWS_STORAGE"
        and x.get("status") == "collected"
        and x.get("health_status") in ("HEALTHY", "WARNING", "UNHEALTHY")
    ]
    unhealthy = [x for x in known if x["health_status"] != "HEALTHY"]
    evidence = {
        "disks_reported": len(native),
        "disks_checked": len(known),
        "warnings": [{"device": x["device"], "health_status": x["health_status"]}
                     for x in unhealthy],
    }
    if unhealthy:
        yield _finding(
            "WINDOWS_DISK_HEALTH", "TRIGGERED", evidence,
            "HIGH" if any(x["health_status"] == "UNHEALTHY" for x in unhealthy) else "MEDIUM",
            "Windows storage health warning",
            "Windows reported a degraded or unhealthy disk condition.",
            "Verify backups and arrange technician-led storage diagnostics.",
        )
    else:
        yield _finding("WINDOWS_DISK_HEALTH",
                       "CLEAR" if native and len(known) == len(native) else "UNKNOWN", evidence)

    checked = []
    complete_error_checks = 0
    for x in native:
        if x.get("source") != "WINDOWS_STORAGE" or x.get("counter_status") != "collected":
            continue
        read, write = x.get("read_errors_uncorrected"), x.get("write_errors_uncorrected")
        valid_read = type(read) is int and read >= 0
        valid_write = type(write) is int and write >= 0
        if valid_read and valid_write:
            complete_error_checks += 1
        if valid_read or valid_write:
            checked.append({"device": x["device"],
                            "read_errors_uncorrected": read if valid_read else None,
                            "write_errors_uncorrected": write if valid_write else None})
    errors = [x for x in checked
              if (x["read_errors_uncorrected"] or 0) > 0 or (x["write_errors_uncorrected"] or 0) > 0]
    evidence = {"disks_reported": len(native), "disks_with_complete_counters": complete_error_checks,
                "disks_with_reported_errors": errors}
    if errors:
        yield _finding(
            "STORAGE_UNCORRECTED_ERRORS", "TRIGGERED", evidence, "MEDIUM",
            "Uncorrected storage errors reported",
            "The device reports historical errors it could not correct. The counters do not establish when the errors occurred.",
            "Review drive diagnostics and system events; verify current backups.",
        )
    else:
        yield _finding("STORAGE_UNCORRECTED_ERRORS",
                       "CLEAR" if native and complete_error_checks == len(native) else "UNKNOWN", evidence)

    wear = [
        {"device": x["device"], "wear_percent": x["wear_percent"]}
        for x in native
        if x.get("source") == "WINDOWS_STORAGE"
        and x.get("counter_status") == "collected"
        and _number(x.get("wear_percent"))
        and 0 <= x["wear_percent"] < 255
    ]
    elevated = [x for x in wear if x["wear_percent"] >= 90]
    evidence = {"disks_reported": len(native), "disks_reporting_wear": len(wear),
                "elevated_wear": elevated, "warning_threshold_percent": 90}
    if elevated:
        yield _finding(
            "STORAGE_WEAR", "TRIGGERED", evidence,
            "HIGH" if any(x["wear_percent"] >= 100 for x in elevated) else "MEDIUM",
            "Elevated storage wear",
            "The Windows reliability counter indicates the drive is approaching or has reached its estimated wear limit.",
            "Review vendor diagnostics, verify backups and plan replacement if appropriate.",
        )
    else:
        yield _finding("STORAGE_WEAR",
                       "CLEAR" if native and len(wear) == len(native) else "UNKNOWN", evidence)


def cpu_temperature_rule(observations, fresh):
    valid = [(at, value) for at, value in observations
             if _number(value) and 0 < value <= 150]
    span = (max(at for at, _ in valid) - min(at for at, _ in valid)).total_seconds() if valid else 0
    evidence = {"sample_count": len(valid), "span_seconds": span,
                "warning_celsius": 85, "critical_celsius": 95,
                "window_minutes": 5}
    if not fresh or len(valid) < 3 or span < 60:
        return _finding("CPU_THERMAL_PRESSURE", "UNKNOWN", evidence)
    values = [value for _, value in valid]
    evidence["maximum_celsius"] = max(values)
    evidence["average_celsius"] = round(sum(values) / len(values), 2)
    ratio = sum(value >= 85 for value in values) / len(values)
    evidence["elevated_sample_ratio"] = round(ratio, 3)
    if ratio >= 0.8:
        high = sum(value >= 95 for value in values) / len(values) >= 0.8
        return _finding(
            "CPU_THERMAL_PRESSURE", "TRIGGERED", evidence, "HIGH" if high else "MEDIUM",
            "Sustained elevated CPU temperature",
            "Reported CPU temperature repeatedly exceeded the provisional monitoring threshold.",
            "Inspect cooling, ventilation and workload; check manufacturer-specific temperature limits.",
        )
    return _finding("CPU_THERMAL_PRESSURE", "CLEAR", evidence)


def battery_trend_rule(recent, baseline, fresh):
    def clean(samples):
        return [(at, value) for at, value in samples
                if _number(value) and 0 <= value <= 150]
    recent, baseline = clean(recent), clean(baseline)
    evidence = {"recent_samples": len(recent), "baseline_samples": len(baseline),
                "minimum_drop_percentage_points": 10}
    if not fresh or len(recent) < 3 or len(baseline) < 3:
        return _finding("BATTERY_HEALTH_TREND", "UNKNOWN", evidence)
    recent_span = (max(at for at,_ in recent)-min(at for at,_ in recent)).total_seconds()
    baseline_span = (max(at for at,_ in baseline)-min(at for at,_ in baseline)).total_seconds()
    gap = (min(at for at,_ in recent)-max(at for at,_ in baseline)).total_seconds()
    if recent_span < 900 or baseline_span < 900 or gap < 86400:
        return _finding("BATTERY_HEALTH_TREND", "UNKNOWN", evidence)
    recent_median = median(value for _, value in recent)
    baseline_median = median(value for _, value in baseline)
    drop = baseline_median - recent_median
    evidence.update(recent_median_percent=round(recent_median, 2),
                    baseline_median_percent=round(baseline_median, 2),
                    drop_percentage_points=round(drop, 2))
    if drop >= 10:
        return _finding(
            "BATTERY_HEALTH_TREND", "TRIGGERED", evidence, "MEDIUM",
            "Reported battery capacity declining",
            "Recent reported battery health is substantially below older readings. Calibration or a hardware change may also explain the difference.",
            "Check battery condition, charging behavior and device maintenance history.",
        )
    return _finding("BATTERY_HEALTH_TREND", "CLEAR", evidence)
