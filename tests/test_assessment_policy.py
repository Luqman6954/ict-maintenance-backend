from app.analytics.assessment_policy import classify_assessment


CORE_CLEAR = {
    "HIGH_CPU_USAGE": "CLEAR",
    "HIGH_MEMORY_USAGE": "CLEAR",
    "LOW_DISK_CAPACITY": "CLEAR",
    "SMART_FAILURE": "UNKNOWN",
}


def test_normal_observed_components_allow_partial_low():
    risk, summary = classify_assessment(CORE_CLEAR, [])
    assert risk == "LOW"
    assert summary["quality"] == "PARTIAL"
    assert summary["unassessed_checks"] == ["SMART_FAILURE"]


def test_missing_core_measurement_is_not_low():
    risk, summary = classify_assessment(
        {**CORE_CLEAR, "LOW_DISK_CAPACITY": "UNKNOWN"}, []
    )
    assert risk == "UNKNOWN"
    assert summary["quality"] == "INSUFFICIENT"


def test_confirmed_warning_takes_priority():
    risk, summary = classify_assessment(
        {**CORE_CLEAR, "SMART_FAILURE": "TRIGGERED"},
        [{"risk_level": "HIGH"}],
    )
    assert risk == "HIGH"
    assert summary["quality"] == "COMPLETE"


def test_unverified_previous_alert_prevents_false_low():
    alert = {"reason_code": "SMART_FAILURE", "risk_level": "HIGH", "title": "SMART failure"}
    risk, summary = classify_assessment(CORE_CLEAR, [], [alert])
    assert risk == "HIGH"
    assert summary["unverified_previous_alerts"] == [alert]


def test_cleared_sensor_does_not_retain_previous_risk():
    alert = {"reason_code": "SMART_FAILURE", "risk_level": "HIGH"}
    risk, summary = classify_assessment(
        {**CORE_CLEAR, "SMART_FAILURE": "CLEAR"}, [], [alert]
    )
    assert risk == "LOW"
    assert not summary["unverified_previous_alerts"]
