"""CLI: ``python -m price_job_alert_bot.cli check`` / ``list-alerts``."""

from __future__ import annotations

import argparse
import json
import os
import sys

from .alerts import DEFAULT_THRESHOLD, detect_changes
from .notifiers import notify_all
from .scraper import scrape
from .state import StateStore

DEFAULT_URL = "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="price-job-alert-bot",
        description="Scrape a page, diff price/stock vs SQLite state, emit alerts.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser("check", help="scrape target(s) and emit alerts")
    p_check.add_argument("--url", default=DEFAULT_URL, help="page to scrape")
    p_check.add_argument(
        "--mode", choices=["book", "category"], default="book",
        help="book page (default) or category/listing page",
    )
    p_check.add_argument(
        "--threshold", type=float, default=DEFAULT_THRESHOLD,
        help="minimum absolute price change that triggers an alert (default 0.01)",
    )
    p_check.add_argument("--db", default="state.db", help="SQLite state file")
    p_check.add_argument(
        "--alerts-file", default="alerts.json", help="JSON alert log file"
    )
    p_check.add_argument(
        "--dry-run", action="store_true",
        help="detect changes but do not update state or write alerts",
    )

    p_list = sub.add_parser("list-alerts", help="show recorded alert history")
    p_list.add_argument("--db", default="state.db", help="SQLite state file")
    p_list.add_argument("--limit", type=int, default=20, help="max alerts to show")
    p_list.add_argument("--json", action="store_true", help="output as JSON")
    return parser


def cmd_check(args: argparse.Namespace) -> int:
    products = scrape(args.url, mode=args.mode)
    store = StateStore(args.db)
    all_alerts: list[dict] = []
    try:
        for product in products:
            previous = store.get_product(product["url"])
            alerts = detect_changes(previous, product, threshold=args.threshold)
            all_alerts.extend(alerts)
            if args.dry_run:
                continue
            for alert in alerts:
                store.record_alert(alert)
            store.upsert_product(product)
    finally:
        store.close()

    if not all_alerts:
        print(f"checked {len(products)} product(s): no changes")
        return 0
    results = notify_all(all_alerts, json_path=args.alerts_file, env=dict(os.environ))
    print(f"checked {len(products)} product(s): {len(all_alerts)} alert(s)")
    for channel, outcome in results.items():
        if channel != "console":
            print(f"[{channel}] {outcome}")
    return 0


def cmd_list_alerts(args: argparse.Namespace) -> int:
    store = StateStore(args.db)
    try:
        alerts = store.list_alerts(limit=args.limit)
    finally:
        store.close()
    if args.json:
        print(json.dumps(alerts, indent=2))
    elif not alerts:
        print("no alerts recorded")
    else:
        for a in alerts:
            print(f"[{a['created_at']}] {a['type']}: {a['message']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "check":
        return cmd_check(args)
    if args.command == "list-alerts":
        return cmd_list_alerts(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
