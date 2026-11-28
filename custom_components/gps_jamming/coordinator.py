"""Polling coordinator for the GPS Jamming Monitor."""

from __future__ import annotations

from datetime import timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    DOMAIN,
    EVENT_JAMMING_STATE_CHANGED,
    SCAN_INTERVAL_SECONDS,
    UBX_CFG_ITFM_ENABLE,
)
from .gpsd import GpsdError, MonHw, async_gpsd_session

_LOGGER = logging.getLogger(__name__)

type GpsJammingConfigEntry = ConfigEntry["GpsJammingCoordinator"]


class GpsJammingCoordinator(DataUpdateCoordinator[MonHw]):
    """Polls UBX-MON-HW through gpsd and tracks jamming state changes."""

    config_entry: GpsJammingConfigEntry

    def __init__(self, hass: HomeAssistant, entry: GpsJammingConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=SCAN_INTERVAL_SECONDS),
        )
        self.host: str = entry.data[CONF_HOST]
        self.port: int = entry.data[CONF_PORT]
        # Receiver path reported by gpsd, e.g. /dev/ttyACM0 (shown as an attribute).
        self.device_path: str | None = None
        # Jamming state from the previous poll, used to detect changes.
        self._last_state: str | None = None

    async def _async_update_data(self) -> MonHw:
        """Poll the receiver once; raising UpdateFailed marks entities unavailable."""
        try:
            path, data = await async_gpsd_session(self.host, self.port, want_mon_hw=True)
        except GpsdError as err:
            raise UpdateFailed(str(err)) from err
        if path is None:
            raise UpdateFailed("gpsd reports no GPS receiver attached")
        if data is None:
            raise UpdateFailed("No MON-HW reply from the GPS receiver")
        self.device_path = path

        # The u-blox 7 forgets CFG-ITFM when it loses power; turn it back on.
        if data.jamming_state_code == 0:
            _LOGGER.info("Receiver jamming monitor is off; sending CFG-ITFM to enable it")
            try:
                await async_gpsd_session(
                    self.host, self.port, send_hex=[UBX_CFG_ITFM_ENABLE]
                )
            except GpsdError as err:
                _LOGGER.warning("Could not enable jamming monitor: %s", err)

        # Log and fire a bus event on a state change (skipped on the first poll,
        # when there's no previous state to compare against).
        if self._last_state is not None and data.jamming_state != self._last_state:
            log = _LOGGER.warning if data.jamming_state in ("warning", "critical") else _LOGGER.info
            log(
                "GPS jamming state changed %s -> %s (jamInd %s, noise %s, AGC %s%%)",
                self._last_state,
                data.jamming_state,
                data.jamming_indicator,
                data.noise_per_ms,
                data.agc_percent,
            )
            self.hass.bus.async_fire(
                EVENT_JAMMING_STATE_CHANGED,
                {
                    "from_state": self._last_state,
                    "to_state": data.jamming_state,
                    "jamming_indicator": data.jamming_indicator,
                    "noise_per_ms": data.noise_per_ms,
                    "agc_percent": data.agc_percent,
                },
            )
        self._last_state = data.jamming_state
        return data
