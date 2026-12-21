"""Application configuration and default series definitions."""
from pathlib import Path
import os
import sys

IS_FROZEN = bool(getattr(sys, "frozen", False))
PROJECT_DIR = Path(__file__).resolve().parent.parent
BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", PROJECT_DIR)) if IS_FROZEN else PROJECT_DIR

if IS_FROZEN:
    _local_app_data = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
    DATA_DIR = _local_app_data / "Libretto" / "data"
else:
    DATA_DIR = PROJECT_DIR / "data"

COVERS_DIR = DATA_DIR / "covers"
BACKUPS_DIR = DATA_DIR / "backups"
DB_PATH = DATA_DIR / "kitap_takip.db"

_ver_file = BUNDLE_DIR / "VERSION.txt"
APP_VERSION = _ver_file.read_text(encoding="utf-8").strip() if _ver_file.exists() else "1.0.0"

# Default Excel folder on the user's Desktop (can be overridden via KITAP_EXCEL_DIR env or Settings UI)
DEFAULT_EXCEL_DIR = Path(os.environ.get("KITAP_EXCEL_DIR", str(Path.home() / "Desktop" / "Kitap")))

# Ensure data directories exist
for _d in (DATA_DIR, COVERS_DIR, BACKUPS_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# Pre-configured publisher series mappings for Kitap Dizileri.xlsx
DEFAULT_SERIES_CONFIG = {
    "Hasan Âli Yücel Klasikleri": {
        "publisher": "Türkiye İş Bankası Kültür Yayınları",
        "adapter": "iskultur",
        "source_url": "https://www.iskultur.com.tr/kitap/hasan-ali-yucel-klasikleri",
        "auto_update": True,
    },
    "Modern Dünya Klasikleri": {
        "publisher": "Türkiye İş Bankası Kültür Yayınları",
        "adapter": "iskultur",
        "source_url": "https://www.iskultur.com.tr/kitap/modern-klasikler",
        "auto_update": True,
    },
    "Modern Türk Ed. Klasikleri": {
        "publisher": "Türkiye İş Bankası Kültür Yayınları",
        "adapter": "iskultur",
        "source_url": "https://www.iskultur.com.tr/kitap/modern-turk-edebiyati-klasikleri",
        "auto_update": True,
    },
    "Türk Edebiyatı Klasikleri": {
        "publisher": "Türkiye İş Bankası Kültür Yayınları",
        "adapter": "iskultur",
        "source_url": "https://www.iskultur.com.tr/kitap/turk-edebiyati-klasikleri",
        "auto_update": True,
    },
    "Kâzım Taşkent Klasikleri": {
        "publisher": "Yapı Kredi Yayınları",
        "adapter": "kitapambari",
        "source_url": "https://www.kitapambari.com/arama?q=Kaz%C4%B1m+Ta%C5%9Fkent+Klasik+Yap%C4%B1tlar",
        "auto_update": True,
    },
    "İletişim Klasikleri": {
        "publisher": "İletişim Yayınları",
        "adapter": "iletisim",
        "source_url": "https://iletisim.com.tr/dizi/iletisim-klasikleri/105",
        "auto_update": True,
    },
    "İthaki Modern": {
        "publisher": "İthaki Yayınları",
        "adapter": "ithaki",
        "source_url": "https://www.ithakiyayingrubu.com/ithaki-modern",
        "auto_update": True,
    },
}

HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7",
}
