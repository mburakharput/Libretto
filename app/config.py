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
    "Alfa Klasikler": {
        "publisher": "Alfa Yayınları",
        "adapter": "alfa",
        "source_url": "https://www.alfakitap.com/edebiyat/klasikler",
        "auto_update": True,
    },
    "Alfa Çağdaş Dünya Edebiyatı": {
        "publisher": "Alfa Yayınları",
        "adapter": "alfa",
        "source_url": "https://www.alfakitap.com/cagdas-dunya-edebiyati",
        "auto_update": True,
    },
    "Everest Edebiyat": {
        "publisher": "Everest Yayınları",
        "adapter": "everest",
        "source_url": "https://everestyayinlari.com/edebiyat/edebiyat",
        "auto_update": True,
    },
    "Ayrıntı Yeraltı Edebiyatı": {
        "publisher": "Ayrıntı Yayınları",
        "adapter": "ayrinti",
        "source_url": "https://ayrintiyayingrubu.com/yeralti-edebiyati",
        "auto_update": True,
    },
    "Ayrıntı İnceleme": {
        "publisher": "Ayrıntı Yayınları",
        "adapter": "ayrinti",
        "source_url": "https://ayrintiyayingrubu.com/inceleme",
        "auto_update": True,
    },
    "KlasikSel": {
        "publisher": "Sel Yayıncılık",
        "adapter": "sel",
        "source_url": "https://www.selyayincilik.com/kitaplar/klasiksel",
        "auto_update": True,
    },
    "Sel Kültürel Tarih Kitaplığı": {
        "publisher": "Sel Yayıncılık",
        "adapter": "sel",
        "source_url": "https://www.selyayincilik.com/kitaplar/kulturel-tarih-kitapligi/",
        "auto_update": True,
    },
    "Sel Kötünün Estetiği Dizisi": {
        "publisher": "Sel Yayıncılık",
        "adapter": "sel",
        "source_url": "https://www.selyayincilik.com/kitaplar/kotunun-estetigi-dizisi/",
        "auto_update": True,
    },
    "Can Kısa Klasikler": {
        "publisher": "Can Yayınları",
        "adapter": "kitapambari",
        "source_url": "https://www.kitapambari.com/arama?q=Can+K%C4%B1sa+Klasikler",
        "auto_update": True,
    },
    "Prospero Serisi": {
        "publisher": "Jaguar Kitap",
        "adapter": "jaguar",
        "source_url": "https://jaguarkitap.com/kitaplar/prospero-serisi/",
        "auto_update": True,
    },
    # --- Doğan Kitap ---
    "Doğan Klasikler": {
        "publisher": "Doğan Kitap",
        "adapter": "dogan",
        "source_url": "https://www.dogankitap.com.tr/kitaplarimiz/klasikler",
        "auto_update": True,
    },
    "Doğan Popüler Bilim (Logos)": {
        "publisher": "Doğan Kitap",
        "adapter": "dogan",
        "source_url": "https://www.dogankitap.com.tr/kitaplarimiz/populer-bilim-logos",
        "auto_update": True,
    },
    "Doğan Polisiye / Gerilim": {
        "publisher": "Doğan Kitap",
        "adapter": "dogan",
        "source_url": "https://www.dogankitap.com.tr/kitaplarimiz/polisiye-gerilim",
        "auto_update": True,
    },
    "Doğan Bilim Kurgu": {
        "publisher": "Doğan Kitap",
        "adapter": "dogan",
        "source_url": "https://www.dogankitap.com.tr/kitaplarimiz/bilim-kurgu",
        "auto_update": True,
    },
    # --- Yordam Kitap ---
    "Yordam Marksist Klasikler": {
        "publisher": "Yordam Kitap",
        "adapter": "yordam",
        "source_url": "https://www.yordamkitap.com/kitaplar/marksist-klasikler-dizisi",
        "auto_update": True,
    },
    "Yordam Klasikler": {
        "publisher": "Yordam Kitap",
        "adapter": "yordam",
        "source_url": "https://www.yordamkitap.com/kitaplar-klasikler",
        "auto_update": True,
    },
    # --- Timaş Yayınları ---
    "Timaş Klasikler": {
        "publisher": "Timaş Yayınları",
        "adapter": "timas",
        "source_url": "https://timas.com.tr/klasik-kitaplar",
        "auto_update": True,
    },
    # --- Ketebe Yayınları ---
    "Ketebe Klasikler": {
        "publisher": "Ketebe Yayınları",
        "adapter": "ketebe",
        "source_url": "https://www.ketebe.com/ketebe-klasikler",
        "auto_update": True,
    },
    "Ketebe Felsefe-Bilim Dizisi": {
        "publisher": "Ketebe Yayınları",
        "adapter": "ketebe",
        "source_url": "https://www.ketebe.com/felsefe-bilim-dizisi",
        "auto_update": True,
    },
    "Ketebe Dünya Klasikleri": {
        "publisher": "Ketebe Yayınları",
        "adapter": "ketebe",
        "source_url": "https://www.ketebe.com/dunya-klasikleri",
        "auto_update": True,
    },
    "Ketebe Klasik İslam Düşüncesi": {
        "publisher": "Ketebe Yayınları",
        "adapter": "ketebe",
        "source_url": "https://www.ketebe.com/klasik-islam-dusuncesi",
        "auto_update": True,
    },
    # --- Prestigious Series via Kitapambarı (Cloudflare / Search-based) ---
    "İş Bankası Bilim Dizisi": {
        "publisher": "Türkiye İş Bankası Kültür Yayınları",
        "adapter": "iskultur",
        "source_url": "https://www.iskultur.com.tr/kitap/bilim-dizisi",
        "auto_update": True,
    },
    "Kronik Kitap Osprey": {
        "publisher": "Kronik Kitap",
        "adapter": "kitapambari",
        "source_url": "https://www.kitapambari.com/arama?q=Kronik+Kitap+Osprey",
        "auto_update": True,
    },
    "YKY Cogito": {
        "publisher": "Yapı Kredi Yayınları",
        "adapter": "kitapambari",
        "source_url": "https://www.kitapambari.com/arama?q=Cogito",
        "auto_update": True,
    },
    "YKY Doğan Kardeş": {
        "publisher": "Yapı Kredi Yayınları",
        "adapter": "kitapambari",
        "source_url": "https://www.kitapambari.com/arama?q=Do%C4%9Fan+Karde%C5%9F",
        "auto_update": True,
    },
    # --- Ötüken Neşriyat ---
    "Ötüken Dünya Klasikleri": {
        "publisher": "Ötüken Neşriyat",
        "adapter": "otuken",
        "source_url": "https://otuken.com.tr/modul/dunya-klasikleri",
        "auto_update": True,
    },
    "Ötüken Türk Klasikleri": {
        "publisher": "Ötüken Neşriyat",
        "adapter": "otuken",
        "source_url": "https://otuken.com.tr/modul/turk-klasikleri",
        "auto_update": True,
    },
    "Ötüken Modern Klasikler": {
        "publisher": "Ötüken Neşriyat",
        "adapter": "otuken",
        "source_url": "https://otuken.com.tr/modul/modern-klasikler",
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
