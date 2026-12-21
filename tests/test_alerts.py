"""Tests for change detection (alerts.py)."""

import pytest

from price_job_alert_bot.alerts import detect_changes

URL = "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html"


def product(price=51.77, in_stock=True):
    return {
        "url": URL, "title": "A Light in the Attic",
        "price": price, "in_stock": in_stock,
    }


def test_first_sight_no_alert():
    assert detect_changes(None, product()) == []


def test_no_change_no_alert():
    assert detect_changes(product(), product()) == []


def test_price_up_alert():
    alerts = detect_changes(product(50.00), product(51.77))
    assert len(alerts) == 1
    assert alerts[0]["type"] == "price_up"
    assert alerts[0]["old"] == 50.00 and alerts[0]["new"] == 51.77
    assert "rose" in alerts[0]["message"]


def test_price_down_alert():
    alerts = detect_changes(product(51.77), product(40.00))
    assert len(alerts) == 1
    assert alerts[0]["type"] == "price_down"
    assert "fell" in alerts[0]["message"]


def test_stock_in_to_out_alert():
    alerts = detect_changes(product(in_stock=True), product(in_stock=False))
    assert [a["type"] for a in alerts] == ["stock_out"]


def test_stock_out_to_in_alert():
    alerts = detect_changes(product(in_stock=False), product(in_stock=True))
    assert [a["type"] for a in alerts] == ["stock_in"]


def test_price_and_stock_change_both_alerts():
    alerts = detect_changes(product(50.00, True), product(60.00, False))
    assert {a["type"] for a in alerts} == {"price_up", "stock_out"}


def test_threshold_suppresses_small_change():
    assert detect_changes(product(50.00), product(50.50), threshold=1.0) == []


def test_threshold_allows_large_change():
    alerts = detect_changes(product(50.00), product(52.00), threshold=1.0)
    assert len(alerts) == 1 and alerts[0]["type"] == "price_up"


def test_threshold_exact_boundary_alerts():
    alerts = detect_changes(product(50.00), product(51.00), threshold=1.0)
    assert len(alerts) == 1  # >= threshold triggers


def test_negative_threshold_raises():
    with pytest.raises(ValueError):
        detect_changes(product(), product(60.00), threshold=-1)
