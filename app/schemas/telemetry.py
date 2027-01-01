from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    AwareDatetime
)


Percent = Annotated[float, Field(ge=0, le=100)]
NonNegative = Annotated[float, Field(ge=0)]
Counter = Annotated[int, Field(ge=0)]
Text = Annotated[str, Field(max_length=500)]


class MetricModel(BaseModel):

    model_config = ConfigDict(
        extra="ignore",
        allow_inf_nan=False
    )


class SystemInfo(MetricModel):

    status: Text | None = None
    computer_name: Text | None = None
    operating_system: Text | None = None
    os_release: Text | None = None
    os_version: Text | None = None
    os_build: Text | int | None = None
    architecture: Text | None = None
    processor: Text | None = None
    manufacturer: Text | None = None
    model: Text | None = None


class CPUFrequency(MetricModel):

    current_mhz: NonNegative | None = None
    min_mhz: NonNegative | None = None
    max_mhz: NonNegative | None = None


class CoreTemperature(MetricModel):

    core: Text
    temperature_celsius: float | None = None


class CPUInfo(MetricModel):

    processor: Text | None = None
    physical_cores: Counter | None = None
    logical_cores: Counter | None = None
    usage_percent: Percent | None = None
    frequency: CPUFrequency | None = None
    temperature_celsius: float | None = None
    temperature_source: Text | None = None
    core_temperatures_celsius: list[CoreTemperature] | None = Field(
        default=None, max_length=512
    )


class RAMInfo(MetricModel):

    total_gb: NonNegative | None = None
    available_gb: NonNegative | None = None
    used_gb: NonNegative | None = None
    usage_percent: Percent | None = None


class SwapInfo(MetricModel):

    total_gb: NonNegative | None = None
    used_gb: NonNegative | None = None
    free_gb: NonNegative | None = None
    usage_percent: Percent | None = None


class MemoryInfo(MetricModel):

    ram: RAMInfo | None = None
    swap: SwapInfo | None = None


class BatteryStatus(MetricModel):

    status: Text | None = None
    percent: Percent | None = None
    power_plugged: bool | None = None
    seconds_left: int | None = None


class NetworkInfo(MetricModel):

    interface: Text
    is_up: bool | None = None
    speed_mbps: int | None = None
    bytes_sent: Counter | None = None
    bytes_received: Counter | None = None
    packets_sent: Counter | None = None
    packets_received: Counter | None = None
    errors_in: Counter | None = None
    errors_out: Counter | None = None
    drops_in: Counter | None = None
    drops_out: Counter | None = None


class DiskActivity(MetricModel):

    device: Text
    model: Text | None = None
    read_count: Counter | None = None
    write_count: Counter | None = None
    read_bytes: Counter | None = None
    write_bytes: Counter | None = None
    read_time_ms: Counter | None = None
    write_time_ms: Counter | None = None
    busy_time_ms: Counter | None = None


class DiskRates(MetricModel):

    device: Text
    read_speed_mb_per_sec: NonNegative | None = None
    write_speed_mb_per_sec: NonNegative | None = None
    read_iops: NonNegative | None = None
    write_iops: NonNegative | None = None
    busy_percent: Percent | None = None


class DiskCapacity(MetricModel):

    device: Text
    total_bytes: Counter | None = None
    used_bytes: Counter | None = None
    free_bytes: Counter | None = None
    usage_percent: Percent | None = None


class BatteryHealth(MetricModel):

    status: Text | None = None
    full_charge_capacity: NonNegative | None = None
    design_capacity: NonNegative | None = None
    capacity_unit: Text | None = None
    health_percent: NonNegative | None = None
    cycle_count: Counter | None = None


class StorageInfo(MetricModel):

    device: Text
    name: Text | None = None
    model: Text | None = None
    size: Text | int | None = None
    rotational: bool | None = None
    interface: Text | None = None


class SMARTAttribute(MetricModel):

    id: Counter | None = None
    name: Text | None = None
    value: Counter | None = None
    worst: Counter | None = None
    threshold: Counter | None = None
    raw_value: Counter | None = None
    when_failed: Text | None = None


