"""Setup: which IR blaster topic to use and, optionally, a room temperature sensor."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers import selector

DOMAIN = "lg_ir_ac"


class LgIrAcFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            await self.async_set_unique_id(user_input["topic"])
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title="LG 에어컨", data=user_input)
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required("topic", default="zigbee2mqtt/ir_1/set"): str,
                    vol.Optional("temperature_sensor"): selector.EntitySelector(
                        selector.EntitySelectorConfig(domain="sensor", device_class="temperature")
                    ),
                }
            ),
        )
