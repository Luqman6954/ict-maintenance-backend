from datetime import datetime, timedelta, timezone
from app.analytics.hardware_rules import (
    native_storage_rules, cpu_temperature_rule, battery_trend_rule,
)


def test_native_unhealthy_is_high():
    rules = {x["code"]: x for x in native_storage_rules([{
        "storage": {"device": "PhysicalDrive0"},
        "native_health": {"source": "WINDOWS_STORAGE", "status": "collected",
                          "health_status": "UNHEALTHY", "counter_status": "unavailable"}
    }])}
    assert rules["WINDOWS_DISK_HEALTH"]["level"] == "HIGH"
    assert rules["STORAGE_UNCORRECTED_ERRORS"]["state"] == "UNKNOWN"


def test_native_errors_and_wear_are_independent():
    rules = {x["code"]: x for x in native_storage_rules([{
        "storage": {"device": "PhysicalDrive0"},
        "native_health": {"source": "WINDOWS_STORAGE", "status": "collected",
                          "health_status": "HEALTHY", "counter_status": "collected",
                          "read_errors_uncorrected": 3, "write_errors_uncorrected": 0,
                          "wear_percent": 100}
    }])}
    assert rules["WINDOWS_DISK_HEALTH"]["state"] == "CLEAR"
    assert rules["STORAGE_UNCORRECTED_ERRORS"]["level"] == "MEDIUM"
    assert rules["STORAGE_WEAR"]["level"] == "HIGH"


def test_missing_native_health_is_not_clear():
    assert all(x["state"] == "UNKNOWN" for x in native_storage_rules([
        {"storage": {"device": "PhysicalDrive0"}}
    ]))


def test_sustained_cpu_temperature_and_missing_sensor():
    now = datetime.now(timezone.utc)
    samples = [(now - timedelta(seconds=i*30), 96.0) for i in range(4)]
    assert cpu_temperature_rule(samples, True)["level"] == "HIGH"
    assert cpu_temperature_rule(samples, False)["state"] == "UNKNOWN"
    assert cpu_temperature_rule([(now, None)], True)["state"] == "UNKNOWN"


def test_battery_trend_requires_multiple_separated_readings():
    now = datetime.now(timezone.utc)
    recent = [(now - timedelta(minutes=i*10), 71) for i in range(3)]
    baseline = [(now - timedelta(days=2, minutes=i*10), 85) for i in range(3)]
    assert battery_trend_rule(recent, baseline, True)["level"] == "MEDIUM"
    assert battery_trend_rule(recent[:1], baseline, True)["state"] == "UNKNOWN"
    assert battery_trend_rule(recent, baseline, False)["state"] == "UNKNOWN"
