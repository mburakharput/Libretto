"""Unified multi-source scraper adapter.

Queries all configured/available Turkish book sources for a series or search
query, filters for publisher consistency, deduplicates by Turkish-normalized
title, and merges the richest metadata from each matching source.
"""
from __future__ import annotations

from urllib.parse import parse_qs, quote_plus, urlparse

from app.scrapers.base import BaseSeriesScraper, ScrapedBook, normalize_title


_PUB_ALIASES = {
    "yky": "yapi kredi",
    "iskultur": "is bankasi kultur",
    "is bankasi": "is bankasi kultur",
}


def _norm_pub(text: str) -> str:
    n = normalize_title(text or "")
    return _PUB_ALIASES.get(n, n)


def _publisher_matches(expected: str, actual: str) -> bool:
    if not expected:
        return True
    if not actual:
        # Keep records missing publisher info only when we have no publisher filter mismatch
        return True
    exp = _norm_pub(expected)
    act = _norm_pub(actual)
    if not exp or not act:
        return True
    if exp in act or act in exp:
        return True
    exp_tokens = {t for t in exp.split() if t not in {"yayinlari", "yayincilik", "kitap", "turkiye"}}
    act_tokens = {t for t in act.split() if t not in {"yayinlari", "yayincilik", "kitap", "turkiye"}}
    return bool(exp_tokens and act_tokens and exp_tokens.intersection(act_tokens))


def _merge_books(existing: ScrapedBook, incoming: ScrapedBook, source_name: str) -> ScrapedBook:
    """Merge metadata from two matching records, preferring non-empty richer values."""
    for field_name in ("author", "publisher", "cover_url", "source_url", "description", "translator", "pages", "pub_year", "isbn"):
        if not getattr(existing, field_name) and getattr(incoming, field_name):
            setattr(existing, field_name, getattr(incoming, field_name))
    sources = list(existing.extra.get("sources", []))
    if source_name not in sources:
        sources.append(source_name)
    existing.extra["sources"] = sources
    existing.extra["match_count"] = len(sources)
    return existing


def parse_multisource_url(url: str) -> dict[str, str]:
    """Parse a multisource:// URI or fall back to extracting query params from a regular URL."""
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)

    def _first(*keys: str) -> str:
        for k in keys:
            vals = qs.get(k)
            if vals and vals[0].strip():
                return vals[0].strip()
        return ""

    return {
        "query": _first("q", "query", "filter_name"),
        "publisher": _first("publisher", "pub"),
        "kitapambari_url": _first("kitapambari_url", "ka_url"),
        "dr_url": _first("dr_url"),
        "kitapyurdu_url": _first("kitapyurdu_url", "ky_url"),
        "bkmkitap_url": _first("bkmkitap_url", "bkm_url"),
        "direct_url": _first("direct_url", "url"),
    }


class MultiSourceScraper(BaseSeriesScraper):
    """Searches multiple sources and returns deduplicated, consistent results."""

    name = "multisource"

    def _build_targets(self, url: str) -> tuple[str, list[tuple[str, str]]]:
        """Return (expected_publisher, list of (adapter_name, target_url))."""
        cfg = parse_multisource_url(url)
        expected_pub = cfg["publisher"]
        query = cfg["query"]
        targets: list[tuple[str, str]] = []

        if cfg["direct_url"]:
            targets.append(("generic", cfg["direct_url"]))
        if cfg["kitapyurdu_url"]:
            targets.append(("kitapyurdu", cfg["kitapyurdu_url"]))
        if cfg["bkmkitap_url"]:
            targets.append(("bkmkitap", cfg["bkmkitap_url"]))
        if cfg["dr_url"]:
            targets.append(("dr", cfg["dr_url"]))
        elif query:
            targets.append(("dr", f"https://www.dr.com.tr/search?q={quote_plus(query)}"))
        if cfg["kitapambari_url"]:
            targets.append(("kitapambari", cfg["kitapambari_url"]))
        elif query:
            targets.append(("kitapambari", f"https://www.kitapambari.com/arama?q={quote_plus(query)}"))
        if query:
            ol_params = f"q={quote_plus(query)}"
            if expected_pub:
                ol_params += f"&publisher={quote_plus(expected_pub)}"
            targets.append(("openlibrary", f"https://openlibrary.org/search.json?{ol_params}"))

        # If caller passed a plain http(s) URL without multisource://, auto-route to the matching handler
        if not targets and url.startswith(("http://", "https://")):
            from app.scrapers import detect_adapter_handler
            handler = detect_adapter_handler(url)
            targets.append((handler, url))

        return expected_pub, targets

    def _fetch_one(self, adapter_name: str, target_url: str, max_pages: int) -> list[ScrapedBook]:
        from app.scrapers import SCRAPERS

        scraper = SCRAPERS.get(adapter_name)
        if not scraper or scraper is self:
            return []
        return scraper.fetch_series(target_url, max_pages=max_pages)

    def fetch_series(self, url: str, max_pages: int = 5) -> list[ScrapedBook]:
        expected_pub, targets = self._build_targets(url)
        merged: dict[str, ScrapedBook] = {}
        order: list[str] = []

        for adapter_name, target_url in targets:
            try:
                found = self._fetch_one(adapter_name, target_url, max_pages=max_pages)
            except Exception:
                # Graceful fallback: keep collecting from remaining sources
                continue

            for book in found:
                if not book.title:
                    continue
                if not _publisher_matches(expected_pub, book.publisher):
                    continue
                key = normalize_title(book.title)
                if not key:
                    continue
                if key in merged:
                    _merge_books(merged[key], book, adapter_name)
                else:
                    book.extra["sources"] = [adapter_name]
                    book.extra["match_count"] = 1
                    merged[key] = book
                    order.append(key)

        results = [merged[k] for k in order]
        # Prefer books confirmed by more sources while preserving discovery order as tie-breaker
        results.sort(key=lambda b: b.extra.get("match_count", 1), reverse=True)
        return results
