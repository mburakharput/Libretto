"""Scraper for Türkiye İş Bankası Kültür Yayınları (iskultur.com.tr)."""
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
        qs["sayfa"] = [str(page)]
    else:
        qs.pop("sayfa", None)
    return urlunparse(parsed._replace(query=urlencode(qs, doseq=True)))


def _best_img(img_tag) -> str:
    if not img_tag:
        return ""
    srcset = img_tag.get("data-srcset") or img_tag.get("srcset") or ""
    if srcset:
        parts = [p.strip().split(" ")[0] for p in srcset.split(",") if p.strip()]
        if parts:
            return parts[-1]
    return img_tag.get("data-src") or img_tag.get("src") or ""


class IskulturScraper(BaseSeriesScraper):
    name = "iskultur"

    def fetch_series(self, url: str, max_pages: int = 25) -> list[ScrapedBook]:
        books: list[ScrapedBook] = []
        seen_urls: set[str] = set()

        with httpx.Client(headers=HTTP_HEADERS, follow_redirects=True, timeout=25.0) as client:
            for page in range(1, max_pages + 1):
                page_url = _with_page(url, page)
                resp = http_get_with_retry(client, page_url)
                if resp.status_code != 200:
                    break
                soup = BeautifulSoup(resp.text, "lxml")
                cards = soup.select("a.product")
                if not cards:
                    break

                added_this_page = 0
                for card in cards:
                    href = card.get("href") or ""
                    if not href or not href.endswith(".aspx"):
                        continue
                    full_url = urljoin("https://www.iskultur.com.tr", href)
                    if full_url in seen_urls:
                        continue
                    seen_urls.add(full_url)

                    h3 = card.select_one("h3")
                    title = clean_text(h3.get_text() if h3 else card.get("title", ""))
                    if not title:
                        continue

                    author_el = card.select_one("p.yazar")
                    author = clean_text(author_el.get_text() if author_el else "")
                    cover = _best_img(card.select_one("img"))
                    if cover and cover.startswith("/"):
                        cover = urljoin("https://www.iskultur.com.tr", cover)

                    books.append(
                        ScrapedBook(
                            title=title,
                            author=author,
                            publisher="Türkiye İş Bankası Kültür Yayınları",
                            cover_url=cover,
                            source_url=full_url,
                        )
                    )
                    added_this_page += 1

                if added_this_page == 0:
                    break

                # Check if next page link exists
                has_next = any(
                    f"sayfa={page + 1}" in (a.get("href") or "")
                    for a in soup.select("a[href*='sayfa=']")
                )
                if not has_next:
                    break

        return books
