"""Universal scraper for Kitapyurdu series, lists, categories, and search pages."""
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


class KitapyurduScraper(BaseSeriesScraper):
    name = "kitapyurdu"

    def fetch_series(self, url: str, max_pages: int = 20) -> list[ScrapedBook]:
        books: list[ScrapedBook] = []
        seen_urls: set[str] = set()

        with httpx.Client(headers=HTTP_HEADERS, follow_redirects=True, timeout=25.0) as client:
            for page in range(1, max_pages + 1):
                page_url = _with_page(url, page)
                resp = http_get_with_retry(client, page_url)
                if resp.status_code != 200:
                    break
                soup = BeautifulSoup(resp.text, "lxml")

                # Support both modern .ky-product and classic .product-cr cards
                cards = soup.select(".ky-product, .product-cr, .product-grid .product-cr")
                if not cards:
                    # Fallback: any product container holding /kitap/ links
                    cards = [
                        a.find_parent("div", class_=True)
                        for a in soup.select("a[href*='kitapyurdu.com/kitap/']")
                        if a.get_text(strip=True) and a.find_parent("div", class_=True)
                    ]

                if not cards:
                    break

                added = 0
                for card in cards:
                    if card is None:
                        continue
                    link = (
                        card.select_one(".name a[href*='/kitap/']")
                        or card.select_one("a[href*='/kitap/']")
                    )
                    if not link or not link.get("href"):
                        continue
                    raw_href = link["href"].split("?")[0]
                    full_url = urljoin("https://www.kitapyurdu.com", raw_href)
                    if "/kitap/" not in full_url or full_url in seen_urls:
                        continue
                    seen_urls.add(full_url)

                    title = clean_text(link.get_text() or link.get("title", ""))
                    if not title or title.lower() in {"tüm kitaplar", "incele"}:
                        continue

                    author_el = card.select_one(".author a, .author span, .product-author")
                    author = clean_text(author_el.get_text() if author_el else "")

                    pub_el = card.select_one(".publisher a, .publisher span")
                    publisher = clean_text(pub_el.get_text() if pub_el else "")

                    img_el = card.select_one("img")
                    cover = ""
                    if img_el:
                        cover = img_el.get("data-src") or img_el.get("src") or ""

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
                    soup.select_one(f"a[href*='page={page + 1}']")
                    or soup.select_one(".pagination .next")
                )
                if not has_next:
                    break

        return books
