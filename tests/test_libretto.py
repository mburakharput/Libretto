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


def test_sqlite_wal_and_tags_migration(isolated_env: Path):
    with db.get_conn() as conn:
        mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(books)").fetchall()}
    assert str(mode).lower() == "wal"
    assert "tags" in cols


def test_sync_defaults_manual_book_tags_and_backup(isolated_env: Path, monkeypatch):
    monkeypatch.setattr("app.main.BACKUPS_DIR", isolated_env / "backups")
    client = TestClient(app)

    # 1. Sync defaults adds all configured prestigious series
    r = client.post("/api/series/sync-defaults")
    assert r.status_code == 200
    data = r.json()
    assert data["added_count"] == len(config.DEFAULT_SERIES_CONFIG)
    # Second call is idempotent
    r2 = client.post("/api/series/sync-defaults")
    assert r2.json()["added_count"] == 0

    series_id = client.get("/api/series").json()[0]["id"]

    # 2. Manual book creation with tags and ISBN
    created = client.post(
        "/api/books",
        json={
            "series_id": series_id,
            "title": "Dönüşüm",
            "author": "Franz Kafka",
            "isbn": "9789754581234",
            "tags": "klasik, almanya",
            "owned": 1,
            "read_status": "read",
        },
    )
    assert created.status_code == 200
    book = created.json()
    assert book["title"] == "Dönüşüm"
    assert book["isbn"] == "9789754581234"
    assert book["tags"] == "klasik, almanya"

    # 3. Filter by tag
    filtered = client.get("/api/books", params={"tag": "almanya"}).json()
    assert len(filtered) == 1
    assert filtered[0]["id"] == book["id"]

    # 4. SQLite online backup export
    bk = client.get("/api/backup/export")
    assert bk.status_code == 200
    assert bk.json()["ok"] is True
    assert Path(bk.json()["path"]).exists()
    assert bk.json()["size_bytes"] > 0


def test_new_publisher_adapter_detection():
    assert detect_adapter("https://www.dogankitap.com.tr/kitaplarimiz/klasikler") == "dogan"
    assert detect_adapter("https://www.yordamkitap.com/kitaplar/marksist-klasikler-dizisi") == "yordam"
    assert detect_adapter("https://timas.com.tr/klasik-kitaplar") == "timas"
    assert detect_adapter("https://www.ketebe.com/ketebe-klasikler") == "ketebe"
    assert detect_adapter("https://www.alfakitap.com/edebiyat/klasikler") == "alfa"
    assert detect_adapter("https://everestyayinlari.com/edebiyat/edebiyat") == "everest"
    assert detect_adapter("https://ayrintiyayingrubu.com/yeralti-edebiyati") == "ayrinti"
    assert detect_adapter("https://www.selyayincilik.com/kitaplar/klasiksel") == "sel"
    assert detect_adapter("https://jaguarkitap.com/kitaplar/prospero-serisi/") == "jaguar"


def test_new_scrapers_parse_html_fixtures(monkeypatch):
    from app.scrapers import dogan, yordam, timas, ketebe

    class _FakeResp:
        def __init__(self, text: str, status_code: int = 200):
            self.text = text
            self.status_code = status_code

    def _mock(module, html: str):
        monkeypatch.setattr(module, "http_get_with_retry", lambda _c, _u: _FakeResp(html))

    _mock(
        dogan,
        '<div class="kitap"><a class="kitapkare" href="/kitap/venedikte-olum">'
        '<img src="/img/v.jpg" alt="Venedik\'te Ölüm"/>'
        '<div class="k-baslik"><p>Venedik\'te Ölüm</p></div>'
        '<div class="k-yazar">Thomas Mann</div></a></div>',
    )
    b = dogan.DoganScraper().fetch_series("https://www.dogankitap.com.tr/kitaplarimiz/klasikler", max_pages=1)
    assert len(b) == 1 and b[0].title == "Venedik'te Ölüm" and b[0].author == "Thomas Mann"

    _mock(
        yordam,
        '<div class="home_item_prd"><div class="image_container">'
        '<a href="https://www.yordamkitap.com/felsefenin-sefaleti"><img data-src="https://cdn/f.webp"/></a></div>'
        '<div class="name"><a href="https://www.yordamkitap.com/felsefenin-sefaleti">FELSEFENİN SEFALETİ</a></div>'
        '<div class="writer"><a href="/karl-marx">Karl MARX</a></div></div>',
    )
    b = yordam.YordamScraper().fetch_series("https://www.yordamkitap.com/kitaplar/marksist-klasikler-dizisi", max_pages=1)
    assert len(b) == 1 and b[0].title == "Felsefenin Sefaleti" and b[0].author == "Karl MARX"

    _mock(
        timas,
        '<div class="product-item" data-toggle="product">'
        '<a data-toggle="product-url" href="/beyaz-zambaklar-ulkesinde" title="Beyaz Zambaklar Ülkesinde">'
        '<img data-toggle="product-image" data-src="https://timas.com.tr/b.jpg"/></a></div>',
    )
    b = timas.TimasScraper().fetch_series("https://timas.com.tr/klasik-kitaplar", max_pages=1)
    assert len(b) == 1 and b[0].title == "Beyaz Zambaklar Ülkesinde"

    _mock(
        ketebe,
        '<div data-toggle="product">'
        '<a data-toggle="product-url" href="/ayasli-ile-kiracilari" title="Ayaşlı İle Kiracıları">'
        '<img data-toggle="product-image" data-src="https://ketebe.tsoftstatic.com/a.jpg"/></a></div>',
    )
    b = ketebe.KetebeScraper().fetch_series("https://www.ketebe.com/ketebe-klasikler", max_pages=1)
    assert len(b) == 1 and b[0].title == "Ayaşlı İle Kiracıları"


