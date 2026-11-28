"""GPS Jamming Monitor: u-blox interference monitoring through gpsd."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import UBX_CFG_ITFM_ENABLE
from .coordinator import GpsJammingConfigEntry, GpsJammingCoordinator
from .gpsd import GpsdError, async_gpsd_session

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: GpsJammingConfigEntry) -> bool:
    """Set up GPS Jamming Monitor from a config entry."""
    coordinator = GpsJammingCoordinator(hass, entry)
    # Make sure the receiver's interference monitor is on before the first poll.
    try:
        await async_gpsd_session(
            coordinator.host, coordinator.port, send_hex=[UBX_CFG_ITFM_ENABLE]
        )
    except GpsdError:
        pass  # first refresh below reports the real problem
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: GpsJammingConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
