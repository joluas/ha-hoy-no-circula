"""Sensors: status today / tomorrow (enum) and next restricted day (date)."""

from __future__ import annotations

from datetime import date
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HoyNoCirculaConfigEntry
from .api import DayResult
from .const import STATUSES
from .entity import HoyNoCirculaEntity, day_attributes


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HoyNoCirculaConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    c = entry.runtime_data
    async_add_entities(
        [
            HNCStatusSensor(c, "status_today", tomorrow=False),
            HNCStatusSensor(c, "status_tomorrow", tomorrow=True),
            HNCNextRestrictedSensor(c, "next_restricted_day"),
        ]
    )


class HNCStatusSensor(HoyNoCirculaEntity, SensorEntity):
    """circula / circula_desde_11 / no_circula."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = STATUSES
    _attr_icon = "mdi:car-info"

    def __init__(self, coordinator, key: str, *, tomorrow: bool) -> None:
        super().__init__(coordinator, key)
        self._tomorrow = tomorrow

    @property
    def _day(self) -> DayResult | None:
        data = self.coordinator.data
        if data is None:
            return None
        return data.tomorrow if self._tomorrow else data.today

    @property
    def available(self) -> bool:
        return super().available and self._day is not None

    @property
    def native_value(self) -> str | None:
        day = self._day
        return day.status if day else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {**self._common_attrs(), **day_attributes(self._day)}


class HNCNextRestrictedSensor(HoyNoCirculaEntity, SensorEntity):
    """Next day (after today) the car can't drive, within the 14-day window."""

    _attr_device_class = SensorDeviceClass.DATE
    _attr_icon = "mdi:calendar-remove"

    @property
    def native_value(self) -> date | None:
        data = self.coordinator.data
        if data is None or data.next_restricted is None:
            return None
        return data.next_restricted.date

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data
        attrs = self._common_attrs()
        if data is not None:
            attrs["restricted_days"] = [
                d.date.isoformat() for d in data.days if d.status == "no_circula"
            ]
            if data.next_restricted:
                attrs["restricted_by_contingency"] = data.next_restricted.by_contingency
        return attrs