def test_multisource_adapter_merges_filters_and_recovers(monkeypatch):
    from app.scrapers.base import ScrapedBook
    from app.scrapers.multisource import MultiSourceScraper

    assert detect_adapter("multisource://search?q=Can+Kisa+Klasikler&publisher=Can") == "multisource"

    scraper = MultiSourceScraper()

    def fake_fetch_one(adapter_name: str, _target_url: str, max_pages: int):
        if adapter_name == "kitapyurdu":
            raise RuntimeError("transient error")
        if adapter_name == "bkmkitap":
            return [
                ScrapedBook(title="Dönüşüm", author="Franz Kafka", publisher="Yapı Kredi Yayınları", cover_url=""),
                ScrapedBook(title="İlgisiz Kitap", author="Biri", publisher="Başka Yayınevi"),
            ]
        if adapter_name == "kitapambari":
            return [
                ScrapedBook(title="Dönüşüm (Ciltli)", author="", publisher="YKY", cover_url="https://img/d.jpg"),
                ScrapedBook(title="Dava", author="Franz Kafka", publisher="Yapı Kredi Yayınları"),
            ]
        return []

    monkeypatch.setattr(scraper, "_fetch_one", fake_fetch_one)
    url = (
        "multisource://search?q=Kafka&publisher=Yap%C4%B1+Kredi+Yay%C4%B1nlar%C4%B1"
        "&ky_url=https://www.kitapyurdu.com/dizi/x/1.html"
        "&bkm_url=https://www.bkmkitap.com/dizi-x"
    )
    results = scraper.fetch_series(url, max_pages=1)
    assert len(results) == 2
    # 'Dönüşüm' matched 2 sources so it comes first with merged author + cover
    assert results[0].title == "Dönüşüm"
    assert results[0].author == "Franz Kafka"
    assert results[0].cover_url == "https://img/d.jpg"
    assert results[0].extra["match_count"] == 2
    assert set(results[0].extra["sources"]) == {"bkmkitap", "kitapambari"}
    # Unrelated publisher filtered out
    assert all(r.title != "İlgisiz Kitap" for r in results)


def test_otuken_and_dr_scrapers(monkeypatch):
    from app.scrapers import otuken, dr

    assert detect_adapter("https://otuken.com.tr/modul/dunya-klasikleri") == "otuken"
    assert detect_adapter("https://www.dr.com.tr/search?q=test") == "dr"

    class _FakeResp:
        def __init__(self, text: str, status_code: int = 200):
            self.text = text
            self.status_code = status_code

    monkeypatch.setattr(
        otuken,
        "http_get_with_retry",
        lambda _c, _u: _FakeResp(
            '<div class="bookcard">'
            '<a class="bookcardname" href="/kitap/aclik-1">Açlık</a>'
            '<a class="bookcardwriter" href="/kitap/aclik-1">Knut Hamsun</a>'
            '<img src="https://otukenyayinlari.com/media/a.webp"/></div>'
        ),
    )
    ob = otuken.OtukenScraper().fetch_series("https://otuken.com.tr/modul/dunya-klasikleri", max_pages=1)
    assert len(ob) == 1 and ob[0].title == "Açlık" and ob[0].author == "Knut Hamsun" and ob[0].publisher == "Ötüken Neşriyat"

    monkeypatch.setattr(
        dr,
        "http_get_with_retry",
        lambda _c, _u: _FakeResp(
            '<div class="product-card prd js-prd-item" '
            'data-category="/kitap/roland/urunno=1" '
            'data-gtm=\'{"item_name": "Roland Destanı", "author": "Anonim", "publisher": "Yapı Kredi Yayınları"}\'>'
            '<a class="js-search-prd-item" href="/kitap/roland/urunno=1">'
            '<img data-src="https://i.dr.com.tr/r.jpg" alt="Roland Destanı"/></a></div>'
        ),
    )
    db_res = dr.DrScraper().fetch_series("https://www.dr.com.tr/search?q=Roland", max_pages=1)
    assert len(db_res) == 1 and db_res[0].title == "Roland Destanı" and db_res[0].publisher == "Yapı Kredi Yayınları"


