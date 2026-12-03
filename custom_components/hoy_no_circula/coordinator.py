"""Data coordinator: fetches at most once per scheduled time, evaluates daily."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_call_later, async_track_time_change
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import DayResult, HoyNoCirculaError, async_fetch, evaluate_day
from .const import (
    CONF_HOLOGRAM,
    CONF_PLATE_DIGIT,
    CONF_REFRESH_TIME,
    CONF_SECOND_REFRESH,
    CONF_SECOND_REFRESH_TIME,
    DEFAULT_REFRESH_TIME,
    DEFAULT_SECOND_REFRESH_TIME,
    DOMAIN,
    MAX_CACHE_AGE,
    MAX_RETRIES,
    RETRY_DELAY,
    SHARED_CACHE_WINDOW,
    STATUS_RESTRICTED,
    STORAGE_KEY,
    STORAGE_VERSION,
)

_LOGGER = logging.getLogger(__name__)


class SharedCache:
    """One cache (persisted to .storage) shared by every configured vehicle.

    Guarantees several cars or HA restarts don't multiply requests to the site.
    """

    def __init__(self, hass: HomeAssistant) -> None:
        self._hass = hass
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self._lock = asyncio.Lock()
        self._loaded = False
        self.data: dict[str, Any] | None = None  # {"days", "verified", "fetched"}
        self.last_fetch_failed = False

    @property
    def fetched(self) -> datetime | None:
        if not self.data or not self.data.get("fetched"):
            return None
        return dt_util.parse_datetime(self.data["fetched"])

    def _is_usable(self, today: date) -> bool:
        if not self.data:
            return False
        fetched = self.fetched
        if fetched is None or dt_util.now() - fetched > MAX_CACHE_AGE:
            return False
        return any(d["d"] == today.isoformat() for d in self.data["days"])

    async def async_get(self, *, force: bool) -> dict[str, Any]:
        async with self._lock:
            if not self._loaded:
                self.data = await self._store.async_load()
                self._loaded = True

            today = dt_util.now().date()
            fetched = self.fetched
            recently = fetched is not None and dt_util.now() - fetched < SHARED_CACHE_WINDOW
            if (not force and self._is_usable(today)) or (force and recently):
                return self.data  # type: ignore[return-value]

            try:
                parsed = await async_fetch(async_get_clientsession(self._hass))
            except HoyNoCirculaError:
                self.last_fetch_failed = True
                if self._is_usable(today):
                    _LOGGER.warning("Fetch failed; keeping cached data", exc_info=True)
                    return self.data  # type: ignore[return-value]
                raise

            self.last_fetch_failed = False
            parsed["fetched"] = dt_util.now().isoformat()
            self.data = parsed
            await self._store.async_save(parsed)
            _LOGGER.debug("Fetched %d days from source", len(parsed["days"]))
            return parsed


def get_shared_cache(hass: HomeAssistant) -> SharedCache:
    domain_data = hass.data.setdefault(DOMAIN, {})
    if "cache" not in domain_data:
        domain_data["cache"] = SharedCache(hass)
    return domain_data["cache"]


@dataclass
class VehicleData:
    """Evaluated data for a vehicle."""

    today: DayResult | None
    tomorrow: DayResult | None
    next_restricted: DayResult | None
    days: list[DayResult]
    fetched: datetime | None
    verified: str | None


class HoyNoCirculaCoordinator(DataUpdateCoordinator[VehicleData]):
    """Per-vehicle coordinator. No polling interval: driven by fixed times."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=None,
        )
        self._cache = get_shared_cache(hass)
        self._force_next = False
        self._retries = 0
        self._unsubs: list[CALLBACK_TYPE] = []

    # ----------------------------------------------------------------- config
    def _opt(self, key: str, default: Any = None) -> Any:
        entry = self.config_entry
        return entry.options.get(key, entry.data.get(key, default))

    @property
    def hologram(self) -> str:
        return self._opt(CONF_HOLOGRAM)

    @property
    def digit(self) -> str:
        return self._opt(CONF_PLATE_DIGIT)

    # --------------------------------------------------------------- schedule
    @callback
    def async_setup_schedule(self) -> None:
        times = [self._opt(CONF_REFRESH_TIME, DEFAULT_REFRESH_TIME)]
        if self._opt(CONF_SECOND_REFRESH, False):
            times.append(self._opt(CONF_SECOND_REFRESH_TIME, DEFAULT_SECOND_REFRESH_TIME))
        for t in times:
            hh, mm, *rest = (int(p) for p in str(t).split(":"))
            self._unsubs.append(
                async_track_time_change(
                    self.hass, self._handle_fetch_time, hour=hh, minute=mm, second=0
                )
            )
        # Roll today/tomorrow over at midnight using cached data (no request).
        self._unsubs.append(
            async_track_time_change(
                self.hass, self._handle_midnight, hour=0, minute=0, second=5
            )
        )

    @callback
    def async_unload_schedule(self) -> None:
        while self._unsubs:
            self._unsubs.pop()()

    async def _handle_fetch_time(self, _now: datetime) -> None:
        self._retries = 0
        await self.async_force_refresh()

    async def _handle_midnight(self, _now: datetime) -> None:
        await self.async_refresh()

    async def async_force_refresh(self) -> None:
        self._force_next = True
        await self.async_refresh()
        failed = not self.last_update_success or self._cache.last_fetch_failed
        if failed and self._retries < MAX_RETRIES:
            self._retries += 1
            self._unsubs.append(
                async_call_later(
                    self.hass, RETRY_DELAY, self._handle_retry
                )
            )

    async def _handle_retry(self, _now: datetime) -> None:
        await self.async_force_refresh()

    # ------------------------------------------------------------------ data
    async def _async_update_data(self) -> VehicleData:
        force, self._force_next = self._force_next, False
        try:
            raw = await self._cache.async_get(force=force)
        except HoyNoCirculaError as err:
            raise UpdateFailed(str(err)) from err

        today = dt_util.now().date()
        tomorrow = today + timedelta(days=1)
        results = [
            evaluate_day(d, self.hologram, self.digit)
            for d in raw["days"]
            if d["d"] >= today.isoformat()
        ]
        by_date = {r.date: r for r in results}
        next_restricted = next(
            (r for r in results if r.date > today and r.status == STATUS_RESTRICTED),
            None,
        )
        return VehicleData(
            today=by_date.get(today),
            tomorrow=by_date.get(tomorrow),
            next_restricted=next_restricted,
            days=results,
            fetched=self._cache.fetched,
            verified=raw.get("verified"),
        )
