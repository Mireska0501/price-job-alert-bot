"""Scraper for the example target books.toscrape.com.

Only the documented example target is used. Fetching is done with
``requests``; parsing with BeautifulSoup. No credentials are involved.
"""

from __future__ import annotations

import re

import requests
from bs4 import BeautifulSoup

DEFAULT_USER_AGENT = (
    "price-job-alert-bot/0.1.0 (+https://books.toscrape.com; "
    "educational demo scraper)"
)

_PRICE_RE = re.compile(r"[\d.,]+")


def parse_price(text: str) -> float:
    """Parse a price string like '£51.77' into a float. Raises ValueError."""
    match = _PRICE_RE.search(text or "")
    if not match:
        raise ValueError(f"no price found in {text!r}")
    return float(match.group(0).replace(",", ""))


def fetch_page(url: str, timeout: int = 15) -> str:
    """Fetch a page and return its HTML text. Raises requests exceptions."""
    resp = requests.get(
        url, headers={"User-Agent": DEFAULT_USER_AGENT}, timeout=timeout
    )
    resp.raise_for_status()
    return resp.text


def parse_book_page(html: str, url: str) -> dict:
    """Parse a single book page (books.toscrape.com catalogue page).

    Returns {"url", "title", "price", "in_stock", "availability"}.
    """
    soup = BeautifulSoup(html, "html.parser")
    title_el = soup.select_one("div.product_main h1")
    price_el = soup.select_one("p.price_color")
    avail_el = soup.select_one("p.availability")
    if title_el is None or price_el is None:
        raise ValueError("could not find title/price on book page")
    availability = avail_el.get_text(" ", strip=True) if avail_el else ""
    return {
        "url": url,
        "title": title_el.get_text(strip=True),
        "price": parse_price(price_el.get_text(strip=True)),
        "in_stock": "in stock" in availability.lower(),
        "availability": availability,
    }


def parse_category_page(html: str, url: str) -> list[dict]:
    """Parse a category/listing page into one dict per book.

    Each dict has {"url", "title", "price", "in_stock", "availability"}.
    URLs are resolved relative to the category page URL.
    """
    from urllib.parse import urljoin

    soup = BeautifulSoup(html, "html.parser")
    books: list[dict] = []
    for article in soup.select("article.product_pod"):
        link = article.select_one("h3 a")
        price_el = article.select_one("p.price_color")
        avail_el = article.select_one("p.instock.availability")
        if link is None or price_el is None:
            continue
        availability = avail_el.get_text(" ", strip=True) if avail_el else ""
        books.append(
            {
                "url": urljoin(url, link.get("href", "")),
                "title": link.get("title") or link.get_text(strip=True),
                "price": parse_price(price_el.get_text(strip=True)),
                "in_stock": "in stock" in availability.lower(),
                "availability": availability,
            }
        )
    return books


def scrape(url: str, mode: str = "book", timeout: int = 15) -> list[dict]:
    """Fetch ``url`` and return a list of product dicts (1 for a book page)."""
    html = fetch_page(url, timeout=timeout)
    if mode == "category":
        return parse_category_page(html, url)
    if mode == "book":
        return [parse_book_page(html, url)]
    raise ValueError(f"unknown mode {mode!r}; use 'book' or 'category'")
