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
from app.scrapers.dogan import DoganScraper
from app.scrapers.yordam import YordamScraper
from app.scrapers.timas import TimasScraper
from app.scrapers.ketebe import KetebeScraper
from app.scrapers.otuken import OtukenScraper
from app.scrapers.dr import DrScraper
from app.scrapers.openlibrary import OpenLibraryScraper
from app.scrapers.multisource import MultiSourceScraper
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
    "dogan": DoganScraper(),
    "yordam": YordamScraper(),
    "timas": TimasScraper(),
    "ketebe": KetebeScraper(),
    "otuken": OtukenScraper(),
    "dr": DrScraper(),
    "openlibrary": OpenLibraryScraper(),
    "multisource": MultiSourceScraper(),
    "generic": GenericScraper(),
}


def detect_adapter_handler(url: str) -> str:
    """Internal domain-to-parser router used by the unified multisource adapter."""
    parsed = urlparse(url)
    host = (parsed.netloc or "").lower()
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
    if "dogankitap.com.tr" in host:
        return "dogan"
    if "yordamkitap.com" in host:
        return "yordam"
    if "timas.com.tr" in host:
        return "timas"
    if "ketebe.com" in host:
        return "ketebe"
    if "otuken.com.tr" in host:
        return "otuken"
    if "dr.com.tr" in host:
        return "dr"
    if "openlibrary.org" in host:
        return "openlibrary"
    return "generic"


def detect_adapter(url: str) -> str:
    """Keep public adapter detection compatible while routing unknown/multisource URLs cleanly."""
    parsed = urlparse(url)
    if (parsed.scheme or "").lower() == "multisource":
        return "multisource"
    return detect_adapter_handler(url)


def get_scraper(adapter: str, url: str = "") -> BaseSeriesScraper:
    """Always returns the unified multisource adapter when no explicit legacy key is requested."""
    if adapter == "multisource" or not adapter or adapter == "auto":
        return SCRAPERS["multisource"]
    if adapter in SCRAPERS:
        return SCRAPERS[adapter]
    return SCRAPERS["multisource"]
