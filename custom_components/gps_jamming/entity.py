"""Base entity for GPS Jamming Monitor."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import GpsJammingCoordinator


class GpsJammingEntity(CoordinatorEntity[GpsJammingCoordinator]):
    """Common device info for all entities."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: GpsJammingCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="GPS",
            manufacturer="u-blox",
            model="u-blox 7 interference monitor (via gpsd)",
            configuration_url=None,
        )
