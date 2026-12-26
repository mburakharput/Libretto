"""Scraper for D&R (dr.com.tr) search and category pages."""
from __future__ import annotations

import json
from urllib.parse import parse_qs, urlencode, urljoin, urlparse, urlunparse
import httpx
from bs4 import BeautifulSoup

from app.config import HTTP_HEADERS
from app.scrapers.base import BaseSeriesScraper, ScrapedBook, clean_text, http_get_with_retry


def _with_page(url: str, page: int) -> str:
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)
    if page > 1:
        qs["Page"] = [str(page)]
    else:
        qs.pop("Page", None)
    return urlunparse(parsed._replace(query=urlencode(qs, doseq=True)))


class DrScraper(BaseSeriesScraper):
    name = "dr"

    def fetch_series(self, url: str, max_pages: int = 5) -> list[ScrapedBook]:
        books: list[ScrapedBook] = []
        seen_urls: set[str] = set()

        with httpx.Client(headers=HTTP_HEADERS, follow_redirects=True, timeout=25.0) as client:
            for page in range(1, max_pages + 1):
                page_url = _with_page(url, page)
                resp = http_get_with_retry(client, page_url)
                if resp.status_code != 200:
                    break
                soup = BeautifulSoup(resp.text, "lxml")
                cards = soup.select("div.product-card.prd.js-prd-item")
                if not cards:
                    break

                added = 0
                for card in cards:
                    gtm: dict = {}
                    raw_gtm = card.get("data-gtm")
                    if raw_gtm:
                        try:
                            gtm = json.loads(raw_gtm)
                        except Exception:
                            gtm = {}

                    link = card.select_one("a.js-search-prd-item[href]") or card.select_one("a[href*='/kitap/']")
                    href = (link.get("href") if link else "") or card.get("data-category") or ""
                    if not href:
                        continue
                    full_url = urljoin("https://www.dr.com.tr", href)
                    if full_url in seen_urls:
                        continue
                    seen_urls.add(full_url)

                    title = clean_text(str(gtm.get("item_name") or ""))
                    if not title and link:
                        img_alt = card.select_one("img[alt]")
                        title = clean_text((img_alt.get("alt") if img_alt else "") or link.get_text())
                    if not title:
                        continue

                    author = clean_text(str(gtm.get("author") or ""))
                    publisher = clean_text(str(gtm.get("publisher") or ""))

                    img_el = card.select_one("img")
                    cover = ""
                    if img_el:
                        raw_src = img_el.get("data-src") or img_el.get("src") or ""
                        if raw_src and not raw_src.startswith("data:"):
                            cover = urljoin("https://www.dr.com.tr", raw_src)

                    books.append(
                        ScrapedBook(
                            title=title,
                            author=author,
                            publisher=publisher,
                            cover_url=cover,
                            source_url=full_url,
                        )
                    )
                    added += 1

                if added == 0:
                    break
                if not soup.select_one(f"a[href*='Page={page + 1}']"):
                    break

        return books
