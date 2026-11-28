"""Config flow for GPS Jamming Monitor."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PORT

from .const import DEFAULT_HOST, DEFAULT_PORT, DOMAIN
from .gpsd import GpsdError, async_gpsd_session


class GpsJammingConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for GPS Jamming Monitor."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST] = user_input[CONF_HOST].strip()
            port = user_input[CONF_PORT]
            await self.async_set_unique_id(f"{host}:{port}")
            self._abort_if_unique_id_configured()
            try:
                path, data = await async_gpsd_session(host, port, want_mon_hw=True)
            except GpsdError:
                errors["base"] = "cannot_connect"
            else:
                if path is None:
                    errors["base"] = "no_device"
                elif data is None:
                    errors["base"] = "not_ublox"
                else:
                    return self.async_create_entry(
                        title="GPS jamming monitor", data=user_input
                    )

        schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default=DEFAULT_HOST): str,
                vol.Required(CONF_PORT, default=DEFAULT_PORT): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=65535)
                ),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)
