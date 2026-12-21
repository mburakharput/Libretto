"""Excel importer (all workbooks in Kitap folder) and style-preserving updater with backups."""
from __future__ import annotations

from copy import copy
from datetime import datetime
from pathlib import Path
import shutil
from typing import Any

import openpyxl

from app.config import BACKUPS_DIR, DEFAULT_EXCEL_DIR, DEFAULT_SERIES_CONFIG
from app import db
from app.scrapers.base import clean_text, detect_edition, normalize_title


SKIP_SHEETS = {"özet", "açıklama", "kaynaklar", "notlar"}


def _safe_str(val: Any) -> str:
    if val is None:
        return ""
    return clean_text(str(val))


def _to_int(val: Any) -> int | None:
    if val is None:
        return None
    try:
        return int(float(str(val).strip()))
    except Exception:
        return None


def _detect_header_columns(row_vals: list[str]) -> dict[str, int] | None:
    """Detect if row 1 is a header row and map logical fields to 0-based column indices."""
    lowered = [v.lower() for v in row_vals]
    col_map: dict[str, int] = {}
    for idx, text in enumerate(lowered):
        if not text:
            continue
        if text in ("no", "#", "sıra", "sıra no"):
            col_map.setdefault("order_no", idx)
        elif "tüm türkçe eserler" in text:
            col_map["all_works"] = idx
        elif "en önemli" in text or "başlangıç kitabı" in text:
            col_map["key_works"] = idx
            col_map.setdefault("title", idx)
        elif any(k in text for k in ("türkçe adı", "türkçe eser", "kitap", "eser")):
            if "eser sayısı" in text:
                continue
            if "türkçe" in text or text == "kitap":
                col_map["title"] = idx
            else:
                col_map.setdefault("title", idx)
        elif any(k in text for k in ("yazar", "şair")):
            if "sırası" not in text:
                col_map.setdefault("author", idx)
        elif any(k in text for k in ("ülke", "bölge", "gelenek")):
            col_map.setdefault("country", idx)
        elif "dil" in text:
            col_map.setdefault("language", idx)
        elif "yaşam" in text:
            col_map.setdefault("lifespan", idx)
        elif "akım" in text or "katman" in text:
            col_map.setdefault("movement", idx)
        elif any(k in text for k in ("yayınevi", "baskı")):
            if "durum" not in text and "öneri" not in text:
                col_map.setdefault("publisher", idx)
        elif "çevir" in text:
            col_map.setdefault("translator", idx)
        elif "yayın" in text and "yıl" in text or text == "ilk yayın":
            col_map.setdefault("pub_year", idx)
        elif "okuma durumu" in text:
            col_map.setdefault("read_status", idx)
        elif "not" in text:
            col_map.setdefault("notes", idx)
        elif "url" in text:
            col_map.setdefault("source_url", idx)

    if "title" in col_map or ("author" in col_map and len(col_map) >= 2):
        return col_map
    return None


def _is_author_centric_sheet(sheet_name: str, header_map: dict[str, int] | None) -> bool:
    if not header_map or "author" not in header_map:
        return False
    sn = sheet_name.lower()
    if "yazar" in sn or "şair" in sn:
        return True
    if "all_works" in header_map or "key_works" in header_map:
        return True
    return False


def _split_multi_titles(raw: str) -> list[str]:
    """Split bullet/semicolon separated book titles from an author-list cell."""
    if not raw:
        return []
    parts = [clean_text(p) for p in raw.replace("•", "|").replace(";", "|").split("|")]
    return [p for p in parts if p and len(p) >= 2]


