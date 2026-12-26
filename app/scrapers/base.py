"""Base scraper utilities and Turkish-aware title normalization."""
from __future__ import annotations

from dataclasses import dataclass, field
import re
import time
import unicodedata


TR_LOWER_MAP = str.maketrans({
    "I": "ı",
    "İ": "i",
    "Ş": "ş",
    "Ğ": "ğ",
    "Ü": "ü",
    "Ö": "ö",
    "Ç": "ç",
    "Â": "a",
    "â": "a",
    "Î": "i",
    "î": "i",
    "Û": "u",
    "û": "u",
})


def normalize_title(text: str) -> str:
    """Normalize Turkish book titles for reliable deduplication."""
    if not text:
        return ""
    s = text.strip().translate(TR_LOWER_MAP).lower()
    # Remove parenthetical edition notes like "(2 Cilt)", "(Ciltli)", "(Karton Kapak)"
    s = re.sub(r"\((?:ciltli|karton kapak|ciltsiz|özel baskı|tam metin|cep boy|\d+\s*cilt)\)", "", s)
    # Remove trailing edition suffixes
    s = re.sub(r"\b(ciltli|karton kapak|ciltsiz)\b", "", s)
    # Strip accents
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    # Map Turkish dotless i to i for loose matching across ascii/tr variants
    s = s.replace("ı", "i")
    # Remove punctuation
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def clean_text(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def detect_edition(title: str, url: str = "") -> str:
    """Detect cover type: 'sert_kapak' (Sert Kapak), 'hardcover' (Ciltli), or 'paperback' (Karton/Normal Kapak)."""
    combined = f"{title or ''} {url or ''}".translate(TR_LOWER_MAP).lower()
    if re.search(r"sert\s+kapak|\(sert\s+kapak\)|-sert-kapak", combined):
        return "sert_kapak"
    if re.search(r"\bciltli\b|\(ciltli\)|-ciltli", combined):
        return "hardcover"
    return "paperback"


@dataclass
class ScrapedBook:
    title: str
    author: str = ""
    publisher: str = ""
    cover_url: str = ""
    source_url: str = ""
    description: str = ""
    translator: str = ""
    pages: str = ""
    pub_year: str = ""
    isbn: str = ""
    order_no: int | None = None
    edition: str = ""
    extra: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.edition:
            self.edition = detect_edition(self.title, self.source_url)

    @property
    def normalized_title(self) -> str:
        return normalize_title(self.title)


def http_get_with_retry(client, url: str, retries: int = 2, backoff: float = 0.8, **kwargs):
    """Fetch a URL with simple retry/backoff for transient network errors or 429/5xx."""
    last_exc = None
    for attempt in range(retries + 1):
        try:
            resp = client.get(url, **kwargs)
            if resp.status_code in (429, 502, 503, 504) and attempt < retries:
                time.sleep(backoff * (attempt + 1))
                continue
            return resp
        except Exception as exc:
            last_exc = exc
            if attempt < retries:
                time.sleep(backoff * (attempt + 1))
                continue
            raise
    if last_exc is not None:
        raise last_exc


class BaseSeriesScraper:
    name: str = "base"

    def fetch_series(self, url: str, max_pages: int = 30) -> list[ScrapedBook]:
        raise NotImplementedError
