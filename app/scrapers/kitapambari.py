"""Scraper for Kitapambarı (kitapambari.com) — great for YKY Kâzım Taşkent & other Turkish series."""
from __future__ import annotations

import re
from urllib.parse import urljoin, urlparse, parse_qs, urlencode, urlunparse
import httpx
from bs4 import BeautifulSoup

from app.config import HTTP_HEADERS
from app.scrapers.base import BaseSeriesScraper, ScrapedBook, clean_text, normalize_title, http_get_with_retry


def _with_page(url: str, page: int) -> str:
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)
    if page > 1:
        qs["sayfa"] = [str(page)]
    else:
        qs.pop("sayfa", None)
    return urlunparse(parsed._replace(query=urlencode(qs, doseq=True)))


def _clean_series_suffix(title: str) -> str:
    """Strip common trailing series suffixes like ' - Kazım Taşkent Klasik Yapıtlar Dizisi'."""
    t = re.sub(
        r"\s*[-–—]\s*(?:k[aâ]z[ıi]m\s+ta[şs]kent\s+klasik\s+yap[ıi]tlar(?:\s+dizisi)?|hasan\s+[aâ]li\s+y[üu]cel\s+klasikleri?)\s*$",
        "",
        title,
        flags=re.IGNORECASE,
    )
    return clean_text(t)


class KitapambariScraper(BaseSeriesScraper):
    name = "kitapambari"

    def fetch_series(self, url: str, max_pages: int = 8) -> list[ScrapedBook]:
        books: list[ScrapedBook] = []
        seen_urls: set[str] = set()

        # If URL is a search query (e.g. ?q=Kazım Taşkent Klasik Yapıtlar), require query relevance
        parsed = urlparse(url)
        q_vals = parse_qs(parsed.query).get("q", [])
        q_norm = normalize_title(q_vals[0]) if q_vals else ""
        q_keywords = [w for w in q_norm.split() if len(w) >= 4]

        with httpx.Client(headers=HTTP_HEADERS, follow_redirects=True, timeout=25.0) as client:
            for page in range(1, max_pages + 1):
                page_url = _with_page(url, page)
                resp = http_get_with_retry(client, page_url)
                if resp.status_code != 200:
                    break
                soup = BeautifulSoup(resp.text, "lxml")
                cards = soup.select("div.Product[data-prd-id]")
                if not cards:
                    break

                added = 0
                for card in cards:
                    link = card.select_one(".Product-content .name a") or card.select_one(".Product-image-wrapper a")
                    if not link or not link.get("href"):
                        continue
                    full_url = urljoin("https://www.kitapambari.com", link["href"])
                    if full_url in seen_urls:
                        continue

                    raw_title = clean_text(link.get_text() or link.get("title", ""))
                    if not raw_title:
                        continue

                    # For search URLs, filter out unrelated recommendations / ads
                    if q_keywords:
                        card_norm = normalize_title(raw_title + " " + full_url)
                        matches = sum(1 for kw in q_keywords if kw in card_norm)
                        if matches < min(2, len(q_keywords)):
                            continue

                    seen_urls.add(full_url)
                    title = _clean_series_suffix(raw_title)

                    author_el = card.select_one(".Product-content .author, .Product-content .writer, .yazar")
                    author = clean_text(author_el.get_text() if author_el else "")

                    pub_el = card.select_one(".Product-content .publisher, .Product-content .brand, .yayinevi")
                    publisher = clean_text(pub_el.get_text() if pub_el else "")

                    img_el = card.select_one("img.prd_img") or card.select_one("img")
                    cover = ""
                    if img_el:
                        cover = img_el.get("data-src") or img_el.get("src") or ""
                        if cover.startswith("/"):
                            cover = urljoin("https://www.kitapambari.com", cover)
                        if "1x1.png" in cover:
                            cover = ""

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

                has_next = bool(soup.select_one(f"a[href*='sayfa={page + 1}']"))
                if not has_next:
                    break

        return books
