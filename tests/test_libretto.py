"""Automated test suite for Libretto (offline-safe unit, Excel sync, and API tests)."""
from __future__ import annotations

from pathlib import Path
import openpyxl
import pytest
from fastapi.testclient import TestClient

from app import config, db, excel_sync
from app.main import app
from app.scrapers import detect_adapter
from app.scrapers.base import detect_edition, normalize_title
from app.scrapers.details import _publishers_match


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch):
    """Run tests against an isolated temporary SQLite DB and backup dir."""
    test_db = tmp_path / "test_libretto.db"
    test_backups = tmp_path / "backups"
    test_backups.mkdir()
    monkeypatch.setattr(db, "DB_PATH", test_db)
    monkeypatch.setattr(excel_sync, "BACKUPS_DIR", test_backups)
    db.init_db()
    return tmp_path


def test_turkish_title_normalization():
    assert normalize_title("İSTANBUL'DA BİR GECE") == "istanbul da bir gece"
    assert normalize_title("Suç ve Ceza (Ciltli)") == "suc ve ceza"
    assert normalize_title("Sefiller (2 Cilt)") == "sefiller"
    assert normalize_title("Gurur ve Önyargı") == normalize_title("Gurur ve Onyargi")


def test_cover_edition_detection():
    assert detect_edition("Suç ve Ceza") == "paperback"
    assert detect_edition("Suç ve Ceza – Ciltli") == "hardcover"
    assert detect_edition("Almagest (Ciltli)") == "hardcover"
    assert detect_edition("Sineklerin Tanrısı - Sert Kapak") == "sert_kapak"
    assert detect_edition("Kitap", "https://example.com/kitap-sert-kapak.aspx") == "sert_kapak"


def test_adapter_detection():
    assert detect_adapter("https://www.iskultur.com.tr/kitap/modern-klasikler") == "iskultur"
    assert detect_adapter("https://iletisim.com.tr/dizi/iletisim-klasikleri/105") == "iletisim"
    assert detect_adapter("https://www.ithakiyayingrubu.com/ithaki-modern") == "ithaki"
    assert detect_adapter("https://www.kitapambari.com/arama?q=test") == "kitapambari"
    assert detect_adapter("https://www.kitapyurdu.com/dizi/test/1.html") == "kitapyurdu"
    assert detect_adapter("https://www.example.com/books") == "generic"


def test_publisher_matching():
    assert _publishers_match("Türkiye İş Bankası Kültür Yayınları", "İŞ BANKASI KÜLTÜR YAYINLARI")
    assert _publishers_match("İş Bankası Kültür Y.", "Türkiye İş Bankası Kültür Yayınları")
    assert _publishers_match("YKY Yayınları", "Yapı Kredi Yayınları")
    assert not _publishers_match("Türkiye İş Bankası Kültür Yayınları", "İletişim Yayınları")


def test_excel_import_append_and_status_export(isolated_env: Path):
    xlsx = isolated_env / "Kitap Dizileri.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "İthaki Modern"
    ws.append([1, "İhtiyarlara Yer Yok", "Cormac McCarthy"])
    ws.append([2, "Madde 22", "Joseph Heller"])
    wb.save(xlsx)
    wb.close()

    # 1. Import
    st = excel_sync.import_excel_file(xlsx)
    assert st["books_added"] == 2
    series = db.list_series_with_stats()[0]
    assert series["name"] == "İthaki Modern"
    assert series["total_books"] == 2

    # 2. Append new book with automatic backup
    res = excel_sync.append_books_to_excel(str(xlsx), "İthaki Modern", [{"title": "Yol", "author": "Cormac McCarthy"}])
    assert res["written"] == 1
    assert res["backup"] and Path(res["backup"]).exists()

    wb2 = openpyxl.load_workbook(xlsx)
    assert wb2["İthaki Modern"].cell(row=3, column=2).value == "Yol"
    wb2.close()

    # 3. Bi-directional status export back to Excel
    books = db.list_books(series_id=series["id"])
    db.update_book(books[0]["id"], {"owned": 1, "read_status": "read"})
    exp = excel_sync.sync_statuses_to_excel(series["id"])
    assert exp["ok"] is True
    assert exp["updated_rows"] >= 1

    wb3 = openpyxl.load_workbook(xlsx)
    # Row 1 should now have the soft green 'Okundu' fill
    assert wb3["İthaki Modern"].cell(row=1, column=2).fill.start_color.rgb.endswith("DCFCE7")
    wb3.close()


def test_fastapi_endpoints_offline(isolated_env: Path):
    client = TestClient(app)
    assert client.get("/").status_code == 200
    assert "Libretto" in client.get("/").text
    assert "/static/vendor/tailwindcss.js" in client.get("/").text
    assert client.get("/favicon.ico").status_code == 200
    assert client.get("/static/vendor/tailwindcss.js").status_code == 200
    stats = client.get("/api/stats")
    assert stats.status_code == 200
    assert "wishlist_books" in stats.json()["stats"]
