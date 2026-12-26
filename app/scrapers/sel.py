"""Scraper for Sel Yayıncılık (selyayincilik.com)."""
from __future__ import annotations

from urllib.parse import urljoin, urlparse, parse_qs, urlencode, urlunparse
import httpx
from bs4 import BeautifulSoup

from app.config import HTTP_HEADERS
from app.scrapers.base import BaseSeriesScraper, ScrapedBook, clean_text, http_get_with_retry


def _with_sayfa(url: str, page: int) -> str:
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)
    if page > 1:
        qs["bolum"] = ["kitap"]
        qs["sayfa"] = [str(page)]
    return urlunparse(parsed._replace(query=urlencode(qs, doseq=True)))


class SelScraper(BaseSeriesScraper):
    name = "sel"

    def fetch_series(self, url: str, max_pages: int = 10) -> list[ScrapedBook]:
        books: list[ScrapedBook] = []
        seen_urls: set[str] = set()

        with httpx.Client(headers=HTTP_HEADERS, follow_redirects=True, timeout=25.0) as client:
            for page in range(1, max_pages + 1):
                page_url = _with_sayfa(url, page)
                resp = http_get_with_retry(client, page_url)
                if resp.status_code != 200:
                    break
                soup = BeautifulSoup(resp.text, "lxml")
                cards = soup.select("div.product")
                if not cards:
                    break

                added = 0
                for card in cards:
                    link = card.select_one(".product_name a[href]") or card.select_one("a[href*='/kitap/']")
                    if not link or not link.get("href"):
                        continue
                    full_url = urljoin("https://www.selyayincilik.com", link["href"])
                    if full_url in seen_urls:
                        continue
                    seen_urls.add(full_url)

                    title = clean_text(link.get_text() or link.get("title", ""))
                    if not title:
                        continue

                    author_el = card.select_one(".product_desc a[href*='/yazar/']") or card.select_one(".product_desc")
                    author = clean_text(author_el.get_text() if author_el else "")

                    img_el = card.select_one(".product_img img") or card.select_one("img")
                    cover = ""
                    if img_el:
                        cover = img_el.get("src") or img_el.get("data-src") or ""
                        if cover.startswith("//"):
                            cover = "https:" + cover
                        elif cover.startswith("/"):
                            cover = urljoin("https://www.selyayincilik.com", cover)

                    books.append(
                        ScrapedBook(
                            title=title,
                            author=author,
                            publisher="Sel Yayıncılık",
                            cover_url=cover,
                            source_url=full_url,
                        )
                    )
                    added += 1

                if added == 0:
                    break

                if not soup.select_one(f"a[href*='sayfa={page + 1}']"):
                    break

        return books
