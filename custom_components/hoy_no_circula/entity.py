"""Base entity for Hoy No Circula."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import DayResult, engomado_for
from .const import (
    DOMAIN,
    FORANEO_MORNING_HOURS,
    RESTRICTION_HOURS,
    SOURCE_URL,
    STATUS_PARTIAL,
    STATUS_RESTRICTED,
)
from .coordinator import HoyNoCirculaCoordinator


class HoyNoCirculaEntity(CoordinatorEntity[HoyNoCirculaCoordinator]):
    """Common device + attributes."""

    _attr_has_entity_name = True
    _attr_attribution = "Data from hoy-no-circula.com.mx (source: CAMe)"

    def __init__(self, coordinator: HoyNoCirculaCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="hoy-no-circula.com.mx",
            model=f"Holograma {coordinator.hologram} · placa {coordinator.digit}",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=SOURCE_URL,
        )

    def _common_attrs(self) -> dict[str, Any]:
        c = self.coordinator
        data = c.data
        return {
            "hologram": c.hologram,
            "plate_digit": c.digit,
            "engomado": engomado_for(c.digit),
            "last_fetched": data.fetched.isoformat() if data and data.fetched else None,
            "source_verified": data.verified if data else None,
        }


def day_attributes(day: DayResult | None) -> dict[str, Any]:
    """Attributes describing a single day result."""
    if day is None:
        return {}
    hours = (
        RESTRICTION_HOURS
        if day.status == STATUS_RESTRICTED
        else FORANEO_MORNING_HOURS
        if day.status == STATUS_PARTIAL
        else None
    )
    return {
        "date": day.date.isoformat(),
        "status": day.status,
        "restricted_hours": hours,
        "contingency": day.contingency,
        "restricted_by_contingency": day.by_contingency,
        "restricted_digits_for_hologram": day.restricted_digits,
    }
