"""Alert delivery channels.

Always available: console + JSON file.
Optional, env-var only: email (SMTP) and Telegram. If the relevant env
vars are absent, those channels report "disabled" and nothing is sent.
No credentials appear anywhere in this codebase.
"""

from __future__ import annotations

import json
import os
import smtplib
from email.message import EmailMessage
from pathlib import Path

import requests

# --- env-var names (documented in README) ---------------------------------
# ALERTS_JSON_FILE   path for the JSON alert log (default: alerts.json)
# ALERT_EMAIL_TO     recipient for email alerts
# ALERT_EMAIL_FROM   sender address (default: ALERT_EMAIL_TO)
# SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD  (only if email is used)
# TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID


def console_notify(alerts: list[dict]) -> str:
    lines = [f"ALERT: {a['message']}" for a in alerts]
    text = "\n".join(lines)
    print(text)
    return text


def json_file_notify(alerts: list[dict], path: str | Path) -> Path:
    path = Path(path)
    existing: list = []
    if path.exists():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(existing, list):
                existing = []
        except json.JSONDecodeError:
            existing = []
    existing.extend(alerts)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(existing, indent=2), encoding="utf-8")
    return path


class EmailNotifier:
    """SMTP email notifier. Disabled unless ALERT_EMAIL_TO is set."""

    def __init__(self, env: dict | None = None):
        env = os.environ if env is None else env
        self.to_addr = env.get("ALERT_EMAIL_TO", "")
        self.from_addr = env.get("ALERT_EMAIL_FROM") or self.to_addr
        self.host = env.get("SMTP_HOST", "")
        self.port = int(env.get("SMTP_PORT", "587"))
        self.user = env.get("SMTP_USER", "")
        self.password = env.get("SMTP_PASSWORD", "")

    @property
    def enabled(self) -> bool:
        return bool(self.to_addr and self.host)

    def send(self, alerts: list[dict]) -> str:
        if not self.enabled:
            return "disabled: set ALERT_EMAIL_TO and SMTP_HOST to enable email"
        msg = EmailMessage()
        msg["Subject"] = f"Price alert: {len(alerts)} change(s)"
        msg["From"] = self.from_addr
        msg["To"] = self.to_addr
        msg.set_content("\n".join(a["message"] for a in alerts))
        with smtplib.SMTP(self.host, self.port, timeout=15) as server:
            server.starttls()
            if self.user:
                server.login(self.user, self.password)
            server.send_message(msg)
        return f"sent {len(alerts)} alert(s) to {self.to_addr}"


class TelegramNotifier:
    """Telegram bot notifier. Disabled unless token + chat id are set."""

    def __init__(self, env: dict | None = None):
        env = os.environ if env is None else env
        self.token = env.get("TELEGRAM_BOT_TOKEN", "")
        self.chat_id = env.get("TELEGRAM_CHAT_ID", "")

    @property
    def enabled(self) -> bool:
        return bool(self.token and self.chat_id)

    def send(self, alerts: list[dict]) -> str:
        if not self.enabled:
            return "disabled: set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID"
        url = f"https://api.telegram.org/bot{self.token}/sendMessage"
        text = "\n".join(a["message"] for a in alerts)
        resp = requests.post(
            url, json={"chat_id": self.chat_id, "text": text}, timeout=15
        )
        resp.raise_for_status()
        return f"sent {len(alerts)} alert(s) to Telegram chat {self.chat_id}"


def notify_all(
    alerts: list[dict],
    json_path: str | Path = "alerts.json",
    env: dict | None = None,
) -> dict[str, str]:
    """Deliver alerts via console + JSON file, plus email/Telegram if configured."""
    results: dict[str, str] = {}
    if not alerts:
        return {"console": "no alerts"}
    results["console"] = console_notify(alerts)
    results["json"] = f"wrote {len(alerts)} alert(s) to {json_file_notify(alerts, json_path)}"
    results["email"] = EmailNotifier(env).send(alerts)
    results["telegram"] = TelegramNotifier(env).send(alerts)
    return results
