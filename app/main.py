"""FastAPI backend for Kitap Takip."""
from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
import ctypes
import re
import sys
import threading
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.config import (
    APP_VERSION,
    BACKUPS_DIR,
    BUNDLE_DIR,
    COVERS_DIR,
    DATA_DIR,
    DEFAULT_EXCEL_DIR,
    DEFAULT_SERIES_CONFIG,
    HTTP_HEADERS,
    PROJECT_DIR,
)
from app import db
from app.excel_sync import import_all_excel_files, sync_statuses_to_excel
from app.scrapers import detect_adapter, get_scraper
from app.scrapers.base import detect_edition, normalize_title
from app.scrapers.details import fetch_book_details
from app.updater import check_all_active_series, check_series

STATIC_DIR = BUNDLE_DIR / "static"
LOGOS_DIR = DATA_DIR / "logos"
LOGOS_DIR.mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()
    stats = db.get_dashboard_stats()
    if stats["total_series"] == 0 and DEFAULT_EXCEL_DIR.exists():
        import_all_excel_files(DEFAULT_EXCEL_DIR)
    yield


app = FastAPI(title="Libretto", version=APP_VERSION, lifespan=lifespan)

# Global background update state for live progress polling
_check_lock = threading.Lock()
_check_state: dict[str, Any] = {
    "running": False,
    "current": 0,
    "total": 0,
    "current_series": "",
    "last_result": None,
}

_enrich_lock = threading.Lock()
_enrich_state: dict[str, Any] = {
    "running": False,
    "current": 0,
    "total": 0,
    "enriched": 0,
    "current_book": "",
}


# --- Pydantic models ---

class SeriesCreate(BaseModel):
    name: str
    publisher: str = ""
    source_url: str = ""
    adapter: str = ""
    excel_path: str = ""
    sheet_name: str = ""
    edition_filter: str = "paperback"  # paperback | hardcover | all
    auto_update: bool = True
    fetch_now: bool = True


class SeriesPatch(BaseModel):
    name: str | None = None
    publisher: str | None = None
    source_url: str | None = None
    adapter: str | None = None
    excel_path: str | None = None
    sheet_name: str | None = None
    edition_filter: str | None = None
    auto_update: bool | None = None


class BookCreate(BaseModel):
    series_id: int
    title: str
    author: str = ""
    publisher: str = ""
    translator: str = ""
    pages: str = ""
    pub_year: str = ""
    isbn: str = ""
    description: str = ""
    source_url: str = ""
    edition: str = ""
    owned: int = 0
    read_status: str = "unread"
    notes: str = ""
    tags: str = ""


class BookPatch(BaseModel):
    owned: int | None = None
    read_status: str | None = None
    rating: int | None = None
    notes: str | None = None
    tags: str | None = None
    is_new: int | None = None
    title: str | None = None
    author: str | None = None
    translator: str | None = None
    pages: str | None = None
    pub_year: str | None = None
    isbn: str | None = None
    description: str | None = None


# --- API endpoints ---

@app.get("/api/stats")
def api_stats():
    import json
    raw_health = db.get_setting("last_health_check", "")
    health_summary = None
    if raw_health:
        try:
            health_summary = json.loads(raw_health)
        except Exception:
            health_summary = None
    return {
        "stats": db.get_dashboard_stats(),
        "excel_dir": db.get_setting("excel_dir", str(DEFAULT_EXCEL_DIR)),
        "sync_backup_dir": db.get_setting("sync_backup_dir", ""),
        "check_state": _check_state,
        "enrich_state": _enrich_state,
        "last_health": health_summary,
    }


@app.get("/api/series")
def api_list_series():
    return db.list_series_with_stats()


@app.post("/api/series")
def api_create_series(body: SeriesCreate):
    name = body.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Dizi adı boş olamaz.")

    url = body.source_url.strip()
    adapter = body.adapter.strip() or ("multisource" if url else "manual")
    excel_path = body.excel_path.strip()
    if not excel_path:
        excel_path = str(Path(db.get_setting("excel_dir", str(DEFAULT_EXCEL_DIR))) / "Kitap Dizileri.xlsx")
    sheet_name = body.sheet_name.strip() or name[:31]  # Excel sheet name max 31 chars

    series_id = db.upsert_series(
        name=name,
        publisher=body.publisher.strip(),
        adapter=adapter,
        source_url=url,
        excel_path=excel_path,
        sheet_name=sheet_name,
        auto_update=body.auto_update and bool(url),
        is_static=not bool(url),
        edition_filter=body.edition_filter if body.edition_filter in ("paperback", "hardcover", "sert_kapak", "all") else "paperback",
    )

    check_res = None
    if body.fetch_now and url:
        check_res = check_series(series_id, sync_excel=True)

    return {"id": series_id, "series": db.get_series(series_id), "check": check_res}