def import_excel_file(xlsx_path: Path) -> dict[str, int]:
    """Import all sheets of an Excel workbook into SQLite (idempotent, skips duplicates)."""
    stats = {"sheets": 0, "books_added": 0, "books_skipped": 0}
    if not xlsx_path.exists():
        return stats

    wb = openpyxl.load_workbook(xlsx_path, data_only=True)
    is_main_series_file = xlsx_path.name.lower() == "kitap dizileri.xlsx"

    for sheet_name in wb.sheetnames:
        if sheet_name.strip().lower() in SKIP_SHEETS:
            continue
        ws = wb[sheet_name]
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            continue

        # Check if first row is a header (before upserting series so we know if it's an author_list!)
        first_row_str = [_safe_str(c) for c in rows[0]]
        header_map = _detect_header_columns(first_row_str)
        is_author_list = _is_author_centric_sheet(sheet_name, header_map)

        # Determine series metadata
        cfg = DEFAULT_SERIES_CONFIG.get(sheet_name)
        if cfg:
            series_name = sheet_name
            publisher = cfg["publisher"]
            adapter = cfg["adapter"]
            source_url = cfg["source_url"]
            auto_update = bool(cfg["auto_update"])
            is_static = False
        else:
            series_name = sheet_name if is_main_series_file else f"{xlsx_path.stem} — {sheet_name}"
            if len(wb.sheetnames) == 1 or sheet_name.lower() in ("100 kitap", "time 100", "100 yazar"):
                series_name = xlsx_path.stem.replace("_", " ")
            publisher = ""
            adapter = "author_list" if is_author_list else "manual"
            source_url = ""
            auto_update = False
            is_static = True

        series_id = db.upsert_series(
            name=series_name,
            publisher=publisher,
            adapter=adapter,
            source_url=source_url,
            excel_path=str(xlsx_path),
            sheet_name=sheet_name,
            auto_update=auto_update,
            is_static=is_static,
        )
        if is_author_list:
            db.update_series_meta(series_id, {"adapter": "author_list"})
        stats["sheets"] += 1

        # Existing normalized titles in this series to avoid duplicates
        existing_books = db.list_books(series_id=series_id)
        existing_norms = {(b["normalized_title"], normalize_title(b.get("author", ""))) for b in existing_books}

        start_idx = 1 if header_map else 0

        if is_author_list and header_map:
            import json as _json
            for r_idx in range(start_idx, len(rows)):
                vals = [_safe_str(c) for c in rows[r_idx]]
                if not any(vals):
                    continue
                author = vals[header_map["author"]] if header_map["author"] < len(vals) else ""
                if not author:
                    continue
                author_no = _to_int(vals[header_map["order_no"]]) if ("order_no" in header_map and header_map["order_no"] < len(vals)) else r_idx
                country = vals[header_map["country"]] if ("country" in header_map and header_map["country"] < len(vals)) else ""
                language = vals[header_map["language"]] if ("language" in header_map and header_map["language"] < len(vals)) else ""
                lifespan = vals[header_map["lifespan"]] if ("lifespan" in header_map and header_map["lifespan"] < len(vals)) else ""
                movement = vals[header_map["movement"]] if ("movement" in header_map and header_map["movement"] < len(vals)) else ""
                row_pub = vals[header_map["publisher"]] if ("publisher" in header_map and header_map["publisher"] < len(vals)) else ""

                key_works_raw = vals[header_map["key_works"]] if ("key_works" in header_map and header_map["key_works"] < len(vals)) else ""
                all_works_raw = vals[header_map["all_works"]] if ("all_works" in header_map and header_map["all_works"] < len(vals)) else ""
                key_titles = _split_multi_titles(key_works_raw)
                key_norms = {normalize_title(t) for t in key_titles}
                all_titles = _split_multi_titles(all_works_raw)

                # Combine key_titles + all_titles preserving order and deduplicating
                combined: list[str] = []
                seen_local: set[str] = set()
                for t in (key_titles + all_titles):
                    nt = normalize_title(t)
                    if nt and nt not in seen_local:
                        seen_local.add(nt)
                        combined.append(t)
                if not combined:
                    continue

                author_meta = {
                    "author_no": author_no,
                    "country": country,
                    "language": language,
                    "lifespan": lifespan,
                    "movement": movement,
                }
                for t in combined:
                    nt = normalize_title(t)
                    pair = (nt, normalize_title(author))
                    if pair in existing_norms:
                        stats["books_skipped"] += 1
                        continue
                    existing_norms.add(pair)
                    meta = {**author_meta, "is_key_work": nt in key_norms}
                    db.add_book(
                        series_id=series_id,
                        title=t,
                        normalized_title=nt,
                        author=author,
                        order_no=author_no,
                        publisher=row_pub,
                        extra_info=_json.dumps({"author_meta": meta}, ensure_ascii=False),
                        excel_row=r_idx + 1,
                        is_new=False,
                    )
                    stats["books_added"] += 1
            continue

        # Standard book-per-row import
        existing_title_norms = {b["normalized_title"] for b in existing_books}

        for r_idx in range(start_idx, len(rows)):
            row = rows[r_idx]
            vals = [_safe_str(c) for c in row]
            if not any(vals):
                continue

            order_no: int | None = None
            title = ""
            author = ""
            row_pub = publisher
            translator = ""
            pub_year = ""
            notes = ""
            row_url = ""
            read_status = "unread"

            if header_map:
                if "order_no" in header_map and header_map["order_no"] < len(vals):
                    order_no = _to_int(vals[header_map["order_no"]])
                if "title" in header_map and header_map["title"] < len(vals):
                    title = vals[header_map["title"]]
                if "author" in header_map and header_map["author"] < len(vals):
                    author = vals[header_map["author"]]
                if "publisher" in header_map and header_map["publisher"] < len(vals):
                    row_pub = vals[header_map["publisher"]] or publisher
                if "translator" in header_map and header_map["translator"] < len(vals):
                    t_val = vals[header_map["translator"]]
                    if t_val.lower() != "kontrol edilecek":
                        translator = t_val
                if "pub_year" in header_map and header_map["pub_year"] < len(vals):
                    pub_year = vals[header_map["pub_year"]]
                if "notes" in header_map and header_map["notes"] < len(vals):
                    notes = vals[header_map["notes"]]
                if "source_url" in header_map and header_map["source_url"] < len(vals):
                    u = vals[header_map["source_url"]]
                    if u.startswith("http"):
                        row_url = u
                if "read_status" in header_map and header_map["read_status"] < len(vals):
                    rs = vals[header_map["read_status"]].lower()
                    if "okundu" in rs:
                        read_status = "read"
                    elif "okunuyor" in rs:
                        read_status = "reading"
                if not title and author:
                    title = author
                    author = ""
            else:
                # Headerless format (Kitap Dizileri.xlsx)
                # Either (A: No, B: Title, C: Author) or (A: Title, B: Author, C: Publisher)
                maybe_no = _to_int(vals[0]) if len(vals) > 0 else None
                if maybe_no is not None and len(vals) >= 2:
                    order_no = maybe_no
                    title = vals[1]
                    author = vals[2] if len(vals) >= 3 else ""
                else:
                    order_no = r_idx + 1
                    title = vals[0] if len(vals) >= 1 else ""
                    author = vals[1] if len(vals) >= 2 else ""
                    row_pub = (vals[2] if len(vals) >= 3 else "") or publisher

            if not title or title.lower() in ("kitap", "eser", "başlık"):
                continue

            norm = normalize_title(title)
            if not norm or norm in existing_title_norms:
                stats["books_skipped"] += 1
                continue

            existing_title_norms.add(norm)
            db.add_book(
                series_id=series_id,
                title=title,
                normalized_title=norm,
                author=author,
                order_no=order_no,
                publisher=row_pub,
                translator=translator,
                pub_year=pub_year,
                notes=notes,
                source_url=row_url,
                edition=detect_edition(title, row_url),
                excel_row=r_idx + 1,
                is_new=False,
                read_status=read_status,
            )
            stats["books_added"] += 1

    wb.close()
    return stats


