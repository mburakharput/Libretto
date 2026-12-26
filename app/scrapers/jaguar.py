"""Scraper for Jaguar Kitap (jaguarkitap.com) numbered series."""
from __future__ import annotations

import re
from urllib.parse import urljoin
import httpx
from bs4 import BeautifulSoup

from app.config import HTTP_HEADERS
from app.scrapers.base import BaseSeriesScraper, ScrapedBook, clean_text, http_get_with_retry


class JaguarScraper(BaseSeriesScraper):
    name = "jaguar"

    def fetch_series(self, url: str, max_pages: int = 5) -> list[ScrapedBook]:
        books: list[ScrapedBook] = []
        seen_urls: set[str] = set()

        with httpx.Client(headers=HTTP_HEADERS, follow_redirects=True, timeout=25.0) as client:
            resp = http_get_with_retry(client, url)
            if resp.status_code != 200:
                return books
            soup = BeautifulSoup(resp.text, "lxml")
            cards = soup.select("div.tease-product-serie")

            for card in cards:
                link = card.select_one("a[href*='/kitaplar/']")
                if not link or not link.get("href"):
                    continue
                full_url = urljoin("https://jaguarkitap.com", link["href"])
                if full_url in seen_urls:
                    continue
                seen_urls.add(full_url)

                title_el = card.select_one("h2, h3, h4, .product-title, a[href*='/kitaplar/']:not(.img-placeholder)")
                raw_title = clean_text(title_el.get_text() if title_el else link.get("title", ""))
                # Strip leading '#1 ' series index
                title = re.sub(r"^#\d+\s*", "", raw_title).strip()
                if not title:
                    continue

                text_parts = [clean_text(t) for t in card.stripped_strings]
                author = ""
                for part in text_parts:
                    if part and part.isupper() and len(part) >= 4 and "SATIN" not in part:
                        author = part.title()
                        break

                img_el = card.select_one("img")
                cover = ""
                if img_el:
                    cover = img_el.get("data-src") or img_el.get("src") or ""
                    if cover.startswith("/"):
                        cover = urljoin("https://jaguarkitap.com", cover)

                books.append(
                    ScrapedBook(
                        title=title,
                        author=author,
                        publisher="Jaguar Kitap",
                        cover_url=cover,
                        source_url=full_url,
                    )
                )

        return books