@app.patch("/api/series/{series_id}")
def api_patch_series(series_id: int, body: SeriesPatch):
    if not db.get_series(series_id):
        raise HTTPException(status_code=404, detail="Dizi bulunamadı.")
    data = body.model_dump(exclude_none=True)
    if "source_url" in data and data["source_url"] and "adapter" not in data:
        data["adapter"] = detect_adapter(data["source_url"])
    if "auto_update" in data:
        data["auto_update"] = int(data["auto_update"])
    db.update_series_meta(series_id, data)
    return db.get_series(series_id)


@app.delete("/api/series/{series_id}")
def api_delete_series(series_id: int):
    db.delete_series(series_id)
    return {"ok": True}


@app.post("/api/series/{series_id}/check")
def api_check_single_series(series_id: int, sync_excel: bool = True):
    res = check_series(series_id, sync_excel=sync_excel)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Kontrol hatası"))
    return res


@app.post("/api/check-all")
def api_check_all(sync_excel: bool = True):
    if _check_state["running"]:
        return {"started": False, "message": "Kontrol zaten devam ediyor.", "state": _check_state}

    def _worker():
        with _check_lock:
            _check_state["running"] = True
            _check_state["current"] = 0
            _check_state["total"] = 0
            _check_state["current_series"] = "Başlatılıyor..."
            _check_state["last_result"] = None
            try:
                def on_progress(cur: int, tot: int, name: str):
                    _check_state["current"] = cur
                    _check_state["total"] = tot
                    _check_state["current_series"] = name

                res = check_all_active_series(sync_excel=sync_excel, notify=True, progress_cb=on_progress)
                _check_state["last_result"] = res
            finally:
                _check_state["running"] = False

    threading.Thread(target=_worker, daemon=True).start()
    return {"started": True}


@app.get("/api/check-status")
def api_check_status():
    return _check_state


@app.post("/api/import-excel")
def api_import_excel(folder: str = ""):
    target = Path(folder) if folder.strip() else None
    if target:
        db.set_setting("excel_dir", str(target))
    return import_all_excel_files(target)


@app.post("/api/series/sync-defaults")
def api_sync_default_series():
    """Add any missing publisher series defined in DEFAULT_SERIES_CONFIG into the database."""
    existing_names = {s["name"] for s in db.list_series_with_stats()}
    excel_path = str(Path(db.get_setting("excel_dir", str(DEFAULT_EXCEL_DIR))) / "Kitap Dizileri.xlsx")
    added: list[str] = []
    for name, cfg in DEFAULT_SERIES_CONFIG.items():
        if name in existing_names:
            continue
        db.upsert_series(
            name=name,
            publisher=cfg.get("publisher", ""),
            adapter=cfg.get("adapter", "generic"),
            source_url=cfg.get("source_url", ""),
            excel_path=excel_path,
            sheet_name=name[:31],
            auto_update=bool(cfg.get("auto_update", True)),
            is_static=False,
        )
        added.append(name)
    return {"added_count": len(added), "added": added, "total_defaults": len(DEFAULT_SERIES_CONFIG)}


@app.post("/api/books")
def api_create_book(body: BookCreate):
    series = db.get_series(body.series_id)
    if not series:
        raise HTTPException(status_code=404, detail="Dizi bulunamadı.")
    title = body.title.strip()
    if not title:
        raise HTTPException(status_code=400, detail="Kitap adı boş olamaz.")
    edition = body.edition.strip() or detect_edition(title, body.source_url)
    book_id = db.add_book(
        series_id=body.series_id,
        title=title,
        normalized_title=normalize_title(title),
        author=body.author.strip(),
        publisher=body.publisher.strip() or series.get("publisher", ""),
        translator=body.translator.strip(),
        pages=body.pages.strip(),
        pub_year=body.pub_year.strip(),
        isbn=body.isbn.strip(),
        description=body.description.strip(),
        source_url=body.source_url.strip(),
        edition=edition,
        owned=int(bool(body.owned)),
        read_status=body.read_status if body.read_status in ("unread", "reading", "read", "wishlist") else "unread",
        notes=body.notes.strip(),
        tags=body.tags.strip(),
    )
    return db.get_book(book_id)


