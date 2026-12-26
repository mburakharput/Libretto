"""Scraper for Yordam Kitap (yordamkitap.com)."""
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
        qs["page"] = [str(page)]
    else:
        qs.pop("page", None)
    return urlunparse(parsed._replace(query=urlencode(qs, doseq=True)))


def _title_case_tr(text: str) -> str:
    if not text or not text.isupper():
        return text
    # Gently convert ALL-CAPS Turkish titles to title case
    words = []
    for w in text.split():
        low = w.replace("İ", "i").replace("I", "ı").lower()
        first = low[0].replace("i", "İ").replace("ı", "I").upper() if low else ""
        words.append(first + low[1:])
    return " ".join(words)


class YordamScraper(BaseSeriesScraper):
    name = "yordam"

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
                cards = soup.select("div.home_item_prd")
                if not cards:
                    break

                added = 0
                for card in cards:
                    link = card.select_one(".name a[href]") or card.select_one(".image_container a[href]")
                    if not link:
                        continue
                    full_url = urljoin("https://www.yordamkitap.com", link["href"])
                    if full_url in seen_urls:
                        continue
                    seen_urls.add(full_url)

                    raw_title = clean_text(link.get_text() or link.get("title") or "")
                    title = _title_case_tr(raw_title)
                    if not title:
                        continue

                    author_el = card.select_one(".writer a") or card.select_one(".writer")
                    author = clean_text(author_el.get_text() if author_el else "")

                    img_el = card.select_one("img")
                    cover = ""
                    if img_el:
                        raw_src = img_el.get("data-src") or img_el.get("src") or ""
                        if raw_src and "1x1.png" not in raw_src:
                            cover = urljoin("https://www.yordamkitap.com", raw_src)

                    books.append(
                        ScrapedBook(
                            title=title,
                            author=author,
                            publisher="Yordam Kitap",
                            cover_url=cover,
                            source_url=full_url,
                        )
                    )
                    added += 1

                if added == 0:
                    break

                if not soup.select_one(f"a[href*='page={page + 1}']"):
                    break

        return books
