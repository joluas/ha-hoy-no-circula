"""Fetching, parsing and rule evaluation for Hoy No Circula.

The source page (https://www.hoy-no-circula.com.mx/hoy) is server-rendered and
embeds the data its plate/hologram selector uses as JSON:

    var M = [{"d": "2026-12-03", "holos": {"1": "0,1,2,4,6,8", ...},
              "cont": true, "base": {...}}, ...]      # 14 days
    window.HNC_DIA = {"fecha": "...", "m": [today, tomorrow], "verificado": "..."}

``holos`` maps each hologram to the comma-separated plate digits that may NOT
drive that day (null = everyone drives). ``cont`` marks an environmental
contingency and ``base`` holds the normal (non-contingency) list for that day.
This module reads that JSON instead of scraping visual elements, and evaluates
it with the same rules the site's own JavaScript uses.
"""

from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass
from datetime import date
from typing import Any

import aiohttp

from .const import (
    ENGOMADO,
    HOLOGRAM_FORANEO,
    HOLOGRAMS,
    REQUEST_TIMEOUT,
    SOURCE_URL,
    STATUS_ALLOWED,
    STATUS_PARTIAL,
    STATUS_RESTRICTED,
    USER_AGENT,
)


class HoyNoCirculaError(Exception):
    """Base error."""


class HoyNoCirculaConnectionError(HoyNoCirculaError):
    """The page could not be downloaded."""


class HoyNoCirculaParseError(HoyNoCirculaError):
    """The page was downloaded but the embedded data was not found or invalid."""


_M_RE = re.compile(r"\bvar\s+M\s*=\s*")
_DIA_RE = re.compile(r"window\.HNC_DIA\s*=\s*")


def _decode_json_at(text: str, pattern: re.Pattern[str]) -> Any | None:
    match = pattern.search(text)
    if match is None:
        return None
    try:
        value, _ = json.JSONDecoder().raw_decode(text, match.end())
    except ValueError:
        return None
    return value


def _valid_day(day: Any) -> bool:
    return (
        isinstance(day, dict)
        and isinstance(day.get("d"), str)
        and isinstance(day.get("holos"), dict)
    )


def _normalise_day(day: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {
        "d": day["d"],
        "txt": html.unescape(str(day.get("txt", ""))),
        "holos": {k: day["holos"].get(k) for k in HOLOGRAMS},
        "cont": bool(day.get("cont", False)),
    }
    if isinstance(day.get("base"), dict):
        out["base"] = {k: day["base"].get(k) for k in HOLOGRAMS}
    return out


def parse_page(text: str) -> dict[str, Any]:
    """Extract the day list from the page HTML.

    Returns {"days": [...], "verified": str | None}. Raises HoyNoCirculaParseError.
    """
    days_raw = _decode_json_at(text, _M_RE)
    dia = _decode_json_at(text, _DIA_RE)

    if not (isinstance(days_raw, list) and days_raw and all(map(_valid_day, days_raw))):
        # Fall back to the smaller today/tomorrow block.
        days_raw = dia.get("m") if isinstance(dia, dict) else None
        if not (
            isinstance(days_raw, list) and days_raw and all(map(_valid_day, days_raw))
        ):
            raise HoyNoCirculaParseError(
                "Embedded restriction data not found; the site layout may have changed"
            )

    days = [_normalise_day(d) for d in days_raw]

    # If HNC_DIA carries fresher info for today/tomorrow, prefer it.
    if isinstance(dia, dict) and isinstance(dia.get("m"), list):
        by_date = {d["d"]: i for i, d in enumerate(days)}
        for extra in dia["m"]:
            if _valid_day(extra) and extra["d"] in by_date:
                days[by_date[extra["d"]]] = _normalise_day(extra)

    verified = dia.get("verificado") if isinstance(dia, dict) else None
    return {"days": days, "verified": verified}


async def async_fetch(session: aiohttp.ClientSession) -> dict[str, Any]:
    """Download and parse the page (exactly one HTTP request)."""
    try:
        async with session.get(
            SOURCE_URL,
            headers={"User-Agent": USER_AGENT, "Accept": "text/html"},
            timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT),
        ) as resp:
            if resp.status != 200:
                raise HoyNoCirculaConnectionError(f"HTTP {resp.status} from {SOURCE_URL}")
            text = await resp.text()
    except (aiohttp.ClientError, TimeoutError) as err:
        raise HoyNoCirculaConnectionError(str(err)) from err
    return parse_page(text)


# --------------------------------------------------------------------------- #
# Rule evaluation (mirrors the site's own selector logic)
# --------------------------------------------------------------------------- #


def _in_list(value: str | None, digit: str) -> bool:
    if not value:
        return False
    return digit in [p.strip() for p in value.split(",")]


@dataclass(frozen=True)
class DayResult:
    """Outcome for one vehicle on one day."""

    date: date
    label: str
    status: str
    contingency: bool
    by_contingency: bool
    restricted_digits: list[str]

    @property
    def can_drive(self) -> bool:
        """True only when there is no restriction at any hour."""
        return self.status == STATUS_ALLOWED


def evaluate_day(day: dict[str, Any], hologram: str, digit: str) -> DayResult:
    """Evaluate one day for a hologram + last plate digit."""
    the_date = date.fromisoformat(day["d"])
    limit = day["holos"].get(hologram)
    restricted = _in_list(limit, digit)
    contingency = bool(day.get("cont"))
    base = day.get("base")
    by_contingency = (
        contingency
        and isinstance(base, dict)
        and restricted
        and not _in_list(base.get(hologram), digit)
    )
    # Foreign plates can't drive 05:00-11:00 Mon-Fri on normal days.
    partial = (
        not restricted
        and hologram == HOLOGRAM_FORANEO
        and not contingency
        and the_date.weekday() < 5
    )
    status = (
        STATUS_RESTRICTED if restricted else STATUS_PARTIAL if partial else STATUS_ALLOWED
    )
    return DayResult(
        date=the_date,
        label=day.get("txt", ""),
        status=status,
        contingency=contingency,
        by_contingency=by_contingency,
        restricted_digits=[p.strip() for p in limit.split(",")] if limit else [],
    )


def engomado_for(digit: str) -> str:
    """Sticker colour for the last plate digit."""
    return ENGOMADO.get(digit, "desconocido")
