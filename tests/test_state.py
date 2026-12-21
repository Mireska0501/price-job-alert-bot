"""Tests for SQLite state round-trip."""

from price_job_alert_bot.state import StateStore

URL = "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html"


def product(price=51.77, in_stock=True):
    return {
        "url": URL, "title": "A Light in the Attic",
        "price": price, "in_stock": in_stock,
    }


def test_get_missing_product_returns_none(tmp_path):
    with StateStore(tmp_path / "state.db") as store:
        assert store.get_product(URL) is None


def test_upsert_then_get_round_trip(tmp_path):
    with StateStore(tmp_path / "state.db") as store:
        store.upsert_product(product())
        got = store.get_product(URL)
    assert got["title"] == "A Light in the Attic"
    assert got["price"] == 51.77
    assert got["in_stock"] is True


def test_upsert_updates_existing_product(tmp_path):
    with StateStore(tmp_path / "state.db") as store:
        store.upsert_product(product())
        store.upsert_product(product(price=60.00, in_stock=False))
        got = store.get_product(URL)
    assert got["price"] == 60.00
    assert got["in_stock"] is False


def test_state_persists_across_connections(tmp_path):
    db = tmp_path / "state.db"
    with StateStore(db) as store:
        store.upsert_product(product())
    with StateStore(db) as store:
        assert store.get_product(URL)["price"] == 51.77


def test_record_and_list_alerts(tmp_path):
    with StateStore(tmp_path / "state.db") as store:
        store.record_alert({
            "url": URL, "type": "price_up", "old": 50.0, "new": 51.77,
            "message": "price rose",
        })
        alerts = store.list_alerts()
    assert len(alerts) == 1
    assert alerts[0]["type"] == "price_up"
    assert alerts[0]["old"] == "50.0"
    assert alerts[0]["new"] == "51.77"


def test_list_alerts_empty(tmp_path):
    with StateStore(tmp_path / "state.db") as store:
        assert store.list_alerts() == []


def test_list_alerts_limit_and_order(tmp_path):
    with StateStore(tmp_path / "state.db") as store:
        for i in range(5):
            store.record_alert({
                "url": URL, "type": "price_up", "old": i, "new": i + 1,
                "message": f"alert {i}",
            })
        alerts = store.list_alerts(limit=2)
    assert len(alerts) == 2
    assert alerts[0]["message"] == "alert 4"  # newest first
