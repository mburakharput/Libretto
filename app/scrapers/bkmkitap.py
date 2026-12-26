"""Universal scraper for BKM Kitap (bkmkitap.com) series, categories, and search pages."""
from __future__ import annotations

from urllib.parse import urljoin, urlparse, parse_qs, urlencode, urlunparse
import httpx
from bs4 import BeautifulSoup

from app.config import HTTP_HEADERS
from app.scrapers.base import BaseSeriesScraper, ScrapedBook, clean_text, http_get_with_retry


def _with_page(url: str, page: int) -> str:
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)
    if page > 1:
        qs["pg"] = [str(page)]
    else:
        qs.pop("pg", None)
    return urlunparse(parsed._replace(query=urlencode(qs, doseq=True)))


class BkmKitapScraper(BaseSeriesScraper):
    name = "bkmkitap"

    def fetch_series(self, url: str, max_pages: int = 15) -> list[ScrapedBook]:
        books: list[ScrapedBook] = []
        seen_urls: set[str] = set()

        with httpx.Client(headers=HTTP_HEADERS, follow_redirects=True, timeout=25.0) as client:
            for page in range(1, max_pages + 1):
                page_url = _with_page(url, page)
                resp = http_get_with_retry(client, page_url)
                if resp.status_code != 200:
                    break
                soup = BeautifulSoup(resp.text, "lxml")

                cards = soup.select(".product-item, .productItem, .col.product-item, [data-product-id]")
                if not cards:
                    break

                added = 0
                for card in cards:
                    title_el = (
                        card.select_one(".product-title")
                        or card.select_one("a.fl.col-12.text-description")
                        or card.select_one("a[title]")
                    )
                    if not title_el:
                        continue
                    href = title_el.get("href") or ""
                    if not href:
                        a = card.select_one("a[href]")
                        href = a["href"] if a else ""
                    if not href:
                        continue
                    full_url = urljoin("https://www.bkmkitap.com", href)
                    if full_url in seen_urls:
                        continue
                    seen_urls.add(full_url)

                    title = clean_text(title_el.get_text() or title_el.get("title", ""))
                    if not title:
                        continue

                    author_el = card.select_one("#productModelText, .product-author, .model-title, a[href*='/yazar']")
                    author = clean_text(author_el.get_text() if author_el else "")

                    pub_el = card.select_one(".product-brand, .brand-title, a[href*='/yayinevi']")
                    publisher = clean_text(pub_el.get_text() if pub_el else "")

                    img_el = card.select_one("img")
                    cover = ""
                    if img_el:
                        cover = img_el.get("data-src") or img_el.get("src") or ""
                        if cover.startswith("/"):
                            cover = urljoin("https://www.bkmkitap.com", cover)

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

                has_next = bool(
                    soup.select_one(f"a[href*='pg={page + 1}']")
                    or soup.select_one(".pagination .next")
                )
                if not has_next:
                    break

        return books