@app.get("/api/backup/export")
def api_export_backup():
    import shutil
    dest = db.backup_database(BACKUPS_DIR)
    synced_to = ""
    sync_dir_raw = db.get_setting("sync_backup_dir", "").strip()
    if sync_dir_raw:
        sync_dir = Path(sync_dir_raw)
        if sync_dir.exists() and sync_dir.is_dir():
            target = sync_dir / dest.name
            shutil.copy2(dest, target)
            synced_to = str(target)
    return {
        "ok": True,
        "path": str(dest),
        "filename": dest.name,
        "size_bytes": dest.stat().st_size,
        "synced_to": synced_to,
        "created_at": datetime.now().isoformat(timespec="seconds"),
    }


@app.post("/api/enrich-missing")
def api_enrich_missing(limit: int = 25):
    if _enrich_state["running"]:
        return {"started": False, "message": "Toplu tamamlama zaten çalışıyor.", "state": _enrich_state}
    safe_limit = max(1, min(int(limit), 200))

    with db.get_conn() as conn:
        rows = conn.execute(
            """
            SELECT b.*, s.name AS series_name, s.publisher AS series_publisher, s.adapter AS series_adapter, s.is_static AS series_is_static
            FROM books b
            JOIN series s ON s.id = b.series_id
            WHERE (b.author IS NULL OR TRIM(b.author) = '')
               OR ((b.cover_url IS NULL OR TRIM(b.cover_url) = '') AND (b.cover_local IS NULL OR TRIM(b.cover_local) = ''))
            ORDER BY b.id ASC
            LIMIT ?
            """,
            (safe_limit,),
        ).fetchall()
    targets = [dict(r) for r in rows]
    if not targets:
        return {"started": False, "message": "Eksik kapak veya yazarı olan kitap bulunamadı.", "total": 0}

    def _worker():
        with _enrich_lock:
            _enrich_state["running"] = True
            _enrich_state["current"] = 0
            _enrich_state["total"] = len(targets)
            _enrich_state["enriched"] = 0
            _enrich_state["current_book"] = ""
            try:
                for idx, book in enumerate(targets, start=1):
                    _enrich_state["current"] = idx
                    _enrich_state["current_book"] = book.get("title", "")
                    try:
                        info = fetch_book_details(book)
                        patch: dict[str, Any] = {"details_fetched_at": datetime.now().isoformat(timespec="seconds")}
                        for k in ("author", "cover_url", "cover_local", "description", "translator", "pages", "pub_year", "isbn", "source_url"):
                            if info.get(k) and not book.get(k):
                                patch[k] = info[k]
                        if len(patch) > 1:
                            db.update_book(book["id"], patch)
                            _enrich_state["enriched"] += 1
                    except Exception:
                        continue
            finally:
                _enrich_state["running"] = False

    threading.Thread(target=_worker, daemon=True).start()
    return {"started": True, "total": len(targets)}


@app.get("/api/enrich-status")
def api_enrich_status():
    return _enrich_state


@app.get("/api/publisher-logo")
def api_publisher_logo(domain: str = ""):
    clean_domain = re.sub(r"[^a-zA-Z0-9.-]", "", domain.strip().lower()).lstrip(".")
    if not clean_domain or "." not in clean_domain:
        return Response(status_code=204)
    cache_file = LOGOS_DIR / f"{clean_domain}.png"
    if cache_file.exists() and cache_file.stat().st_size > 100:
        return FileResponse(str(cache_file), media_type="image/png", headers={"Cache-Control": "public, max-age=604800"})
    try:
        url = f"https://www.google.com/s2/favicons?domain={clean_domain}&sz=64"
        with httpx.Client(headers=HTTP_HEADERS, follow_redirects=True, timeout=6.0) as client:
            resp = client.get(url)
            if resp.status_code == 200 and len(resp.content) > 100:
                cache_file.write_bytes(resp.content)
                return Response(content=resp.content, media_type="image/png", headers={"Cache-Control": "public, max-age=604800"})
    except Exception:
        pass
    return Response(status_code=204)


@app.get("/api/books")
def api_list_books(
    series_id: int | None = None,
    q: str = "",
    status: str = "",
    owned: str = "",
    edition: str = "",
    tag: str = "",
    only_new: bool = False,
):
    return db.list_books(series_id=series_id, q=q, status=status, owned=owned, edition=edition, tag=tag, only_new=only_new)


@app.get("/api/books/{book_id}")
def api_get_book(book_id: int):
    b = db.get_book(book_id)
    if not b:
        raise HTTPException(status_code=404, detail="Kitap bulunamadı.")
    return b


