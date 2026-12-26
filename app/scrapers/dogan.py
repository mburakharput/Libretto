"""Scraper for Doğan Kitap (dogankitap.com.tr)."""
from __future__ import annotations

from urllib.parse import urljoin
import re
import httpx
from bs4 import BeautifulSoup

from app.config import HTTP_HEADERS
from app.scrapers.base import BaseSeriesScraper, ScrapedBook, clean_text, http_get_with_retry


def _page_url(base_url: str, page: int) -> str:
    clean = base_url.rstrip("/")
    if page <= 1:
        return clean
    return f"{clean}/{page}"


class DoganScraper(BaseSeriesScraper):
    name = "dogan"

    def fetch_series(self, url: str, max_pages: int = 15) -> list[ScrapedBook]:
        books: list[ScrapedBook] = []
        seen_urls: set[str] = set()

        with httpx.Client(headers=HTTP_HEADERS, follow_redirects=True, timeout=25.0) as client:
            for page in range(1, max_pages + 1):
                page_url = _page_url(url, page)
                resp = http_get_with_retry(client, page_url)
                if resp.status_code != 200:
                    break
                soup = BeautifulSoup(resp.text, "lxml")
                cards = soup.select("div.kitap")
                if not cards:
                    break

                added = 0
                for card in cards:
                    link = card.select_one("a.kitapkare[href]") or card.select_one("a[href]")
                    if not link:
                        continue
                    full_url = urljoin("https://www.dogankitap.com.tr", link["href"])
                    if full_url in seen_urls:
                        continue
                    seen_urls.add(full_url)

                    title_el = card.select_one(".k-baslik p") or card.select_one(".k-baslik")
                    title = clean_text(title_el.get_text() if title_el else "")
                    if not title:
                        img_alt = card.select_one("img[alt]")
                        title = clean_text(img_alt.get("alt") if img_alt else "")
                    if not title:
                        continue

                    author_el = card.select_one(".k-yazar")
                    author = clean_text(author_el.get_text() if author_el else "")

                    img_el = card.select_one("img")
                    cover = ""
                    if img_el:
                        raw_src = img_el.get("data-src") or img_el.get("src") or ""
                        if raw_src:
                            cover = urljoin("https://www.dogankitap.com.tr", raw_src)

                    books.append(
                        ScrapedBook(
                            title=title,
                            author=author,
                            publisher="Doğan Kitap",
                            cover_url=cover,
                            source_url=full_url,
                        )
                    )
                    added += 1

                if added == 0:
                    break

                next_marker = f"/{page + 1}"
                has_next = any(
                    re.search(rf"{re.escape(next_marker)}(?:$|\?)", a.get("href") or "")
                    for a in soup.select("a[href]")
                )
                if not has_next:
                    break

        return books
