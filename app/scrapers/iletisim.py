"""Scraper for İletişim Yayınları (iletisim.com.tr)."""
from __future__ import annotations

import re
from urllib.parse import urljoin
import httpx
from bs4 import BeautifulSoup

from app.config import HTTP_HEADERS
from app.scrapers.base import BaseSeriesScraper, ScrapedBook, clean_text, http_get_with_retry


class IletisimScraper(BaseSeriesScraper):
    name = "iletisim"

    def fetch_series(self, url: str, max_pages: int = 30) -> list[ScrapedBook]:
        books: list[ScrapedBook] = []
        seen_urls: set[str] = set()
        base_url = re.sub(r"/s/\d+/?$", "", url.rstrip("/"))

        with httpx.Client(headers=HTTP_HEADERS, follow_redirects=True, timeout=25.0) as client:
            for page in range(1, max_pages + 1):
                page_url = base_url if page == 1 else f"{base_url}/s/{page}"
                resp = http_get_with_retry(client, page_url)
                if resp.status_code != 200:
                    break
                soup = BeautifulSoup(resp.text, "lxml")
                cards = soup.select("div.content.clearfix")
                if not cards:
                    break

                added_this_page = 0
                for card in cards:
                    link = card.select_one("div.desc h2 a[href*='/kitap/']") or card.select_one("a[href*='/kitap/']")
                    if not link:
                        continue
                    full_url = urljoin("https://iletisim.com.tr", link["href"])
                    if full_url in seen_urls:
                        continue
                    seen_urls.add(full_url)

                    title_el = card.select_one("div.desc .title") or link
                    title = clean_text(title_el.get_text())
                    if not title:
                        continue

                    author_el = card.select_one("div.desc .author")
                    author = clean_text(author_el.get_text() if author_el else "")

                    spot_el = card.select_one("div.desc .spot")
                    desc = clean_text(spot_el.get_text() if spot_el else "")

                    img_el = card.select_one("div.image img")
                    cover = ""
                    if img_el and img_el.get("src"):
                        cover = urljoin("https://iletisim.com.tr", img_el["src"])

                    books.append(
                        ScrapedBook(
                            title=title,
                            author=author,
                            publisher="İletişim Yayınları",
                            cover_url=cover,
                            source_url=full_url,
                            description=desc,
                        )
                    )
                    added_this_page += 1

                if added_this_page == 0:
                    break

                next_marker = f"/s/{page + 1}"
                if not any(next_marker in (a.get("href") or "") for a in soup.select("a[href]")):
                    break

        return books
