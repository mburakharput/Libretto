"""Scraper for İthaki Yayın Grubu (ithakiyayingrubu.com)."""
from __future__ import annotations

import re
from urllib.parse import urljoin, urlparse, parse_qs, urlencode, urlunparse
import httpx
from bs4 import BeautifulSoup

from app.config import HTTP_HEADERS
from app.scrapers.base import BaseSeriesScraper, ScrapedBook, clean_text, http_get_with_retry


def _with_pagenumber(url: str, page: int) -> str:
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)
    if page > 1:
        qs["pagenumber"] = [str(page)]
    else:
        qs.pop("pagenumber", None)
    return urlunparse(parsed._replace(query=urlencode(qs, doseq=True)))


class IthakiScraper(BaseSeriesScraper):
    name = "ithaki"

    def fetch_series(self, url: str, max_pages: int = 15) -> list[ScrapedBook]:
        books: list[ScrapedBook] = []
        seen_urls: set[str] = set()

        with httpx.Client(headers=HTTP_HEADERS, follow_redirects=True, timeout=25.0) as client:
            prev_count = 0
            for page in range(1, max_pages + 1):
                page_url = _with_pagenumber(url, page)
                resp = http_get_with_retry(client, page_url)
                if resp.status_code != 200:
                    break
                soup = BeautifulSoup(resp.text, "lxml")
                cards = soup.select(".product-card.real-content")
                if not cards or len(cards) <= prev_count:
                    break
                prev_count = len(cards)

                added = 0
                for card in cards:
                    link = card.select_one("a.product-image__body") or card.select_one(".product-card__name a") or card.select_one("a[href]")
                    if not link or not link.get("href"):
                        continue
                    full_url = urljoin("https://www.ithakiyayingrubu.com", link["href"])
                    if full_url in seen_urls:
                        continue
                    seen_urls.add(full_url)

                    name_el = card.select_one(".product-card__name")
                    title = clean_text(name_el.get_text() if name_el else link.get("title", ""))
                    if not title:
                        continue

                    # Extract author from card text ("Yazar: ...")
                    card_text = card.get_text(" ", strip=True)
                    author = ""
                    m = re.search(r"Yazar:\s*([^|]+?)(?:\s{2,}|$|Sepete|İncele|₺)", card_text)
                    if m:
                        author = clean_text(m.group(1))
                    else:
                        author_el = card.select_one(".product-card__author, .author")
                        if author_el:
                            author = clean_text(author_el.get_text())

                    img = card.select_one("img.product-image__img") or card.select_one("img")
                    cover = ""
                    if img:
                        cover = img.get("data-full") or img.get("data-src") or img.get("src") or ""

                    books.append(
                        ScrapedBook(
                            title=title,
                            author=author,
                            publisher="İthaki Yayınları",
                            cover_url=cover,
                            source_url=full_url,
                        )
                    )
                    added += 1

                # Ithaki returns cumulative items per pagenumber (24, 48, 72...)
                # If fewer than 24 new items were added, we reached the end
                if added < 20:
                    break

        return books
