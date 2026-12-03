<img src="custom_components/hoy_no_circula/brand/icon.png" width="96" align="right" alt="">

# Hoy No Circula (CDMX) for Home Assistant

Tells you whether your car can drive today and tomorrow under CDMX / Edomex "Hoy No Circula", including environmental contingencies (Doble Hoy No Circula).

Data comes from [hoy-no-circula.com.mx/hoy](https://www.hoy-no-circula.com.mx/hoy). The page embeds the data behind its "Consulta tu placa" selector as JSON (14 days of restrictions, contingency flags and the normal-day baseline). The integration reads that JSON and applies the site's own rules. It does not scrape the visual layout.

## Install (HACS)

1. HACS → ⋮ → *Custom repositories* → add this repo's URL, category **Integration**.
2. Install **Hoy No Circula (CDMX)** and restart Home Assistant.
3. *Settings → Devices & services → Add integration → Hoy No Circula*.
4. Enter a name, the **last plate digit** (engomado) and the **holograma**. Add one entry per vehicle.

| Digit | Engomado |
|---|---|
| 5, 6 | Amarillo |
| 7, 8 | Rosa |
| 3, 4 | Rojo |
| 1, 2 | Verde |
| 9, 0 | Azul |

Holograma options: Exento, 00, 0, 1, 2, Foráneo.

## Entities (per vehicle)

| Entity | Meaning |
|---|---|
| `binary_sensor.<car>_can_drive_today` | **on** = no restriction today. **off** = restricted (05:00–22:00), or, for foráneos on weekdays, restricted 05:00–11:00. |
| `binary_sensor.<car>_can_drive_tomorrow` | Same, for tomorrow. |
| `binary_sensor.<car>_contingency_today` / `_tomorrow` | Environmental contingency active. |
| `sensor.<car>_status_today` / `_tomorrow` | `circula`, `circula_desde_11` (foráneo, weekdays), `no_circula`. |
| `sensor.<car>_next_restricted_day` | Next date (after today) the car can't drive, within the site's 14-day window. |

Useful attributes: `restricted_by_contingency` (true when the car would normally drive but can't because of the contingency), `restricted_hours`, `engomado`, `restricted_digits_for_hologram`, `last_fetched`, `source_verified`.

## Request schedule

- **One request per day**, at 21:00 by default. CAMe usually announces or lifts a contingency for the next day in the afternoon or evening, so a night fetch gets tomorrow right. At midnight the day rolls over from cached data, without a request.
- Optional second daily fetch (Options → enable, default 05:00) to confirm the morning status.
- The cache is persisted in `.storage/`, so restarts don't trigger a request unless the cache is older than 26 h.
- All vehicles share one cache, so adding more cars adds no requests.
- If a scheduled fetch fails, it retries up to 3 times, 30 min apart, and keeps the last good data meanwhile.
- Requests identify themselves with a descriptive User-Agent. `/hoy` is allowed by the site's robots.txt.

## Example automation

```yaml
automation:
  - alias: "Aviso: mañana no circula"
    triggers:
      - trigger: state
        entity_id: binary_sensor.jetta_can_drive_tomorrow
        to: "off"
    actions:
      - action: notify.mobile_app_phone
        data:
          title: "Hoy No Circula"
          message: >-
            Mañana el Jetta no circula
            {{ '(contingencia)' if state_attr('binary_sensor.jetta_can_drive_tomorrow', 'restricted_by_contingency') else '' }}.
```

## Caveats

- If a contingency is announced or lifted after your last scheduled fetch, the sensors won't see it until the next one.
- If the site changes how it embeds its data, the integration raises a clear parse error in the log instead of reporting wrong values.
- Unofficial, and not affiliated with the site or CAMe. Check official sources when it matters.

## Development

```bash
pip install pytest-homeassistant-custom-component
pytest
```
