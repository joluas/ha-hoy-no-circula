"""Constants for the Hoy No Circula integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "hoy_no_circula"

SOURCE_URL: Final = "https://www.hoy-no-circula.com.mx/hoy"
USER_AGENT: Final = (
    "HomeAssistant-HoyNoCircula/1.0 "
    "(+https://github.com/joluas/ha-hoy-no-circula; one request per day)"
)
REQUEST_TIMEOUT: Final = 30

CONF_PLATE_DIGIT: Final = "plate_digit"
CONF_HOLOGRAM: Final = "hologram"
CONF_REFRESH_TIME: Final = "refresh_time"
CONF_SECOND_REFRESH: Final = "second_refresh"
CONF_SECOND_REFRESH_TIME: Final = "second_refresh_time"

# Default refresh at 21:00: CAMe usually announces (or lifts) a contingency for
# the next day during the afternoon/evening, so one fetch at night yields a
# correct "tomorrow" and, after midnight, a correct "today" from cached data.
DEFAULT_REFRESH_TIME: Final = "21:00:00"
DEFAULT_SECOND_REFRESH_TIME: Final = "05:00:00"

# Cached data older than this is considered stale and triggers a fetch on startup.
MAX_CACHE_AGE: Final = timedelta(hours=26)
# Two config entries refreshing within this window share one request.
SHARED_CACHE_WINDOW: Final = timedelta(minutes=30)
RETRY_DELAY: Final = timedelta(minutes=30)
MAX_RETRIES: Final = 3

STORAGE_KEY: Final = f"{DOMAIN}.cache"
STORAGE_VERSION: Final = 1

# Hologram keys exactly as used by the source site.
HOLOGRAM_EXENTO: Final = "EXENTO"
HOLOGRAM_00: Final = "00"
HOLOGRAM_0: Final = "0"
HOLOGRAM_1: Final = "1"
HOLOGRAM_2: Final = "2"
HOLOGRAM_FORANEO: Final = "F"
HOLOGRAMS: Final = [
    HOLOGRAM_EXENTO,
    HOLOGRAM_00,
    HOLOGRAM_0,
    HOLOGRAM_1,
    HOLOGRAM_2,
    HOLOGRAM_FORANEO,
]

# Last plate digit -> engomado (sticker colour).
ENGOMADO: Final = {
    "5": "amarillo",
    "6": "amarillo",
    "7": "rosa",
    "8": "rosa",
    "3": "rojo",
    "4": "rojo",
    "1": "verde",
    "2": "verde",
    "9": "azul",
    "0": "azul",
}
PLATE_DIGITS: Final = ["0", "1", "2", "3", "4", "5", "6", "7", "8", "9"]

STATUS_ALLOWED: Final = "circula"
STATUS_PARTIAL: Final = "circula_desde_11"
STATUS_RESTRICTED: Final = "no_circula"
STATUSES: Final = [STATUS_ALLOWED, STATUS_PARTIAL, STATUS_RESTRICTED]

RESTRICTION_HOURS: Final = "05:00-22:00"
FORANEO_MORNING_HOURS: Final = "05:00-11:00"
