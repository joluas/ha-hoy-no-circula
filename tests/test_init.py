from pathlib import Path
from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.hoy_no_circula.api import parse_page
from custom_components.hoy_no_circula.const import DOMAIN

HTML = (Path(__file__).parent / "fixtures" / "hoy_2026-12-03.html").read_text()
FETCH = "custom_components.hoy_no_circula.coordinator.async_fetch"


async def _fake_fetch(_session):
    return parse_page(HTML)


async def test_flow_and_entities(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    await hass.config.async_set_time_zone("America/Mexico_City")
    freezer.move_to("2026-12-03 16:40:00-06:00")

    with patch(FETCH, side_effect=_fake_fetch) as fetch:
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"name": "Jetta", "plate_digit": "2", "hologram": "1"}
        )
        assert result["type"] == "create_entry"
        await hass.async_block_till_done()
        assert fetch.call_count == 1

        assert hass.states.get("binary_sensor.jetta_can_drive_today").state == "off"
        assert hass.states.get("binary_sensor.jetta_can_drive_tomorrow").state == "on"
        assert hass.states.get("binary_sensor.jetta_contingency_today").state == "on"
        assert hass.states.get("sensor.jetta_status_today").state == "no_circula"
        assert hass.states.get("sensor.jetta_status_tomorrow").state == "circula"
        assert hass.states.get("sensor.jetta_next_restricted_day").state == "2026-12-10"
        attrs = hass.states.get("binary_sensor.jetta_can_drive_today").attributes
        assert attrs["engomado"] == "verde"
        assert attrs["restricted_hours"] == "05:00-22:00"

        # A second car shortly after reuses the shared cache: still one request.
        entry2 = MockConfigEntry(
            domain=DOMAIN, title="Moto", unique_id="moto",
            data={"name": "Moto", "plate_digit": "4", "hologram": "1"},
        )
        entry2.add_to_hass(hass)
        await hass.config_entries.async_setup(entry2.entry_id)
        await hass.async_block_till_done()
        assert fetch.call_count == 1
        assert hass.states.get("sensor.moto_status_today").state == "no_circula"
        assert hass.states.get("binary_sensor.moto_can_drive_today").attributes[
            "restricted_by_contingency"
        ] is True

        # 21:00: scheduled fetch -- both cars share a single request.
        freezer.move_to("2026-12-03 21:00:01-06:00")
        async_fire_time_changed(hass, dt_util.now())
        await hass.async_block_till_done()
        assert fetch.call_count == 2

        # Midnight: day rolls over from cache, no new request.
        freezer.move_to("2026-12-04 00:00:06-06:00")
        async_fire_time_changed(hass, dt_util.now())
        await hass.async_block_till_done()
        assert fetch.call_count == 2
        assert hass.states.get("sensor.jetta_status_today").state == "circula"
        assert hass.states.get("binary_sensor.jetta_contingency_today").state == "off"
        assert hass.states.get("binary_sensor.jetta_can_drive_tomorrow").state == "on"  # Saturday, digit 2


async def test_options_and_fetch_failure(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    from custom_components.hoy_no_circula.api import HoyNoCirculaConnectionError

    await hass.config.async_set_time_zone("America/Mexico_City")
    freezer.move_to("2026-12-03 10:00:00-06:00")
    entry = MockConfigEntry(
        domain=DOMAIN, title="Jetta", unique_id="jetta",
        data={"name": "Jetta", "plate_digit": "2", "hologram": "1"},
    )
    entry.add_to_hass(hass)
    with patch(FETCH, side_effect=_fake_fetch) as fetch:
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        result = await hass.config_entries.options.async_init(entry.entry_id)
        result = await hass.config_entries.options.async_configure(
            result["flow_id"],
            {"plate_digit": "3", "hologram": "EXENTO", "refresh_time": "20:30:00",
             "second_refresh": True, "second_refresh_time": "05:00:00"},
        )
        assert result["type"] == "create_entry"
        await hass.async_block_till_done()
        # Reload re-used the persisted cache instead of fetching again.
        assert fetch.call_count == 1
        assert hass.states.get("sensor.jetta_status_today").state == "circula"

    # The 20:30 fetch fails: entities keep cached values, retry scheduled.
    with patch(FETCH, side_effect=HoyNoCirculaConnectionError("boom")) as fetch:
        freezer.move_to("2026-12-03 20:30:01-06:00")
        async_fire_time_changed(hass, dt_util.now())
        await hass.async_block_till_done()
        assert fetch.call_count == 1
        assert hass.states.get("sensor.jetta_status_today").state == "circula"

        # Retry 30 min later succeeds.
    with patch(FETCH, side_effect=_fake_fetch) as fetch:
        freezer.move_to("2026-12-03 21:00:05-06:00")
        async_fire_time_changed(hass, dt_util.now())
        await hass.async_block_till_done()
        assert fetch.call_count == 1
