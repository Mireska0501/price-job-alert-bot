"""Change detection: compare a fresh scrape against stored state.

Rules:
- First sight of a product (no previous state) -> no alert, just a baseline.
- Price change whose absolute size is >= ``threshold`` -> price_up/price_down.
- Stock flip in_stock True->False -> stock_out; False->True -> stock_in.
- No change -> no alerts.
"""

from __future__ import annotations

DEFAULT_THRESHOLD = 0.01


def detect_changes(
    previous: dict | None, current: dict, threshold: float = DEFAULT_THRESHOLD
) -> list[dict]:
    """Return a list of alert dicts for ``current`` vs ``previous``."""
    if previous is None:
        return []
    if threshold < 0:
        raise ValueError("threshold must be >= 0")

    alerts: list[dict] = []
    price_delta = round(current["price"] - previous["price"], 2)
    if abs(price_delta) >= threshold:
        direction = "price_up" if price_delta > 0 else "price_down"
        alerts.append(
            {
                "url": current["url"],
                "type": direction,
                "old": previous["price"],
                "new": current["price"],
                "message": (
                    f"{current['title']}: price "
                    f"{'rose' if price_delta > 0 else 'fell'} "
                    f"from {previous['price']:.2f} to {current['price']:.2f}"
                ),
            }
        )
    if previous["in_stock"] and not current["in_stock"]:
        alerts.append(
            {
                "url": current["url"],
                "type": "stock_out",
                "old": True,
                "new": False,
                "message": f"{current['title']}: went OUT of stock",
            }
        )
    elif not previous["in_stock"] and current["in_stock"]:
        alerts.append(
            {
                "url": current["url"],
                "type": "stock_in",
                "old": False,
                "new": True,
                "message": f"{current['title']}: is BACK in stock",
            }
        )
    return alerts
