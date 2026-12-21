# price-job-alert-bot

A small scheduled checker: scrape a target page, compare price/stock against
the previous run stored in SQLite, and emit alerts (console + JSON file;
email/Telegram optional).

## Install

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e .        # optional: provides the `price-job-alert-bot` command
```

## Usage

```bash
# Check the example book page (first run records a baseline, no alert)
python -m price_job_alert_bot.cli check

# Check a category/listing page instead
python -m price_job_alert_bot.cli check \
  --url https://books.toscrape.com/catalogue/category/books/travel_2/index.html \
  --mode category

# Only alert on price moves of £1.00 or more; preview without writing state
python -m price_job_alert_bot.cli check --threshold 1.00 --dry-run

# See recorded alert history
python -m price_job_alert_bot.cli list-alerts
python -m price_job_alert_bot.cli list-alerts --json --limit 50
```

State lives in `state.db` (SQLite) and alerts append to `alerts.json`.
Run it on a schedule with cron, e.g. every hour:

```cron
0 * * * * cd /path/to/price-job-alert-bot && .venv/bin/python -m price_job_alert_bot.cli check >> check.log 2>&1
```

## Alert types

| Type | Trigger |
| --- | --- |
| `price_up` / `price_down` | price moved by at least `--threshold` (default £0.01) |
| `stock_out` | was in stock, now out of stock |
| `stock_in` | was out of stock, now back in stock |

First sight of a product records a baseline and raises **no** alert.
No change raises **no** alert.

## Optional notifiers (env vars only)

Email and Telegram are code paths only. They are **disabled unless configured**;
when disabled, alerts still go to the console and `alerts.json`.

| Env var | Purpose |
| --- | --- |
| `ALERT_EMAIL_TO` | recipient for email alerts |
| `ALERT_EMAIL_FROM` | sender address (defaults to `ALERT_EMAIL_TO`) |
| `SMTP_HOST`, `SMTP_PORT` | SMTP server (default port 587) |
| `SMTP_USER`, `SMTP_PASSWORD` | SMTP login, only if the server needs it |
| `TELEGRAM_BOT_TOKEN` | Telegram bot token |
| `TELEGRAM_CHAT_ID` | Telegram chat to message |

No credentials are stored in this repo. Put secrets in environment variables
(or a local `.env` file, which is git-ignored) — never in code.

## Tests

All tests use mocked HTTP; no real network is touched.

```bash
PYTHONPATH=src python -m pytest -q
```

## Honest limits

- **Example target only.** The only live target this project is built for is
  [books.toscrape.com](https://books.toscrape.com), a site made for scraping
  practice. Pointing it at a real shop is your responsibility: check that
  site's terms of service and `robots.txt` first, respect rate limits, and
  expect the scraper to break when the site redesigns its HTML — the CSS
  selectors here are tied to books.toscrape.com's layout.
- **No JavaScript rendering.** Pages that load prices via JavaScript will
  parse as missing data, not as a price of zero.
- **No anti-bot handling.** No CAPTCHA solving, no proxy rotation, no
  retry/backoff beyond what `requests` does by default. A site that blocks
  bots will block this too.
- **Price parsing is naive.** It strips currency symbols and commas and reads
  the first number; multi-currency or "from £X" listings can mislead it.
- **Stock is a string match.** "In stock" is detected by substring on the
  availability text; unusual wording ("only 2 left", "pre-order") is not
  understood.
- **Single-machine state.** SQLite + a local JSON file means one machine, one
  schedule; there is no locking for concurrent runs and no hosted dashboard.
- **Email/Telegram are best-effort.** If SMTP or Telegram fails, the error
  surfaces on the console but the alert is still recorded in SQLite/JSON.
  Delivery is not retried.
- **Not financial advice.** A price drop is a fact about a page, not a
  recommendation to buy.
