"""Tests for the scraper. All HTTP is mocked; no real network."""

from unittest.mock import Mock, patch

import pytest

from price_job_alert_bot.scraper import (
    fetch_page,
    parse_book_page,
    parse_category_page,
    parse_price,
    scrape,
)

BOOK_HTML = """
<html><body>
<div class="product_main">
  <h1>A Light in the Attic</h1>
  <p class="price_color">£51.77</p>
  <p class="availability">In stock (22 available)</p>
</div>
</body></html>
"""

BOOK_OUT_HTML = BOOK_HTML.replace("In stock (22 available)", "Out of stock")

CATEGORY_HTML = """
<html><body>
<article class="product_pod">
  <h3><a href="../../../catalogue/a-light-in-the-attic_1000/index.html"
         title="A Light in the Attic">A Light in the Attic</a></h3>
  <p class="price_color">£51.77</p>
  <p class="instock availability">In stock</p>
</article>
<article class="product_pod">
  <h3><a href="../../../catalogue/tipping-the-velvet_999/index.html"
         title="Tipping the Velvet">Tipping the Velvet</a></h3>
  <p class="price_color">£53.74</p>
  <p class="instock availability">Out of stock</p>
</article>
</body></html>
"""

URL = "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html"


def test_parse_price_pounds():
    assert parse_price("£51.77") == 51.77


def test_parse_price_with_comma():
    assert parse_price("£1,234.56") == 1234.56


def test_parse_price_invalid_raises():
    with pytest.raises(ValueError):
        parse_price("no price here")


def test_parse_book_page_in_stock():
    p = parse_book_page(BOOK_HTML, URL)
    assert p["title"] == "A Light in the Attic"
    assert p["price"] == 51.77
    assert p["in_stock"] is True
    assert p["url"] == URL


def test_parse_book_page_out_of_stock():
    p = parse_book_page(BOOK_OUT_HTML, URL)
    assert p["in_stock"] is False


def test_parse_book_page_missing_price_raises():
    with pytest.raises(ValueError):
        parse_book_page("<html><body><h1>Nope</h1></body></html>", URL)


def test_parse_category_page_two_books():
    books = parse_category_page(
        CATEGORY_HTML, "https://books.toscrape.com/catalogue/category/books_1/index.html"
    )
    assert len(books) == 2
    assert books[0]["title"] == "A Light in the Attic"
    assert books[0]["price"] == 51.77
    assert books[0]["in_stock"] is True
    assert books[1]["title"] == "Tipping the Velvet"
    assert books[1]["in_stock"] is False
    assert books[0]["url"].startswith("https://books.toscrape.com/catalogue/")


def _mock_response(html):
    resp = Mock()
    resp.text = html
    resp.raise_for_status = Mock()
    return resp


def test_fetch_page_uses_requests_and_returns_text():
    with patch("price_job_alert_bot.scraper.requests.get",
               return_value=_mock_response(BOOK_HTML)) as mock_get:
        assert fetch_page(URL) == BOOK_HTML
        mock_get.assert_called_once()
        assert mock_get.call_args[0][0] == URL


def test_fetch_page_raises_on_http_error():
    resp = Mock()
    resp.raise_for_status.side_effect = Exception("404")
    with patch("price_job_alert_bot.scraper.requests.get", return_value=resp):
        with pytest.raises(Exception):
            fetch_page(URL)


def test_scrape_book_mode_returns_one_product():
    with patch("price_job_alert_bot.scraper.requests.get",
               return_value=_mock_response(BOOK_HTML)):
        products = scrape(URL, mode="book")
    assert len(products) == 1
    assert products[0]["price"] == 51.77


def test_scrape_category_mode_returns_many():
    with patch("price_job_alert_bot.scraper.requests.get",
               return_value=_mock_response(CATEGORY_HTML)):
        products = scrape(
            "https://books.toscrape.com/catalogue/category/books_1/index.html",
            mode="category",
        )
    assert len(products) == 2


def test_scrape_unknown_mode_raises():
    with patch("price_job_alert_bot.scraper.requests.get",
               return_value=_mock_response(BOOK_HTML)):
        with pytest.raises(ValueError):
            scrape(URL, mode="bogus")
