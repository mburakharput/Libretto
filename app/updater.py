"""Series update orchestrator: scrapes sources, diffs against DB, syncs Excel, and notifies."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Callable

from app import db
from app.excel_sync import append_books_to_excel
from app.scrapers import get_scraper
from app.scrapers.base import ScrapedBook


def send_windows_notification(title: str, msg: str) -> None:
    """Show a Windows 10/11 toast notification if winotify is available."""
    try:
        from winotify import Notification
        toast = Notification(app_id="Libretto", title=title, msg=msg, duration="long")
        toast.show()
    except Exception:
        pass


def check_series(
    series_id: int,
    sync_excel: bool = True,
    max_pages: int = 25,
) -> dict[str, Any]:
    """Check a single series for newly published books."""
    series = db.get_series(series_id)
    if not series:
        return {"ok": False, "error": "Dizi bulunamadı"}
    if not series.get("source_url"):
        return {"ok": False, "error": "Bu dizi için kaynak URL tanımlı değil"}

    now_iso = datetime.now().isoformat(timespec="seconds")
    scraper = get_scraper(series.get("adapter", ""), series["source_url"])

    try:
        remote_books: list[ScrapedBook] = scraper.fetch_series(series["source_url"], max_pages=max_pages)
    except Exception as e:
        err = str(e)
        db.update_series_meta(series_id, {"last_checked_at": now_iso, "last_error": err})
        db.add_update_log(series_id, series["name"], 0, 0, status="error", message=err)
        return {"ok": False, "series_id": series_id, "series_name": series["name"], "error": err}

    existing_books = db.list_books(series_id=series_id)
    existing_by_key = {(b["normalized_title"], b.get("edition") or "paperback"): b for b in existing_books}
    edition_filter = (series.get("edition_filter") or "paperback").lower()

    # Track per-edition max order_no so each cover type has its own clean numbering
    max_order_by_ed: dict[str, int] = {}
    for b in existing_books:
        ed = b.get("edition") or "paperback"
        max_order_by_ed[ed] = max(max_order_by_ed.get(ed, 0), b["order_no"] or 0)

    newly_added: list[dict[str, Any]] = []
    excel_candidates: list[dict[str, Any]] = []
    enriched_existing = 0

    for rb in remote_books:
        norm = rb.normalized_title
        if not norm:
            continue
        ed = rb.edition or "paperback"
        key = (norm, ed)
        if key in existing_by_key:
            # Backfill missing cover_url / source_url / description on existing books
            ex = existing_by_key[key]
            patch: dict[str, Any] = {}
            if rb.cover_url and not ex.get("cover_url"):
                patch["cover_url"] = rb.cover_url
            if rb.source_url and not ex.get("source_url"):
                patch["source_url"] = rb.source_url
            if rb.description and not ex.get("description"):
                patch["description"] = rb.description
            if rb.author and not ex.get("author"):
                patch["author"] = rb.author
            if patch:
                db.update_book(ex["id"], patch)
                enriched_existing += 1
            continue

        # New book edition found! Always save real cover edition to DB
        next_order = max_order_by_ed.get(ed, 0) + 1
        max_order_by_ed[ed] = next_order
        matches_filter = (edition_filter == "all") or (ed == edition_filter)

        book_id = db.add_book(
            series_id=series_id,
            title=rb.title,
            normalized_title=norm,
            author=rb.author,
            order_no=next_order,
            publisher=rb.publisher or series.get("publisher", ""),
            description=rb.description,
            cover_url=rb.cover_url,
            source_url=rb.source_url,
            edition=ed,
            is_new=matches_filter,
        )
        book_dict = {
            "id": book_id,
            "order_no": next_order,
            "title": rb.title,
            "author": rb.author,
            "cover_url": rb.cover_url,
            "source_url": rb.source_url,
            "edition": ed,
        }
        newly_added.append(book_dict)
        if matches_filter:
            excel_candidates.append(book_dict)
        existing_by_key[key] = book_dict

    excel_result = {"written": 0, "backup": None}
    excel_error = ""
    if sync_excel and excel_candidates and series.get("excel_path"):
        try:
            excel_result = append_books_to_excel(
                series["excel_path"],
                series.get("sheet_name") or series["name"],
                excel_candidates,
            )
            for b in excel_candidates:
                if b.get("excel_row"):
                    db.update_book(b["id"], {"excel_row": b["excel_row"]})
        except PermissionError:
            excel_error = "Excel dosyası şu an açık olduğu için yazılamadı (dosyayı kapatıp tekrar deneyin)."
        except Exception as e:
            excel_error = f"Excel yazma hatası: {e}"

    msg = f"{len(newly_added)} yeni kitap bulundu (toplam {len(remote_books)} kitap tarandı)."
    if excel_error:
        msg += f" Uyarı: {excel_error}"

    db.update_series_meta(series_id, {"last_checked_at": now_iso, "last_error": excel_error})
    db.add_update_log(
        series_id,
        series["name"],
        len(newly_added),
        len(remote_books),
        status="warning" if excel_error else "ok",
        message=msg,
    )

    return {
        "ok": True,
        "series_id": series_id,
        "series_name": series["name"],
        "total_remote": len(remote_books),
        "new_count": len(newly_added),
        "new_books": newly_added,
        "enriched_existing": enriched_existing,
        "excel": excel_result,
        "excel_error": excel_error,
    }


def check_all_active_series(
    sync_excel: bool = True,
    notify: bool = False,
    progress_cb: Callable[[int, int, str], None] | None = None,
) -> dict[str, Any]:
    """Check all series that have auto_update=1 and a source_url."""
    all_series = [s for s in db.list_series_with_stats() if s["auto_update"] and s.get("source_url")]
    results = []
    total_new = 0
    total = len(all_series)

    for idx, s in enumerate(all_series, start=1):
        if progress_cb:
            progress_cb(idx, total, s["name"])
        res = check_series(s["id"], sync_excel=sync_excel)
        results.append(res)
        total_new += res.get("new_count", 0)

    if notify and total_new > 0:
        lines = [f"• {r['series_name']}: +{r['new_count']}" for r in results if r.get("new_count", 0) > 0]
        send_windows_notification(
            f"Libretto: {total_new} Yeni Kitap Çıktı!",
            "\n".join(lines[:4]),
        )

    return {
        "checked": total,
        "total_new": total_new,
        "results": results,
    }
