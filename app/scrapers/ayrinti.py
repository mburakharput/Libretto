"""Scraper for Ayrıntı Yayın Grubu (ayrintiyayingrubu.com)."""
from __future__ import annotations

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


class AyrintiScraper(BaseSeriesScraper):
    name = "ayrinti"

    def fetch_series(self, url: str, max_pages: int = 15) -> list[ScrapedBook]:
        books: list[ScrapedBook] = []
        seen_urls: set[str] = set()

        with httpx.Client(headers=HTTP_HEADERS, follow_redirects=True, timeout=25.0) as client:
            for page in range(1, max_pages + 1):
                page_url = _with_pagenumber(url, page)
                resp = http_get_with_retry(client, page_url)
                if resp.status_code != 200:
                    break
                soup = BeautifulSoup(resp.text, "lxml")
                cards = soup.select("div.item-box")
                if not cards:
                    break

                added = 0
                for card in cards:
                    link = card.select_one("h2.product-title a[href]") or card.select_one("a[href]")
                    if not link or not link.get("href"):
                        continue
                    full_url = urljoin("https://ayrintiyayingrubu.com", link["href"])
                    if full_url in seen_urls:
                        continue
                    seen_urls.add(full_url)

                    title = clean_text(link.get_text() or link.get("title", ""))
                    if not title:
                        continue

                    desc_el = card.select_one("div.description")
                    desc = clean_text(desc_el.get_text() if desc_el else "")

                    img_el = card.select_one("div.picture img") or card.select_one("img")
                    cover = ""
                    if img_el:
                        cover = img_el.get("data-src") or img_el.get("src") or ""
                        if cover.startswith("/"):
                            cover = urljoin("https://ayrintiyayingrubu.com", cover)

                    books.append(
                        ScrapedBook(
                            title=title,
                            author="",
                            publisher="Ayrıntı Yayınları",
                            cover_url=cover,
                            source_url=full_url,
                            description=desc,
                        )
                    )
                    added += 1

                if added == 0:
                    break

                if not soup.select_one(f"a[href*='pagenumber={page + 1}']"):
                    break

        return books
