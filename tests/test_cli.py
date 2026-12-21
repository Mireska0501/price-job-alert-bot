"""CLI end-to-end tests. HTTP is mocked; state/JSON live in tmp dirs."""

from unittest.mock import Mock, patch

import pytest

from price_job_alert_bot.cli import main
from price_job_alert_bot.state import StateStore
from tests.test_scraper import BOOK_HTML, BOOK_OUT_HTML, URL

BOOK_URL = URL


def _mock_get(html):
    resp = Mock()
    resp.text = html
    resp.raise_for_status = Mock()
    return resp


def run_check(tmp_path, html=BOOK_HTML, extra=None):
    args = [
        "check", "--url", BOOK_URL,
        "--db", str(tmp_path / "state.db"),
        "--alerts-file", str(tmp_path / "alerts.json"),
    ] + (extra or [])
    with patch("price_job_alert_bot.cli.scrape") as mock_scrape:
        # scrape() is patched at cli level; emulate real scrape via scraper
        from price_job_alert_bot.scraper import parse_book_page
        mock_scrape.return_value = [parse_book_page(html, BOOK_URL)]
        return main(args)


def test_check_first_run_baseline_no_alert(tmp_path, capsys):
    assert run_check(tmp_path) == 0
    assert "no changes" in capsys.readouterr().out
    assert not (tmp_path / "alerts.json").exists()
    with StateStore(tmp_path / "state.db") as store:
        assert store.get_product(BOOK_URL)["price"] == 51.77


def test_check_second_run_no_change_no_alert(tmp_path, capsys):
    run_check(tmp_path)
    assert run_check(tmp_path) == 0
    assert "no changes" in capsys.readouterr().out
    with StateStore(tmp_path / "state.db") as store:
        assert store.list_alerts() == []


def test_check_price_change_emits_alert_and_records_it(tmp_path, capsys):
    run_check(tmp_path)
    cheaper = BOOK_HTML.replace("£51.77", "£40.00")
    assert run_check(tmp_path, html=cheaper) == 0
    out = capsys.readouterr().out
    assert "1 alert(s)" in out
    assert "fell" in out
    with StateStore(tmp_path / "state.db") as store:
        alerts = store.list_alerts()
    assert len(alerts) == 1 and alerts[0]["type"] == "price_down"
    import json
    assert len(json.loads((tmp_path / "alerts.json").read_text())) == 1


def test_check_stock_out_emits_alert(tmp_path):
    run_check(tmp_path)
    assert run_check(tmp_path, html=BOOK_OUT_HTML) == 0
    with StateStore(tmp_path / "state.db") as store:
        assert store.list_alerts()[0]["type"] == "stock_out"


def test_check_threshold_suppresses_alert(tmp_path):
    run_check(tmp_path)
    slightly_cheaper = BOOK_HTML.replace("£51.77", "£51.27")
    assert run_check(tmp_path, html=slightly_cheaper, extra=["--threshold", "1.0"]) == 0
    with StateStore(tmp_path / "state.db") as store:
        assert store.list_alerts() == []


def test_check_dry_run_does_not_update_state(tmp_path):
    run_check(tmp_path)
    cheaper = BOOK_HTML.replace("£51.77", "£40.00")
    assert run_check(tmp_path, html=cheaper, extra=["--dry-run"]) == 0
    with StateStore(tmp_path / "state.db") as store:
        assert store.get_product(BOOK_URL)["price"] == 51.77
        assert store.list_alerts() == []


def test_list_alerts_empty(tmp_path, capsys):
    assert main(["list-alerts", "--db", str(tmp_path / "state.db")]) == 0
    assert "no alerts recorded" in capsys.readouterr().out


def test_list_alerts_shows_recorded(tmp_path, capsys):
    run_check(tmp_path)
    run_check(tmp_path, html=BOOK_HTML.replace("£51.77", "£40.00"))
    assert main(["list-alerts", "--db", str(tmp_path / "state.db")]) == 0
    out = capsys.readouterr().out
    assert "price_down" in out and "fell" in out


def test_list_alerts_json_output(tmp_path, capsys):
    run_check(tmp_path)
    run_check(tmp_path, html=BOOK_HTML.replace("£51.77", "£40.00"))
    capsys.readouterr()  # discard console output from the check runs
    assert main(["list-alerts", "--db", str(tmp_path / "state.db"), "--json"]) == 0
    import json
    data = json.loads(capsys.readouterr().out)
    assert len(data) == 1 and data[0]["type"] == "price_down"


def test_cli_no_subcommand_exits_with_error():
    with pytest.raises(SystemExit) as exc:
        main([])
    assert exc.value.code != 0
