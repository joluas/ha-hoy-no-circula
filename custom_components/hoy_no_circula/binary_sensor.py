"""Binary sensors: can the car drive today / tomorrow, contingency active."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HoyNoCirculaConfigEntry
from .api import DayResult
from .coordinator import VehicleData
from .entity import HoyNoCirculaEntity, day_attributes


@dataclass(frozen=True, kw_only=True)
class HNCBinaryDescription(BinarySensorEntityDescription):
    day_fn: Callable[[VehicleData], DayResult | None]
    value_fn: Callable[[DayResult], bool]


DESCRIPTIONS: tuple[HNCBinaryDescription, ...] = (
    HNCBinaryDescription(
        key="can_drive_today",
        icon="mdi:car-clock",
        day_fn=lambda d: d.today,
        value_fn=lambda r: r.can_drive,
    ),
    HNCBinaryDescription(
        key="can_drive_tomorrow",
        icon="mdi:car-clock",
        day_fn=lambda d: d.tomorrow,
        value_fn=lambda r: r.can_drive,
    ),
    HNCBinaryDescription(
        key="contingency_today",
        icon="mdi:smog",
        day_fn=lambda d: d.today,
        value_fn=lambda r: r.contingency,
    ),
    HNCBinaryDescription(
        key="contingency_tomorrow",
        icon="mdi:smog",
        day_fn=lambda d: d.tomorrow,
        value_fn=lambda r: r.contingency,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HoyNoCirculaConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(HNCBinarySensor(coordinator, desc) for desc in DESCRIPTIONS)


class HNCBinarySensor(HoyNoCirculaEntity, BinarySensorEntity):
    """On = allowed to drive all day (or contingency active, for those sensors)."""

    entity_description: HNCBinaryDescription

    def __init__(self, coordinator, description: HNCBinaryDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def _day(self) -> DayResult | None:
        if self.coordinator.data is None:
            return None
        return self.entity_description.day_fn(self.coordinator.data)

    @property
    def available(self) -> bool:
        return super().available and self._day is not None

    @property
    def is_on(self) -> bool | None:
        day = self._day
        return None if day is None else self.entity_description.value_fn(day)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {**self._common_attrs(), **day_attributes(self._day)}