@app.post("/api/books/{book_id}/fetch-details")
def api_fetch_book_details(book_id: int, force: bool = False):
    b = db.get_book(book_id)
    if not b:
        raise HTTPException(status_code=404, detail="Kitap bulunamadı.")
    if not force and b.get("details_fetched_at") and (b.get("cover_local") or b.get("description")):
        return b

    info = fetch_book_details(b)
    patch: dict[str, Any] = {"details_fetched_at": datetime.now().isoformat(timespec="seconds")}
    for k in ("cover_url", "cover_local", "description", "translator", "pages", "pub_year", "isbn", "source_url", "extra_info"):
        if info.get(k):
            patch[k] = info[k]
    return db.update_book(book_id, patch)


@app.patch("/api/books/{book_id}")
def api_patch_book(book_id: int, body: BookPatch):
    if not db.get_book(book_id):
        raise HTTPException(status_code=404, detail="Kitap bulunamadı.")
    return db.update_book(book_id, body.model_dump(exclude_none=True))


@app.post("/api/books/clear-new")
def api_clear_new(series_id: int | None = None):
    with db.get_conn() as conn:
        if series_id is not None:
            conn.execute("UPDATE books SET is_new = 0 WHERE series_id = ?", (series_id,))
        else:
            conn.execute("UPDATE books SET is_new = 0")
    return {"ok": True}


class WindowResizeReq(BaseModel):
    mode: str = "wide"  # narrow | compact | wide


def _find_libretto_hwnd():
    if sys.platform != "win32":
        return None
    user32 = ctypes.windll.user32
    found_hwnd = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def enum_cb(hwnd, _lparam):
        if user32.IsWindowVisible(hwnd):
            length = user32.GetWindowTextLengthW(hwnd)
            if length > 0:
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                if "Libretto" in buf.value or "SeriRaf" in buf.value:
                    found_hwnd.append(hwnd)
                    return False
        return True

    user32.EnumWindows(enum_cb, 0)
    return found_hwnd[0] if found_hwnd else None


def _get_windows_app_state() -> dict[str, Any] | None:
    """Read current OS window width, height, and maximized state (ignoring minimized windows)."""
    hwnd = _find_libretto_hwnd()
    if not hwnd:
        return None
    try:
        user32 = ctypes.windll.user32
        # Never save bounds of a minimized/iconic window (Win32 returns ~160x28!)
        if user32.IsIconic(hwnd):
            return None
        class RECT(ctypes.Structure):
            _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]
        rect = RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        w = int(rect.right - rect.left)
        h = int(rect.bottom - rect.top)
        if w < 600 or h < 450:
            return None
        return {
            "width": w,
            "height": h,
            "maximized": bool(user32.IsZoomed(hwnd)),
        }
    except Exception:
        return None


def _resize_windows_app_window(width: int, height: int, maximized: bool = False) -> bool:
    """Physically resize or maximize the Libretto browser/app window on Windows using Win32 API."""
    hwnd = _find_libretto_hwnd()
    if not hwnd:
        return False
    try:
        user32 = ctypes.windll.user32
        SWP_NOMOVE = 0x0002
        SWP_NOZORDER = 0x0004
        SW_MAXIMIZE = 3
        SW_RESTORE = 9

        if maximized:
            user32.ShowWindow(hwnd, SW_MAXIMIZE)
            return True
        if user32.IsZoomed(hwnd):
            user32.ShowWindow(hwnd, SW_RESTORE)
        user32.SetWindowPos(hwnd, 0, 0, 0, int(width), int(height), SWP_NOMOVE | SWP_NOZORDER)
        return True
    except Exception:
        return False


@app.post("/api/window/resize")
def api_window_resize(body: WindowResizeReq):
    presets = {
        "narrow": (840, 640),
        "compact": (1080, 740),
        "wide": (1380, 880),
    }
    w, h = presets.get(body.mode, (1380, 880))
    resized = _resize_windows_app_window(w, h, maximized=False)
    import json
    db.set_setting("window_state", json.dumps({"width": w, "height": h, "maximized": False, "mode": body.mode}))
    return {"ok": True, "mode": body.mode, "width": w, "height": h, "os_resized": resized}


@app.post("/api/window/save-state")
def api_window_save_state():
    import json
    st = _get_windows_app_state()
    if st:
        w = st["width"]
        mode = "wide" if (st["maximized"] or w >= 1220) else ("compact" if w >= 940 else "narrow")
        st["mode"] = mode
        db.set_setting("window_state", json.dumps(st))
    return {"ok": True, "state": st}


