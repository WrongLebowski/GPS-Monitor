"""Binary sensor for GPS Jamming Monitor."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import GpsJammingConfigEntry
from .entity import GpsJammingEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GpsJammingConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([GpsInterferenceBinarySensor(entry.runtime_data)])


class GpsInterferenceBinarySensor(GpsJammingEntity, BinarySensorEntity):
    """On when the receiver reports jamming state warning or critical."""

    _attr_name = "Interference"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_icon = "mdi:satellite-variant"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "interference")

    @property
    def is_on(self) -> bool:
        return self.coordinator.data.jamming_state in ("warning", "critical")