def import_all_excel_files(excel_dir: Path | None = None) -> dict[str, Any]:
    """Import every .xlsx file in the configured folder (Kitap Dizileri.xlsx first)."""
    folder = excel_dir or Path(db.get_setting("excel_dir", str(DEFAULT_EXCEL_DIR)))
    summary = {"folder": str(folder), "files": 0, "sheets": 0, "books_added": 0, "books_skipped": 0, "errors": []}
    if not folder.exists():
        summary["errors"].append(f"Klasör bulunamadı: {folder}")
        return summary

    files = sorted(
        [p for p in folder.glob("*.xlsx") if not p.name.startswith("~$")],
        key=lambda p: (0 if p.name.lower() == "kitap dizileri.xlsx" else 1, p.name.lower()),
    )
    for f in files:
        try:
            st = import_excel_file(f)
            summary["files"] += 1
            summary["sheets"] += st["sheets"]
            summary["books_added"] += st["books_added"]
            summary["books_skipped"] += st["books_skipped"]
        except Exception as e:
            summary["errors"].append(f"{f.name}: {e}")
    return summary


def backup_excel_file(excel_path: Path) -> Path | None:
    """Create a timestamped backup copy of an Excel file before modifying it."""
    if not excel_path.exists():
        return None
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = BACKUPS_DIR / f"{excel_path.stem}_{ts}{excel_path.suffix}"
    shutil.copy2(excel_path, dest)
    return dest


def _copy_row_style(ws, src_row: int, dst_row: int, max_col: int = 3) -> None:
    """Copy font/alignment/border/number_format (without copying highlight fills) from src_row to dst_row."""
    for col in range(1, max_col + 1):
        src = ws.cell(row=src_row, column=col)
        dst = ws.cell(row=dst_row, column=col)
        if src.has_style:
            dst.font = copy(src.font)
            dst.border = copy(src.border)
            dst.alignment = copy(src.alignment)
            dst.number_format = src.number_format