@app.post("/api/window/restore-state")
def api_window_restore_state():
    import json
    raw = db.get_setting("window_state", "")
    if not raw:
        return {"ok": True, "restored": False}
    try:
        st = json.loads(raw)
        w = max(840, int(st.get("width", 1380)))
        h = max(640, int(st.get("height", 880)))
        maximized = bool(st.get("maximized", False))
        mode = st.get("mode") or ("wide" if (maximized or w >= 1220) else ("compact" if w >= 940 else "narrow"))
        ok = _resize_windows_app_window(w, h, maximized=maximized)
        return {"ok": True, "restored": ok, "mode": mode, "maximized": maximized, "width": w, "height": h}
    except Exception:
        return {"ok": False, "restored": False}


class OpenFolderReq(BaseModel):
    target: str = "excel"  # excel | backups


class SettingsUpdateReq(BaseModel):
    excel_dir: str = ""
    sync_backup_dir: str | None = None


@app.post("/api/open-folder")
def api_open_folder(body: OpenFolderReq):
    import os
    folder = BACKUPS_DIR if body.target == "backups" else Path(db.get_setting("excel_dir", str(DEFAULT_EXCEL_DIR)))
    folder.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        os.startfile(str(folder))
    return {"ok": True, "path": str(folder)}


@app.post("/api/settings")
def api_update_settings(body: SettingsUpdateReq):
    if body.excel_dir.strip():
        p = Path(body.excel_dir.strip())
        if not p.exists():
            raise HTTPException(status_code=400, detail=f"Klasör bulunamadı: {p}")
        db.set_setting("excel_dir", str(p))
    if body.sync_backup_dir is not None:
        raw_sync = body.sync_backup_dir.strip()
        if raw_sync:
            sp = Path(raw_sync)
            if not sp.exists():
                raise HTTPException(status_code=400, detail=f"Bulut/yedek klasörü bulunamadı: {sp}")
            db.set_setting("sync_backup_dir", str(sp))
        else:
            db.set_setting("sync_backup_dir", "")
    return {
        "ok": True,
        "excel_dir": db.get_setting("excel_dir", str(DEFAULT_EXCEL_DIR)),
        "sync_backup_dir": db.get_setting("sync_backup_dir", ""),
    }


@app.post("/api/series/{series_id}/export-excel")
def api_export_series_to_excel(series_id: int):
    try:
        res = sync_statuses_to_excel(series_id)
    except PermissionError:
        raise HTTPException(status_code=400, detail="Excel dosyası şu an açık. Dosyayı kapatıp tekrar deneyin.")
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Excel aktarım hatası"))
    return res


@app.get("/api/health-scrapers")
def api_health_scrapers():
    """Run a fast 1-page health check across all active publisher sources in parallel."""
    from concurrent.futures import ThreadPoolExecutor
    import time

    active = [s for s in db.list_series_with_stats() if s["auto_update"] and s.get("source_url")]

    def _probe(s: dict) -> dict:
        t0 = time.time()
        try:
            sc = get_scraper(s.get("adapter", ""), s["source_url"])
            books = sc.fetch_series(s["source_url"], max_pages=1)
            return {
                "series_id": s["id"],
                "series_name": s["name"],
                "adapter": s["adapter"],
                "ok": len(books) > 0,
                "sample_count": len(books),
                "elapsed_ms": int((time.time() - t0) * 1000),
                "error": "" if books else "Sayfadan kitap çekilemedi (HTML değişmiş olabilir)",
            }
        except Exception as e:
            return {
                "series_id": s["id"],
                "series_name": s["name"],
                "adapter": s["adapter"],
                "ok": False,
                "sample_count": 0,
                "elapsed_ms": int((time.time() - t0) * 1000),
                "error": str(e),
            }

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(_probe, active))
    summary = {
        "checked": len(results),
        "healthy": sum(1 for r in results if r["ok"]),
        "failed": sum(1 for r in results if not r["ok"]),
        "checked_at": datetime.now().isoformat(timespec="seconds"),
    }
    import json
    db.set_setting("last_health_check", json.dumps(summary))
    return {**summary, "results": results}


@app.get("/api/logs")
def api_logs(limit: int = 30):
    return db.list_update_logs(limit=limit)


# --- Static files & SPA entry ---
COVERS_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/covers", StaticFiles(directory=str(COVERS_DIR)), name="covers")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/favicon.ico")
def favicon():
    return FileResponse(str(STATIC_DIR / "libretto.ico"), media_type="image/x-icon", headers={"Cache-Control": "no-cache"})


@app.get("/")
def index():
    return FileResponse(str(STATIC_DIR / "index.html"))
