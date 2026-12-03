"""Config and options flow for Hoy No Circula."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TimeSelector,
)

from .const import (
    CONF_HOLOGRAM,
    CONF_PLATE_DIGIT,
    CONF_REFRESH_TIME,
    CONF_SECOND_REFRESH,
    CONF_SECOND_REFRESH_TIME,
    DEFAULT_REFRESH_TIME,
    DEFAULT_SECOND_REFRESH_TIME,
    DOMAIN,
    HOLOGRAMS,
    PLATE_DIGITS,
)

DIGIT_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=PLATE_DIGITS,
        mode=SelectSelectorMode.DROPDOWN,
        translation_key=CONF_PLATE_DIGIT,
    )
)
HOLOGRAM_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=HOLOGRAMS,
        mode=SelectSelectorMode.LIST,
        translation_key=CONF_HOLOGRAM,
    )
)


def _vehicle_schema(defaults: dict[str, Any]) -> dict[Any, Any]:
    return {
        vol.Required(
            CONF_PLATE_DIGIT, default=defaults.get(CONF_PLATE_DIGIT, vol.UNDEFINED)
        ): DIGIT_SELECTOR,
        vol.Required(
            CONF_HOLOGRAM, default=defaults.get(CONF_HOLOGRAM, vol.UNDEFINED)
        ): HOLOGRAM_SELECTOR,
    }


class HoyNoCirculaConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add a vehicle."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            name = user_input[CONF_NAME].strip()
            await self.async_set_unique_id(name.lower())
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=name,
                data={
                    CONF_NAME: name,
                    CONF_PLATE_DIGIT: user_input[CONF_PLATE_DIGIT],
                    CONF_HOLOGRAM: user_input[CONF_HOLOGRAM],
                },
            )

        schema = vol.Schema(
            {vol.Required(CONF_NAME, default="Mi auto"): TextSelector(), **_vehicle_schema({})}
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> HoyNoCirculaOptionsFlow:
        return HoyNoCirculaOptionsFlow()


class HoyNoCirculaOptionsFlow(OptionsFlow):
    """Change plate/hologram and refresh schedule."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        cur = {**self.config_entry.data, **self.config_entry.options}
        schema = vol.Schema(
            {
                **_vehicle_schema(cur),
                vol.Required(
                    CONF_REFRESH_TIME,
                    default=cur.get(CONF_REFRESH_TIME, DEFAULT_REFRESH_TIME),
                ): TimeSelector(),
                vol.Required(
                    CONF_SECOND_REFRESH, default=cur.get(CONF_SECOND_REFRESH, False)
                ): BooleanSelector(),
                vol.Required(
                    CONF_SECOND_REFRESH_TIME,
                    default=cur.get(CONF_SECOND_REFRESH_TIME, DEFAULT_SECOND_REFRESH_TIME),
                ): TimeSelector(),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
