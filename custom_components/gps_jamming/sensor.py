"""Sensors for GPS Jamming Monitor."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import ANTENNA_STATES, JAMMING_STATES
from .coordinator import GpsJammingConfigEntry
from .entity import GpsJammingEntity
from .gpsd import MonHw


@dataclass(frozen=True, kw_only=True)
class GpsJammingSensorDescription(SensorEntityDescription):
    """Describes a GPS jamming sensor."""

    # Pulls this sensor's value out of the decoded MON-HW data.
    value_fn: Callable[[MonHw], Any]


SENSORS: tuple[GpsJammingSensorDescription, ...] = (
    GpsJammingSensorDescription(
        key="jamming_state",
        name="Jamming state",
        icon="mdi:satellite-variant",
        device_class=SensorDeviceClass.ENUM,
        options=list(JAMMING_STATES.values()),
        value_fn=lambda d: d.jamming_state,
    ),
    GpsJammingSensorDescription(
        key="jamming_indicator",
        name="Jamming indicator",
        icon="mdi:signal-off",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.jamming_indicator,
    ),
    GpsJammingSensorDescription(
        key="noise_level",
        name="Noise level",
        icon="mdi:waveform",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.noise_per_ms,
    ),
    GpsJammingSensorDescription(
        key="agc",
        name="AGC",
        icon="mdi:tune-vertical",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda d: d.agc_percent,
    ),
    GpsJammingSensorDescription(
        key="antenna",
        name="Antenna",
        icon="mdi:antenna",
        device_class=SensorDeviceClass.ENUM,
        options=list(ANTENNA_STATES.values()),
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.antenna_status,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GpsJammingConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(GpsJammingSensor(coordinator, desc) for desc in SENSORS)


class GpsJammingSensor(GpsJammingEntity, SensorEntity):
    """A value decoded from UBX-MON-HW."""

    entity_description: GpsJammingSensorDescription

    def __init__(self, coordinator, description: GpsJammingSensorDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        # Only the main jamming-state sensor carries the full snapshot, so
        # automations can read every value from one entity.
        if self.entity_description.key != "jamming_state":
            return None
        d = self.coordinator.data
        return {
            "jamming_indicator": d.jamming_indicator,
            "noise_per_ms": d.noise_per_ms,
            "agc_percent": d.agc_percent,
            "antenna": d.antenna_status,
            "antenna_power": d.antenna_power,
            "receiver": self.coordinator.device_path,
        }