def test_updater_diff_backfill_and_error_logging(isolated_env: Path, monkeypatch):
    from app import updater
    from app.scrapers.base import ScrapedBook

    sid = db.upsert_series(
        name="Test Dizi",
        publisher="Test Yay",
        adapter="multisource",
        source_url="https://example.com/series",
        auto_update=True,
    )
    # Existing book missing author and cover
    existing_id = db.add_book(
        series_id=sid,
        title="Var Olan Kitap",
        normalized_title=normalize_title("Var Olan Kitap"),
        order_no=1,
    )

    class _FakeScraper:
        def fetch_series(self, _url: str, max_pages: int = 25):
            return [
                ScrapedBook(title="Var Olan Kitap", author="Yeni Yazar", cover_url="https://img/v.jpg"),
                ScrapedBook(title="Yeni Kitap", author="Başka Yazar"),
            ]

    monkeypatch.setattr(updater, "get_scraper", lambda _a, _u: _FakeScraper())
    res = updater.check_series(sid, sync_excel=False)
    assert res["ok"] is True
    assert res["new_count"] == 1
    assert res["enriched_existing"] == 1

    # Verify backfill on existing book
    ex = db.get_book(existing_id)
    assert ex["author"] == "Yeni Yazar"
    assert ex["cover_url"] == "https://img/v.jpg"

    # Verify stats expose data-completeness counters
    stats = db.get_dashboard_stats()
    assert stats["total_books"] == 2
    assert stats["missing_author_books"] == 0
    assert stats["missing_cover_books"] == 1

    # Verify error logging when scraper fails
    class _FailingScraper:
        def fetch_series(self, _url: str, max_pages: int = 25):
            raise RuntimeError("site down")

    monkeypatch.setattr(updater, "get_scraper", lambda _a, _u: _FailingScraper())
    err_res = updater.check_series(sid, sync_excel=False)
    assert err_res["ok"] is False
    logs = db.list_update_logs(limit=5)
    assert logs[0]["status"] == "error" and "site down" in logs[0]["message"]


def test_excel_edge_cases(isolated_env: Path):
    new_file = isolated_env / "created.xlsx"
    res = excel_sync.append_books_to_excel(str(new_file), "Dizi", [{"title": "X"}])
    assert res["written"] == 1 and new_file.exists()
    empty_res = excel_sync.append_books_to_excel(str(new_file), "Dizi", [])
    assert empty_res["written"] == 0


def test_cloud_backup_sync_and_enrich_status(isolated_env: Path, monkeypatch):
    cloud_dir = isolated_env / "cloud_sync"
    cloud_dir.mkdir()
    monkeypatch.setattr("app.main.BACKUPS_DIR", isolated_env / "backups")
    client = TestClient(app)

    s_res = client.post("/api/settings", json={"excel_dir": "", "sync_backup_dir": str(cloud_dir)})
    assert s_res.status_code == 200
    assert s_res.json()["sync_backup_dir"] == str(cloud_dir)

    bk = client.get("/api/backup/export")
    assert bk.status_code == 200
    synced_to = bk.json()["synced_to"]
    assert synced_to and Path(synced_to).exists()

    en_st = client.get("/api/enrich-status")
    assert en_st.status_code == 200
    assert "running" in en_st.json()


def test_openlibrary_scraper_parses_json(monkeypatch):
    from app.scrapers import openlibrary

    assert detect_adapter("https://openlibrary.org/search.json?q=Kafka") == "openlibrary"

    class _FakeResp:
        status_code = 200

        def json(self):
            return {
                "docs": [
                    {
                        "key": "/works/OL1W",
                        "title": "Dönüşüm",
                        "author_name": ["Franz Kafka"],
                        "publisher": ["Yapı Kredi Yayınları"],
                        "isbn": ["9789750806000"],
                        "first_publish_year": 1915,
                        "number_of_pages_median": 80,
                        "cover_i": 12345,
                    }
                ]
            }

    monkeypatch.setattr(openlibrary, "http_get_with_retry", lambda _c, _u, **_kw: _FakeResp())
    books = openlibrary.OpenLibraryScraper().fetch_series(
        "https://openlibrary.org/search.json?q=Kafka&publisher=Yap%C4%B1+Kredi",
        max_pages=1,
    )
    assert len(books) == 1
    assert books[0].title == "Dönüşüm"
    assert books[0].author == "Franz Kafka"
    assert books[0].isbn == "9789750806000"
    assert books[0].cover_url.endswith("/12345-M.jpg")
