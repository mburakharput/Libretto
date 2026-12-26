"""Scraper registry and URL-based adapter auto-detection."""
from __future__ import annotations

from urllib.parse import urlparse

from app.scrapers.base import BaseSeriesScraper
from app.scrapers.iskultur import IskulturScraper
from app.scrapers.iletisim import IletisimScraper
from app.scrapers.ithaki import IthakiScraper
from app.scrapers.kitapyurdu import KitapyurduScraper
from app.scrapers.bkmkitap import BkmKitapScraper
from app.scrapers.kitapambari import KitapambariScraper
from app.scrapers.alfa import AlfaScraper
from app.scrapers.everest import EverestScraper
from app.scrapers.ayrinti import AyrintiScraper
from app.scrapers.sel import SelScraper
from app.scrapers.jaguar import JaguarScraper
from app.scrapers.generic import GenericScraper

SCRAPERS: dict[str, BaseSeriesScraper] = {
    "iskultur": IskulturScraper(),
    "iletisim": IletisimScraper(),
    "ithaki": IthakiScraper(),
    "kitapyurdu": KitapyurduScraper(),
    "bkmkitap": BkmKitapScraper(),
    "kitapambari": KitapambariScraper(),
    "alfa": AlfaScraper(),
    "everest": EverestScraper(),
    "ayrinti": AyrintiScraper(),
    "sel": SelScraper(),
    "jaguar": JaguarScraper(),
    "generic": GenericScraper(),
}


def detect_adapter(url: str) -> str:
    host = (urlparse(url).netloc or "").lower()
    if "iskultur.com.tr" in host:
        return "iskultur"
    if "iletisim.com.tr" in host:
        return "iletisim"
    if "ithakiyayingrubu.com" in host or "ithaki.com.tr" in host:
        return "ithaki"
    if "kitapyurdu.com" in host:
        return "kitapyurdu"
    if "bkmkitap.com" in host:
        return "bkmkitap"
    if "kitapambari.com" in host:
        return "kitapambari"
    if "alfakitap.com" in host:
        return "alfa"
    if "everestyayinlari.com" in host:
        return "everest"
    if "ayrintiyayingrubu.com" in host or "ayrintiyayinlari.com.tr" in host:
        return "ayrinti"
    if "selyayincilik.com" in host:
        return "sel"
    if "jaguarkitap.com" in host:
        return "jaguar"
    return "generic"


def get_scraper(adapter: str, url: str = "") -> BaseSeriesScraper:
    if adapter and adapter in SCRAPERS:
        return SCRAPERS[adapter]
    detected = detect_adapter(url)
    return SCRAPERS.get(detected, SCRAPERS["generic"])
