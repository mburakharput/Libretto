"""Generic fallback HTML / JSON-LD scraper for arbitrary Turkish publisher websites."""
from __future__ import annotations

import json
from urllib.parse import urljoin
import httpx
from bs4 import BeautifulSoup

from app.config import HTTP_HEADERS
from app.scrapers.base import BaseSeriesScraper, ScrapedBook, clean_text, http_get_with_retry


class GenericScraper(BaseSeriesScraper):
    name = "generic"

    def fetch_series(self, url: str, max_pages: int = 5) -> list[ScrapedBook]:
        books: list[ScrapedBook] = []
        seen_titles: set[str] = set()

        with httpx.Client(headers=HTTP_HEADERS, follow_redirects=True, timeout=25.0) as client:
            resp = http_get_with_retry(client, url)
            if resp.status_code != 200:
                return books
            soup = BeautifulSoup(resp.text, "lxml")

            # 1. Try JSON-LD ItemList / Product / Book
            for script in soup.select("script[type='application/ld+json']"):
                try:
                    data = json.loads(script.string or "")
                except Exception:
                    continue
                items = []
                if isinstance(data, dict):
                    if data.get("@type") == "ItemList":
                        items = data.get("itemListElement", [])
                    elif data.get("@type") in ("Book", "Product"):
                        items = [data]
                elif isinstance(data, list):
                    items = data

                for item in items:
                    obj = item.get("item", item) if isinstance(item, dict) else {}
                    if not isinstance(obj, dict):
                        continue
                    title = clean_text(str(obj.get("name", "")))
                    if not title or title.lower() in seen_titles:
                        continue
                    seen_titles.add(title.lower())
                    author_raw = obj.get("author", "")
                    if isinstance(author_raw, dict):
                        author = clean_text(author_raw.get("name", ""))
                    elif isinstance(author_raw, list):
                        author = ", ".join(
                            clean_text(a.get("name", "") if isinstance(a, dict) else str(a))
                            for a in author_raw
                        )
                    else:
                        author = clean_text(str(author_raw))
                    img = obj.get("image", "")
                    if isinstance(img, list):
                        img = img[0] if img else ""
                    books.append(
                        ScrapedBook(
                            title=title,
                            author=author,
                            cover_url=str(img or ""),
                            source_url=urljoin(url, str(obj.get("url", ""))) if obj.get("url") else "",
                        )
                    )

            if books:
                return books

            # 2. Heuristic HTML product card scan
            card_selectors = [
                ".product-item", ".product-card", ".product", ".book-item",
                "article.product", "li.product", ".kitap-item",
            ]
            cards = []
            for sel in card_selectors:
                found = soup.select(sel)
                if len(found) >= 3:
                    cards = found
                    break

            for card in cards:
                link = card.select_one("a[href]")
                title_el = card.select_one("h2, h3, h4, .title, .name, .product-title, .product-name") or link
                if not title_el:
                    continue
                title = clean_text(title_el.get_text() or title_el.get("title", ""))
                if not title or len(title) < 2 or title.lower() in seen_titles:
                    continue
                seen_titles.add(title.lower())

                author_el = card.select_one(".author, .yazar, .writer, .product-author")
                author = clean_text(author_el.get_text() if author_el else "")
                img_el = card.select_one("img")
                cover = ""
                if img_el:
                    cover = img_el.get("data-src") or img_el.get("src") or ""
                    if cover.startswith("/"):
                        cover = urljoin(url, cover)
                href = urljoin(url, link["href"]) if link and link.get("href") else ""
                books.append(
                    ScrapedBook(
                        title=title,
                        author=author,
                        cover_url=cover,
                        source_url=href,
                    )
                )

        return books