def append_books_to_excel(
    excel_path_str: str,
    sheet_name: str,
    new_books: list[dict[str, Any]],
) -> dict[str, Any]:
    """Safely append new books to an Excel sheet (creating sheet/file if needed) with backup."""
    if not excel_path_str or not new_books:
        return {"written": 0, "backup": None}

    excel_path = Path(excel_path_str)
    backup_path = backup_excel_file(excel_path) if excel_path.exists() else None

    if excel_path.exists():
        wb = openpyxl.load_workbook(excel_path)
    else:
        excel_path.parent.mkdir(parents=True, exist_ok=True)
        wb = openpyxl.Workbook()
        # Remove default empty sheet if we're creating a named sheet
        if sheet_name and wb.sheetnames == ["Sheet"]:
            wb.active.title = sheet_name

    if sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
    else:
        ws = wb.create_sheet(title=sheet_name or "Yeni Dizi")

    # Find last non-empty row and max order_no
    last_row = 0
    max_order = 0
    for r in range(1, ws.max_row + 1):
        v1 = ws.cell(row=r, column=1).value
        v2 = ws.cell(row=r, column=2).value
        if v1 is not None or v2 is not None:
            last_row = r
            n = _to_int(v1)
            if n is not None and n > max_order:
                max_order = n

    written = 0
    for book in new_books:
        next_row = last_row + 1
        order_no = book.get("order_no") or (max_order + 1)
        max_order = max(max_order, order_no)

        ws.cell(row=next_row, column=1, value=order_no)
        ws.cell(row=next_row, column=2, value=book["title"])
        ws.cell(row=next_row, column=3, value=book.get("author", ""))

        if last_row >= 1:
            _copy_row_style(ws, last_row, next_row, max_col=3)

        # Store excel_row back on the book dict so caller can persist it
        book["excel_row"] = next_row
        book["order_no"] = order_no
        last_row = next_row
        written += 1

    wb.save(excel_path)
    wb.close()
    return {"written": written, "backup": str(backup_path) if backup_path else None}


def sync_statuses_to_excel(series_id: int) -> dict[str, Any]:
    """Write owned/read statuses & notes from SQLite back to the linked Excel sheet (with backup)."""
    from openpyxl.styles import PatternFill

    series = db.get_series(series_id)
    if not series or not series.get("excel_path"):
        return {"ok": False, "error": "Bu diziye bağlı bir Excel dosyası yok."}

    excel_path = Path(series["excel_path"])
    if not excel_path.exists():
        return {"ok": False, "error": f"Excel dosyası bulunamadı: {excel_path}"}

    backup_path = backup_excel_file(excel_path)
    wb = openpyxl.load_workbook(excel_path)
    sheet_name = series.get("sheet_name") or series["name"]
    if sheet_name not in wb.sheetnames:
        wb.close()
        return {"ok": False, "error": f"Sekme bulunamadı: {sheet_name}"}

    ws = wb[sheet_name]
    books = db.list_books(series_id=series_id)
    # Index books by excel_row and by normalized_title
    by_row = {b["excel_row"]: b for b in books if b.get("excel_row")}
    by_norm = {b["normalized_title"]: b for b in books}

    # Check if sheet has header columns for Okuma Durumu / Notlar
    first_row = [_safe_str(ws.cell(row=1, column=c).value) for c in range(1, ws.max_column + 1)]
    header_map = _detect_header_columns(first_row)
    start_row = 2 if header_map else 1
    title_col = (header_map["title"] + 1) if (header_map and "title" in header_map) else 2
    status_col = (header_map["read_status"] + 1) if (header_map and "read_status" in header_map) else None
    notes_col = (header_map["notes"] + 1) if (header_map and "notes" in header_map) else None

    fill_read = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")      # Soft green
    fill_reading = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")   # Soft amber
    fill_owned = PatternFill(start_color="E0E7FF", end_color="E0E7FF", fill_type="solid")     # Soft indigo
    status_tr = {"read": "Okundu", "reading": "Okunuyor", "unread": "Okunmadı", "wishlist": "İstek Listesi"}

    updated_rows = 0
    for r in range(start_row, ws.max_row + 1):
        b = by_row.get(r)
        if not b:
            t_val = _safe_str(ws.cell(row=r, column=title_col).value)
            if t_val:
                b = by_norm.get(normalize_title(t_val))
        if not b:
            continue

        rs = b.get("read_status") or "unread"
        owned = bool(b.get("owned"))
        notes = b.get("notes") or ""

        fill = None
        if rs == "read":
            fill = fill_read
        elif rs == "reading":
            fill = fill_reading
        elif owned:
            fill = fill_owned

        row_changed = False
        if fill is not None:
            for col in range(1, min(ws.max_column, 3) + 1):
                ws.cell(row=r, column=col).fill = fill
            row_changed = True
        if status_col and rs in status_tr:
            ws.cell(row=r, column=status_col, value=status_tr[rs])
            row_changed = True
        if notes_col and notes:
            ws.cell(row=r, column=notes_col, value=notes)
            row_changed = True
        if row_changed:
            updated_rows += 1

    wb.save(excel_path)
    wb.close()
    return {
        "ok": True,
        "updated_rows": updated_rows,
        "backup": str(backup_path) if backup_path else None,
        "excel_path": str(excel_path),
    }