class SMARTHealth(MetricModel):

    device: Text
    model: Text | None = None
    protocol: Text | None = None
    smart_passed: bool | None = None
    temperature_celsius: float | None = None
    power_on_hours: Counter | None = None
    attributes: list[SMARTAttribute] | None = Field(
        default=None, max_length=512
    )
    smartctl_exit_status: int | None = None
    status: Text | None = None


class NativeStorageHealth(MetricModel):

    source: Literal["WINDOWS_STORAGE"]
    status: Literal["collected", "unavailable"] | None = None
    health_status: Literal["HEALTHY", "WARNING", "UNHEALTHY"] | None = None
    counter_status: Literal["collected", "unavailable"] | None = None
    operational_status: list[Text] | None = Field(default=None, max_length=32)
    temperature_celsius: float | None = None
    power_on_hours: Counter | None = None
    wear_percent: NonNegative | None = None
    read_errors_uncorrected: Counter | None = None
    write_errors_uncorrected: Counter | None = None


class StorageHealth(MetricModel):

    storage: StorageInfo
    smart_health: SMARTHealth | None = None
    native_health: NativeStorageHealth | None = None


class FastTelemetry(MetricModel):

    collected_at: AwareDatetime
    system: SystemInfo | None = None
    cpu: CPUInfo | None
    memory: MemoryInfo | None
    battery: BatteryStatus | None = None
    network: list[NetworkInfo] | None = Field(
        default=None, max_length=256
    )
    disk_activity: list[DiskActivity] | None = Field(
        default=None, max_length=128
    )
    disk_rates: list[DiskRates] | None = Field(
        default=None, max_length=128
    )
    disk_capacity: list[DiskCapacity] | None = Field(
        default=None, max_length=128
    )


class HealthTelemetry(MetricModel):

    collected_at: AwareDatetime
    battery_health: BatteryHealth | None
    storage_health: list[StorageHealth] | None = Field(
        default=None, max_length=128
    )


class SystemEventData(MetricModel):

    event_id: UUID
    event_code: Annotated[str, Field(min_length=1, max_length=100)]
    source: Annotated[str, Field(min_length=1, max_length=150)]
    severity: Literal["INFO", "WARNING", "ERROR", "CRITICAL"]
    occurred_at: AwareDatetime


class FastEnvelope(BaseModel):

    telemetry_type: Literal["fast"]
    data: FastTelemetry


class HealthEnvelope(BaseModel):

    telemetry_type: Literal["health"]
    data: HealthTelemetry


class EventEnvelope(BaseModel):

    telemetry_type: Literal["events"]
    data: list[SystemEventData] = Field(
        min_length=1, max_length=500
    )


TelemetryRequest = Annotated[
    FastEnvelope | HealthEnvelope | EventEnvelope,
    Field(discriminator="telemetry_type")
]


from datetime import datetime, timezone
from pydantic import field_serializer


class TelemetrySampleResponse(BaseModel):

    id: UUID
    agent_id: UUID
    telemetry_type: Literal["fast", "health"]
    collected_at: datetime
    received_at: datetime
    data: dict = Field(validation_alias="payload")

    model_config = ConfigDict(from_attributes=True)

    @field_serializer("collected_at", "received_at")
    def serialize_datetime(self, value: datetime):
        return value.astimezone(timezone.utc).isoformat()


class LatestReading(BaseModel):

    status: Literal["AVAILABLE", "STALE", "MISSING"]
    age_seconds: int | None = None
    sample: TelemetrySampleResponse | None = None


class LatestTelemetryResponse(BaseModel):

    asset_id: UUID
    fast: LatestReading
    health: LatestReading


class TelemetryPage(BaseModel):

    asset_id: UUID
    items: list[TelemetrySampleResponse]
    page: int
    page_size: int
    total: int


class SystemEventResponse(BaseModel):

    id: UUID
    agent_id: UUID
    event_id: UUID
    event_code: str
    source: str
    severity: str
    occurred_at: datetime
    received_at: datetime

    model_config = ConfigDict(from_attributes=True)

    @field_serializer("occurred_at", "received_at")
    def serialize_datetime(self, value: datetime):
        return value.astimezone(timezone.utc).isoformat()


class SystemEventPage(BaseModel):

    asset_id: UUID
    items: list[SystemEventResponse]
    page: int
    page_size: int
    total: int
