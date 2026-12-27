"""Open Library API scraper adapter (free, keyless bibliographic fallback)."""
from __future__ import annotations

from urllib.parse import parse_qs, urlparse
import httpx

from app.config import HTTP_HEADERS
from app.scrapers.base import BaseSeriesScraper, ScrapedBook, clean_text, http_get_with_retry


class OpenLibraryScraper(BaseSeriesScraper):
    name = "openlibrary"

    def fetch_series(self, url: str, max_pages: int = 2) -> list[ScrapedBook]:
        books: list[ScrapedBook] = []
        parsed = urlparse(url)
        qs = parse_qs(parsed.query)
        params: dict[str, str | int] = {"limit": 20}
        if "q" in qs and qs["q"]:
            params["q"] = qs["q"][0]
        if "publisher" in qs and qs["publisher"]:
            params["publisher"] = qs["publisher"][0]
        if "title" in qs and qs["title"]:
            params["title"] = qs["title"][0]
        if len(params) == 1:
            return books

        seen_keys: set[str] = set()
        with httpx.Client(headers=HTTP_HEADERS, follow_redirects=True, timeout=20.0) as client:
            for page in range(1, max_pages + 1):
                req_params = {**params, "page": page}
                resp = http_get_with_retry(client, "https://openlibrary.org/search.json", params=req_params)
                if resp.status_code != 200:
                    break
                data = resp.json()
                docs = data.get("docs") or []
                if not docs:
                    break

                for doc in docs:
                    key = str(doc.get("key") or "")
                    if not key or key in seen_keys:
                        continue
                    seen_keys.add(key)

                    title = clean_text(str(doc.get("title") or ""))
                    if not title:
                        continue
                    authors = doc.get("author_name") or []
                    author = clean_text(str(authors[0])) if authors else ""
                    publishers = doc.get("publisher") or []
                    publisher = clean_text(str(publishers[0])) if publishers else ""
                    isbns = doc.get("isbn") or []
                    isbn = clean_text(str(isbns[0])) if isbns else ""
                    cover_i = doc.get("cover_i")
                    cover_url = f"https://covers.openlibrary.org/b/id/{cover_i}-M.jpg" if cover_i else ""
                    year = str(doc.get("first_publish_year") or "")
                    pages = str(doc.get("number_of_pages_median") or "")
                    source_url = f"https://openlibrary.org{key}" if key.startswith("/") else ""

                    books.append(
                        ScrapedBook(
                            title=title,
                            author=author,
                            publisher=publisher,
                            cover_url=cover_url,
                            source_url=source_url,
                            isbn=isbn,
                            pub_year=year,
                            pages=pages,
                        )
                    )
                if len(docs) < 20:
                    break

        return books
