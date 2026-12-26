"""Scraper for Ötüken Neşriyat (otuken.com.tr)."""
from __future__ import annotations

from urllib.parse import urljoin
import httpx
from bs4 import BeautifulSoup

from app.config import HTTP_HEADERS
from app.scrapers.base import BaseSeriesScraper, ScrapedBook, clean_text, http_get_with_retry


class OtukenScraper(BaseSeriesScraper):
    name = "otuken"

    def fetch_series(self, url: str, max_pages: int = 10) -> list[ScrapedBook]:
        books: list[ScrapedBook] = []
        seen_urls: set[str] = set()

        with httpx.Client(headers=HTTP_HEADERS, follow_redirects=True, timeout=25.0) as client:
            resp = http_get_with_retry(client, url)
            if resp.status_code != 200:
                return books
            soup = BeautifulSoup(resp.text, "lxml")
            cards = soup.select("div.bookcard")

            for card in cards:
                link = card.select_one("a.bookcardname[href]") or card.select_one("a[href*='/kitap/']")
                if not link or not link.get("href"):
                    continue
                full_url = urljoin("https://otuken.com.tr", link["href"])
                if full_url in seen_urls:
                    continue
                seen_urls.add(full_url)

                title = clean_text(link.get_text())
                if not title:
                    continue

                author_el = card.select_one("a.bookcardwriter")
                author = clean_text(author_el.get_text() if author_el else "")

                img_el = card.select_one("img")
                cover = ""
                if img_el:
                    raw_src = img_el.get("data-src") or img_el.get("src") or ""
                    if raw_src:
                        cover = urljoin("https://otuken.com.tr", raw_src)

                books.append(
                    ScrapedBook(
                        title=title,
                        author=author,
                        publisher="Ötüken Neşriyat",
                        cover_url=cover,
                        source_url=full_url,
                    )
                )

        return books
