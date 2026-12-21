"""Standalone CLI / Scheduled Task runner for Kitap Takip."""
from __future__ import annotations

import argparse
import sys

from app import db
from app.config import DEFAULT_EXCEL_DIR
from app.excel_sync import import_all_excel_files
from app.updater import check_all_active_series


def main() -> int:
    parser = argparse.ArgumentParser(description="Kitap Takip otomatik dizi güncelleyici")
    parser.add_argument("--no-excel", action="store_true", help="Excel dosyasına yazma (sadece veritabanını güncelle)")
    parser.add_argument("--no-notify", action="store_true", help="Windows bildirimi gönderme")
    args = parser.parse_args()

    db.init_db()
    if DEFAULT_EXCEL_DIR.exists():
        import_all_excel_files(DEFAULT_EXCEL_DIR)

    print("Aktif kitap dizileri kontrol ediliyor...")

    def on_progress(cur: int, tot: int, name: str):
        print(f"  [{cur}/{tot}] {name} taranıyor...")

    res = check_all_active_series(
        sync_excel=not args.no_excel,
        notify=not args.no_notify,
        progress_cb=on_progress,
    )

    print(f"\nTamamlandı: {res['checked']} dizi kontrol edildi, toplam {res['total_new']} yeni kitap bulundu.")
    for r in res["results"]:
        if not r.get("ok"):
            print(f"  [HATA] {r.get('series_name')}: {r.get('error')}")
        elif r.get("new_count", 0) > 0:
            print(f"  [YENİ] {r['series_name']}: +{r['new_count']} kitap")
            for b in r.get("new_books", []):
                print(f"     - #{b['order_no']} {b['title']} ({b['author']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
