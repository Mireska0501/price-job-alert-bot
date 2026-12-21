"""Tests for notifiers. No real email/Telegram is ever sent."""

import json
from unittest.mock import Mock, patch

from price_job_alert_bot.notifiers import (
    EmailNotifier,
    TelegramNotifier,
    console_notify,
    json_file_notify,
    notify_all,
)

ALERTS = [{
    "url": "https://example.invalid/book",
    "type": "price_up", "old": 50.0, "new": 51.77,
    "message": "A Light in the Attic: price rose from 50.00 to 51.77",
}]


def test_console_notify_prints_and_returns(capsys):
    text = console_notify(ALERTS)
    assert "price rose" in text
    assert "price rose" in capsys.readouterr().out


def test_json_file_notify_writes_and_appends(tmp_path):
    path = tmp_path / "alerts.json"
    json_file_notify(ALERTS, path)
    assert json.loads(path.read_text())[0]["type"] == "price_up"
    json_file_notify(ALERTS, path)
    assert len(json.loads(path.read_text())) == 2


def test_json_file_notify_recovers_from_corrupt_file(tmp_path):
    path = tmp_path / "alerts.json"
    path.write_text("not json {{{")
    json_file_notify(ALERTS, path)
    assert len(json.loads(path.read_text())) == 1


def test_email_notifier_disabled_without_env():
    notifier = EmailNotifier(env={})
    assert notifier.enabled is False
    assert "disabled" in notifier.send(ALERTS)


def test_email_notifier_disabled_without_host():
    notifier = EmailNotifier(env={"ALERT_EMAIL_TO": "a@example.invalid"})
    assert notifier.enabled is False


def test_email_notifier_enabled_and_sends_via_mock_smtp():
    env = {
        "ALERT_EMAIL_TO": "a@example.invalid",
        "SMTP_HOST": "smtp.example.invalid",
        "SMTP_PORT": "587",
        "SMTP_USER": "user", "SMTP_PASSWORD": "secret",
    }
    notifier = EmailNotifier(env=env)
    assert notifier.enabled is True
    with patch("price_job_alert_bot.notifiers.smtplib.SMTP") as mock_smtp:
        result = notifier.send(ALERTS)
    assert "sent 1 alert" in result
    mock_smtp.assert_called_once()


def test_telegram_notifier_disabled_without_env():
    notifier = TelegramNotifier(env={})
    assert notifier.enabled is False
    assert "disabled" in notifier.send(ALERTS)


def test_telegram_notifier_sends_via_mocked_post():
    env = {"TELEGRAM_BOT_TOKEN": "fake-token", "TELEGRAM_CHAT_ID": "123"}
    notifier = TelegramNotifier(env=env)
    assert notifier.enabled is True
    resp = Mock()
    resp.raise_for_status = Mock()
    with patch("price_job_alert_bot.notifiers.requests.post",
               return_value=resp) as mock_post:
        result = notifier.send(ALERTS)
    assert "sent 1 alert" in result
    called_url = mock_post.call_args[0][0]
    assert "api.telegram.org" in called_url
    assert "fake-token" in called_url


def test_notify_all_falls_back_to_console_and_json(tmp_path, capsys):
    results = notify_all(ALERTS, json_path=tmp_path / "alerts.json", env={})
    assert "price rose" in results["console"]
    assert "wrote 1 alert" in results["json"]
    assert "disabled" in results["email"]
    assert "disabled" in results["telegram"]


def test_notify_all_no_alerts_writes_nothing(tmp_path):
    results = notify_all([], json_path=tmp_path / "alerts.json", env={})
    assert results == {"console": "no alerts"}
    assert not (tmp_path / "alerts.json").exists()
