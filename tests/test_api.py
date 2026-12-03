from pathlib import Path

import pytest

from custom_components.hoy_no_circula.api import (
    HoyNoCirculaParseError,
    evaluate_day,
    parse_page,
)

HTML = (Path(__file__).parent / "fixtures" / "hoy_2026-12-03.html").read_text()


def _days():
    return {d["d"]: d for d in parse_page(HTML)["days"]}


def test_parse():
    parsed = parse_page(HTML)
    assert parsed["verified"] == "2026-12-03T16:32:01-06:00"
    assert parsed["days"][0]["cont"] is True
    assert parsed["days"][2]["txt"] == "sáb 05/12"


@pytest.mark.parametrize(
    ("holo", "digit", "status", "by_cont"),
    [
        ("1", "2", "no_circula", False),   # green Thursday anyway
        ("1", "4", "no_circula", True),    # only because of contingency
        ("1", "3", "circula", False),
        ("00", "1", "no_circula", True),
        ("00", "5", "circula", False),
        ("2", "7", "no_circula", True),
        ("F", "9", "no_circula", True),
        ("EXENTO", "1", "circula", False),
    ],
)
def test_contingency_day(holo, digit, status, by_cont):
    r = evaluate_day(_days()["2026-12-03"], holo, digit)
    assert r.status == status
    assert r.by_contingency is by_cont
    assert r.contingency is True


def test_normal_days():
    days = _days()
    assert evaluate_day(days["2026-12-04"], "1", "2").status == "circula"
    assert evaluate_day(days["2026-12-04"], "1", "0").status == "no_circula"
    # Foráneo on a normal weekday: allowed only after 11:00
    assert evaluate_day(days["2026-12-04"], "F", "2").status == "circula_desde_11"
    # Saturday: holo 1 odd digits rest, holo 2 all rest
    assert evaluate_day(days["2026-12-05"], "1", "3").status == "no_circula"
    assert evaluate_day(days["2026-12-05"], "1", "2").status == "circula"
    assert evaluate_day(days["2026-12-05"], "2", "2").status == "no_circula"
    # Sunday: everyone drives, foráneo included
    assert evaluate_day(days["2026-12-06"], "F", "1").status == "circula"


def test_fallback_to_hnc_dia():
    html = HTML.replace("var M = ", "var X = ")
    parsed = parse_page(html)
    assert [d["d"] for d in parsed["days"]] == ["2026-12-03", "2026-12-04"]


def test_layout_change_raises():
    with pytest.raises(HoyNoCirculaParseError):
        parse_page("<html>nothing here</html>")
