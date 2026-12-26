"""Fast parallel multi-source book detail, cover & edition fetcher.

Sources queried in parallel:
- Direct publisher page (if book has a publisher source_url)
- Kitapyurdu (Turkish retail editions, stock/in-print status, translator, pages, ISBN, cover)
- Google Books API (open bibliographic metadata, publishers, descriptions, covers)
- Open Library API (open-source catalog, publishers, ISBNs, first publication year, covers)
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import re
from urllib.parse import urljoin
import httpx
from bs4 import BeautifulSoup

from app.config import COVERS_DIR, HTTP_HEADERS
from app.scrapers.base import TR_LOWER_MAP, clean_text, detect_edition, normalize_title, http_get_with_retry


# Normalized publisher aliases for accurate edition matching & deduplication
PUBLISHER_ALIASES: list[set[str]] = [
    {"turkiye is bankasi kultur yayinlari", "is bankasi kultur yayinlari", "is bankasi", "is bankasi kultur y", "iskultur"},
    {"yapi kredi yayinlari", "yky", "yky yayinlari", "yapi kredi"},
    {"iletisim yayinlari", "iletisim", "iletisim yayincilik"},
    {"ithaki yayinlari", "ithaki", "ithaki yayin grubu"},
    {"can yayinlari", "can sanat yayinlari", "can"},
    {"everest yayinlari", "everest"},
    {"metis yayinlari", "metis", "metis kitap"},
    {"sel yayincilik", "sel yayinlari", "sel"},
    {"dogan kitap", "dogan yayinlari"},
    {"alfa yayinlari", "alfa kitap", "alfa"},
    {"ayrinti yayinlari", "ayrinti"},
    {"pegasus yayinlari", "pegasus"},
    {"kronik kitap", "kronik"},
    {"jaguar kitap", "jaguar"},
]


def _publisher_tokens(pub: str) -> set[str]:
    norm = normalize_title(pub)
    if not norm:
        return set()
    for group in PUBLISHER_ALIASES:
        if norm in group or any(a in norm or norm in a for a in group if len(a) >= 4):
            return set(group)
    words = {w for w in norm.split() if len(w) >= 3 and w not in {"yayinlari", "yayincilik", "kitap", "yayin", "grubu"}}
    return words or {norm}


def _canonical_pub_key(pub: str) -> str:
    norm = normalize_title(pub)
    for idx, group in enumerate(PUBLISHER_ALIASES):
        if norm in group or any(a in norm or norm in a for a in group if len(a) >= 4):
            return f"alias_{idx}"
    return norm


def _publishers_match(expected_pub: str, candidate_pub: str) -> bool:
    if not expected_pub or not candidate_pub:
        return False
    exp_tokens = _publisher_tokens(expected_pub)
    cand_norm = normalize_title(candidate_pub)
    if not cand_norm:
        return False
    for tok in exp_tokens:
        if len(tok) >= 3 and tok in cand_norm:
            return True
    return bool(exp_tokens & _publisher_tokens(candidate_pub))


def _download_cover(cover_url: str, client: httpx.Client) -> str:
    """Download cover image to local cache and return relative filename."""
    if not cover_url or not cover_url.startswith("http"):
        return ""
    ext = ".jpg"
    lower = cover_url.lower().split("?")[0]
    for candidate in (".webp", ".png", ".jpeg", ".jpg"):
        if lower.endswith(candidate):
            ext = candidate
            break
    h = hashlib.sha1(cover_url.encode("utf-8")).hexdigest()[:16]
    fname = f"{h}{ext}"
    dest = COVERS_DIR / fname
    if dest.exists() and dest.stat().st_size > 500:
        return fname
    try:
        r = http_get_with_retry(client, cover_url, timeout=8.0)
        if r.status_code == 200 and len(r.content) > 500:
            dest.write_bytes(r.content)
            return fname
    except Exception:
        pass
    return ""


def _extract_from_iskultur(soup: BeautifulSoup, url: str) -> dict:
    info: dict[str, str] = {}
    img = soup.select_one(".productImage img, .kitap-kapak img, img[itemprop='image'], meta[property='og:image']")
    if img:
        c = img.get("content") if img.name == "meta" else (img.get("data-src") or img.get("src") or "")
        if c:
            info["cover_url"] = urljoin("https://www.iskultur.com.tr", c)
    desc = soup.select_one("#tab-1, .product-description, .kitap-aciklama, .aciklama, [itemprop='description']")
    if desc:
        info["description"] = clean_text(desc.get_text(" "))[:2000]
    text = soup.get_text("\n")
    for label, key in [
        (r"Çeviren\s*[:\n]\s*([^\n]{2,80})", "translator"),
        (r"Sayfa Sayısı\s*[:\n]\s*(\d+)", "pages"),
        (r"ISBN\s*[:\n]\s*([\d\-X]{10,17})", "isbn"),
        (r"İlk Basım Yılı\s*[:\n]\s*(\d{4})", "pub_year"),
    ]:
        m = re.search(label, text, re.IGNORECASE)
        if m:
            info[key] = clean_text(m.group(1))
    return info


def _extract_from_iletisim(soup: BeautifulSoup, url: str) -> dict:
    info: dict[str, str] = {}
    img = soup.select_one(".book-cover img, .cover img, .image img, meta[property='og:image']")
    if img:
        c = img.get("content") if img.name == "meta" else (img.get("src") or "")
        if c:
            info["cover_url"] = urljoin("https://iletisim.com.tr", c)
    desc = soup.select_one(".book-description, .description, .spot, .content-text")
    if desc:
        info["description"] = clean_text(desc.get_text(" "))[:2000]
    text = soup.get_text("\n")
    for label, key in [
        (r"Çeviren\s*[:\n]\s*([^\n]{2,80})", "translator"),
        (r"Sayfa\s*(?:Sayısı)?\s*[:\n]\s*(\d+)", "pages"),
        (r"ISBN\s*[:\n]\s*([\d\-X]{10,17})", "isbn"),
        (r"Basım Yılı\s*[:\n]\s*(\d{4})", "pub_year"),
    ]:
        m = re.search(label, text, re.IGNORECASE)
        if m:
            info[key] = clean_text(m.group(1))
    return info


def _extract_from_kitapyurdu_page(soup: BeautifulSoup) -> dict:
    info: dict[str, str] = {}
    img = soup.select_one("#js-book-cover, img[itemprop='image'], .pr_images img, meta[property='og:image']")
    if img:
        c = img.get("content") if img.name == "meta" else (img.get("src") or "")
        if c:
            c = re.sub(r"/wi:\d+/", "/wi:600/", c)
            info["cover_url"] = c
    desc = soup.select_one("#description_text, .info__text, span[itemprop='description']")
    if desc:
        info["description"] = clean_text(desc.get_text(" "))[:2000]

    pub_el = soup.select_one(".pr_producers__publisher a, a[href*='/yayinevi/']")
    if pub_el:
        info["_found_publisher"] = clean_text(pub_el.get_text())

    for tr in soup.select(".attributes tr, table tr"):
        tds = tr.select("td")
        if len(tds) >= 2:
            k = clean_text(tds[0].get_text()).lower()
            v = clean_text(tds[1].get_text())
            if "çevir" in k:
                info["translator"] = v
            elif "sayfa" in k:
                info["pages"] = v
            elif "isbn" in k:
                info["isbn"] = v
            elif "yayın tarihi" in k or "basım" in k:
                ym = re.search(r"(19|20)\d{2}", v)
                if ym:
                    info["pub_year"] = ym.group(0)

    # Line-pair fallback for modern Kitapyurdu layout
    lines = [x.strip() for x in soup.get_text("\n").splitlines() if x.strip()]
    for i, line in enumerate(lines[:-1]):
        low = line.lower()
        nxt = lines[i + 1]
        if low in ("çevirmen:", "çeviren:") and not info.get("translator"):
            info["translator"] = nxt
        elif low == "sayfa sayısı:" and not info.get("pages"):
            info["pages"] = nxt
        elif low == "isbn:" and not info.get("isbn"):
            info["isbn"] = nxt
        elif low == "yayın tarihi:" and not info.get("pub_year"):
            ym = re.search(r"(19|20)\d{2}", nxt)
            if ym:
                info["pub_year"] = ym.group(0)

    if "description" not in info:
        meta_desc = soup.select_one("meta[name='description']")
        if meta_desc and meta_desc.get("content"):
            info["description"] = clean_text(meta_desc["content"])
    return info


def _extract_generic_page(soup: BeautifulSoup, url: str) -> dict:
    info: dict[str, str] = {}
    og_img = soup.select_one("meta[property='og:image']")
    if og_img and og_img.get("content"):
        info["cover_url"] = urljoin(url, og_img["content"])
    og_desc = soup.select_one("meta[property='og:description'], meta[name='description']")
    if og_desc and og_desc.get("content"):
        info["description"] = clean_text(og_desc["content"])
    text = soup.get_text("\n")
    for label, key in [
        (r"Çevir(?:en|men)\s*[:\n]\s*([^\n]{2,80})", "translator"),
        (r"Sayfa\s*(?:Sayısı)?\s*[:\n]\s*(\d+)", "pages"),
        (r"ISBN\s*[:\n]\s*([\d\-X]{10,17})", "isbn"),
        (r"(?:Yayın|Basım)\s*(?:Yılı|Tarihi)\s*[:\n]\s*[^\n]*?((?:19|20)\d{2})", "pub_year"),
    ]:
        m = re.search(label, text, re.IGNORECASE)
        if m:
            info[key] = clean_text(m.group(1))
    return info


def _is_kitapyurdu_in_print(soup: BeautifulSoup) -> bool:
    """Reliably detect whether a Kitapyurdu edition is currently in print / available."""
    raw_text = soup.get_text(" ", strip=True)
    low = raw_text.translate(TR_LOWER_MAP).lower()
    out_markers = (
        "satış yok",
        "tükenmiş",
        "tükendi",
        "temin edilememektedir",
        "temin edilemiyor",
        "satışta değil",
        "baskısı yok",
        "baskısı tükenmiş",
        "stokta yok",
    )
    if any(m in low for m in out_markers):
        return False
    return "sepete ekle" in low


def _kitapyurdu_id(url: str) -> int:
    m = re.search(r"/(\d+)\.html", url)
    return int(m.group(1)) if m else 0


def _fetch_single_ky_page(url: str) -> tuple[str, dict, bool, str, str] | None:
    """Fetch a single Kitapyurdu book page in a worker thread."""
    try:
        with httpx.Client(headers=HTTP_HEADERS, follow_redirects=True, timeout=7.0) as c:
            rb = c.get(url)
            if rb.status_code != 200:
                return None
            sb = BeautifulSoup(rb.text, "lxml")
            h1 = sb.select_one("h1")
            page_title = clean_text(h1.get_text()) if h1 else ""
            info = _extract_from_kitapyurdu_page(sb)
            info["source_url"] = url
            in_print = _is_kitapyurdu_in_print(sb)
            page_norm = normalize_title(sb.get_text(" ", strip=True)[:4000])
            return (page_title, info, in_print, url, page_norm)
    except Exception:
        return None


def _series_keywords(series_name: str) -> list[str]:
    norm = normalize_title(series_name)
    if not norm:
        return []
    if "taskent" in norm:
        return ["taskent"]
    if "hasan ali" in norm:
        return ["hasan ali", "yucel"]
    if "modern klasikler" in norm or "modern dunya" in norm:
        return ["modern klasikler"]
    if "bilimkurgu" in norm:
        return ["bilimkurgu klasikleri"]
    if "japon klasikleri" in norm:
        return ["japon klasikleri"]
    if "karanlik kitaplik" in norm:
        return ["karanlik kitaplik"]
    if "iletisim klasikleri" in norm:
        return ["iletisim klasikleri"]
    return []


def _search_kitapyurdu_parallel(
    title: str,
    author: str,
    publisher: str,
    edition: str,
    collect_all_editions: bool = False,
    primary_url: str = "",
    series_name: str = "",
) -> tuple[dict, list[dict]]:
    """Fast parallel Kitapyurdu search: returns (best_match_info, list_of_editions)."""
    norm_target_title = normalize_title(title)
    series_kws = _series_keywords(series_name) if not collect_all_editions else []
    pub_short = ""
    if publisher:
        p_norm = normalize_title(publisher)
        if "is bankasi" in p_norm:
            pub_short = "İş Bankası"
        elif "yapi kredi" in p_norm or "yky" in p_norm:
            pub_short = "Yapı Kredi"
        elif "iletisim" in p_norm:
            pub_short = "İletişim"
        elif "ithaki" in p_norm:
            pub_short = "İthaki"
        else:
            pub_short = publisher.split("/")[0].split("•")[0].strip()

    ed_kw = "Ciltli" if edition == "hardcover" else ("Sert Kapak" if edition == "sert_kapak" else "")
    query = " ".join(p for p in [title, pub_short if not collect_all_editions else author, ed_kw] if p).strip()
    if not query:
        return {}, []

    candidate_urls: list[str] = []
    seen_urls: set[str] = set()
    if primary_url and "kitapyurdu.com/kitap/" in primary_url:
        u = primary_url.split("?")[0]
        seen_urls.add(u)
        candidate_urls.append(u)

    try:
        with httpx.Client(headers=HTTP_HEADERS, follow_redirects=True, timeout=8.0) as c:
            queries_to_try = [query]
            # If we have a specific series keyword (like Taşkent), also search with it so that exact series edition is in candidates!
            if series_kws:
                queries_to_try.insert(0, f"{title} {series_kws[0]}".strip())
            for q_str in queries_to_try:
                r = c.get(
                    "https://www.kitapyurdu.com/index.php",
                    params={"route": "product/search", "filter_name": q_str},
                )
                if r.status_code == 200:
                    soup = BeautifulSoup(r.text, "lxml")
                    found_urls: list[str] = []
                    for a in soup.select("a[href*='kitapyurdu.com/kitap/']"):
                        href = a["href"].split("?")[0]
                        if "/kitap/" in href and href not in seen_urls:
                            seen_urls.add(href)
                            found_urls.append(href)
                    found_urls.sort(key=_kitapyurdu_id, reverse=True)
                    candidate_urls.extend(found_urls)
    except Exception:
        pass

    limit = 10 if collect_all_editions else 8
    urls_to_fetch = candidate_urls[:limit]
    if not urls_to_fetch:
        return {}, []

    # Fetch candidate pages IN PARALLEL (6x faster!)
    fetched: list[tuple[str, dict, bool, str, str]] = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = [pool.submit(_fetch_single_ky_page, u) for u in urls_to_fetch]
        for f in as_completed(futs):
            res = f.result()
            if res:
                fetched.append(res)

    # Sort fetched results: series-keyword match FIRST, then in-print, then newest ID
    def _rank(item):
        _pt, _inf, _in_p, _u, _pnorm = item
        s_match = bool(series_kws and any(kw in _pnorm for kw in series_kws))
        return (0 if s_match else 1, 0 if _in_p else 1, -_kitapyurdu_id(_u))

    fetched.sort(key=_rank)

    best_info: dict = {}
    fallback_info: dict = {}
    editions: list[dict] = []

    for page_title, info, in_print, url, _pnorm in fetched:
        found_pub = info.get("_found_publisher", "")
        title_ok = (
            not norm_target_title
            or norm_target_title in normalize_title(page_title)
            or normalize_title(page_title) in norm_target_title
        )
        if not title_ok:
            continue

        if found_pub:
            editions.append({
                "publisher": found_pub,
                "title": page_title,
                "in_print": in_print,
                "status": "Baskıda" if in_print else "Tükenmiş",
                "source": "Kitapyurdu",
                "url": url,
            })

        page_edition = detect_edition(page_title, url)
        edition_ok = (edition not in ("paperback", "hardcover", "sert_kapak")) or (page_edition == edition)

        clean_info = {k: v for k, v in info.items() if k != "_found_publisher"}
        if publisher and not collect_all_editions:
            if _publishers_match(publisher, found_pub):
                if edition_ok and not best_info:
                    best_info = clean_info
                elif not fallback_info:
                    fallback_info = clean_info
        else:
            if edition_ok and in_print and not best_info:
                best_info = clean_info
            elif not fallback_info:
                fallback_info = clean_info

    return (best_info or fallback_info), editions


def _search_google_books(title: str, author: str, publisher: str) -> tuple[dict, list[dict]]:
    """Query Google Books API (open bibliographic source) for metadata & publishers."""
    q = f"intitle:{title}"
    if author:
        q += f"+inauthor:{author}"
    if publisher:
        short_pub = publisher.split("/")[0].split("•")[0].strip()
        q += f"+inpublisher:{short_pub}"

    editions: list[dict] = []
    best_info: dict = {}
    try:
        with httpx.Client(headers=HTTP_HEADERS, timeout=6.0) as client:
            r = http_get_with_retry(client, 
                "https://www.googleapis.com/books/v1/volumes",
                params={"q": q, "maxResults": 8, "langRestrict": "tr"},
            )
            items = (r.json().get("items") or []) if r.status_code == 200 else []
            if not items and publisher:
                q2 = f"intitle:{title}" + (f"+inauthor:{author}" if author else "")
                r2 = http_get_with_retry(client, 
                    "https://www.googleapis.com/books/v1/volumes",
                    params={"q": q2, "maxResults": 8, "langRestrict": "tr"},
                )
                items = (r2.json().get("items") or []) if r2.status_code == 200 else []

            for item in items:
                vi = item.get("volumeInfo", {})
                pub = clean_text(vi.get("publisher", ""))
                if pub:
                    editions.append({
                        "publisher": pub,
                        "title": clean_text(vi.get("title", title)),
                        "in_print": None,  # Google Books is bibliographic (doesn't confirm live retail stock)
                        "status": "Katalog Kaydı",
                        "source": "Google Books",
                        "url": vi.get("infoLink") or "",
                    })
                if not best_info:
                    if not publisher or _publishers_match(publisher, pub):
                        info: dict[str, str] = {}
                        if vi.get("description"):
                            info["description"] = clean_text(vi["description"])[:2000]
                        if vi.get("pageCount"):
                            info["pages"] = str(vi["pageCount"])
                        if vi.get("publishedDate"):
                            info["pub_year"] = str(vi["publishedDate"])[:4]
                        for ident in vi.get("industryIdentifiers", []):
                            if ident.get("type") in ("ISBN_13", "ISBN_10"):
                                info["isbn"] = ident.get("identifier", "")
                                break
                        thumbs = vi.get("imageLinks") or {}
                        cover = thumbs.get("large") or thumbs.get("medium") or thumbs.get("thumbnail") or thumbs.get("smallThumbnail") or ""
                        if cover:
                            info["cover_url"] = cover.replace("http://", "https://").replace("zoom=1", "zoom=2")
                        if vi.get("infoLink"):
                            info["source_url"] = vi["infoLink"]
                        best_info = info
    except Exception:
        pass
    return best_info, editions


def _search_open_library(title: str, author: str) -> tuple[dict, list[dict]]:
    """Query Open Library (open-source book catalog) for publishers, first year, ISBN & cover."""
    editions: list[dict] = []
    best_info: dict = {}
    try:
        params = {"title": title, "limit": 5}
        if author:
            params["author"] = author
        with httpx.Client(headers=HTTP_HEADERS, timeout=6.0) as client:
            r = http_get_with_retry(client, "https://openlibrary.org/search.json", params=params)
            if r.status_code != 200:
                return {}, []
            docs = r.json().get("docs") or []
            if not docs:
                return {}, []
            d0 = docs[0]
            if d0.get("first_publish_year"):
                best_info["pub_year"] = str(d0["first_publish_year"])
            if d0.get("number_of_pages_median"):
                best_info["pages"] = str(d0["number_of_pages_median"])
            if d0.get("cover_i"):
                best_info["cover_url"] = f"https://covers.openlibrary.org/b/id/{d0['cover_i']}-L.jpg"
            if d0.get("isbn"):
                best_info["isbn"] = str(d0["isbn"][0])
            if d0.get("key"):
                best_info["source_url"] = f"https://openlibrary.org{d0['key']}"

            # Collect Turkish publishers if present in Open Library records
            for doc in docs:
                langs = doc.get("language") or []
                if "tur" not in langs:
                    continue
                for pub in (doc.get("publisher") or [])[:4]:
                    pub_clean = clean_text(pub)
                    if pub_clean:
                        editions.append({
                            "publisher": pub_clean,
                            "title": clean_text(doc.get("title", title)),
                            "in_print": None,
                            "status": "Open Library",
                            "source": "Open Library",
                            "url": f"https://openlibrary.org{doc.get('key', '')}" if doc.get("key") else "",
                        })
    except Exception:
        pass
    return best_info, editions


def _fetch_direct_url(existing_url: str, publisher: str) -> dict:
    if not existing_url or not existing_url.startswith("http"):
        return {}
    try:
        with httpx.Client(headers=HTTP_HEADERS, follow_redirects=True, timeout=8.0) as client:
            r = http_get_with_retry(client, existing_url)
            if r.status_code != 200:
                return {}
            soup = BeautifulSoup(r.text, "lxml")
            if "iskultur.com.tr" in existing_url:
                return _extract_from_iskultur(soup, existing_url)
            if "iletisim.com.tr" in existing_url:
                return _extract_from_iletisim(soup, existing_url)
            if "kitapyurdu.com" in existing_url:
                ky_info = _extract_from_kitapyurdu_page(soup)
                found_pub = ky_info.pop("_found_publisher", "")
                if not publisher or not found_pub or _publishers_match(publisher, found_pub):
                    return ky_info
                return {}
            return _extract_generic_page(soup, existing_url)
    except Exception:
        return {}


def fetch_book_details(book: dict) -> dict[str, str]:
    """Fetch cover, description, translator, pages, ISBN & current editions in parallel across open sources."""
    title = book.get("title", "")
    author = book.get("author", "")
    existing_url = (book.get("source_url") or "").strip()
    is_static = bool(book.get("series_is_static"))
    edition = book.get("edition", "paperback")
    publisher = (book.get("publisher") or book.get("series_publisher") or "").strip()
    if publisher.lower() in ("kontrol edilecek", "türkçe güncel baskı doğrulanamadı"):
        publisher = ""

    # Fan out to ALL sources in parallel for maximum speed (~2-4 seconds total)!
    direct_info: dict = {}
    ky_info: dict = {}
    ky_editions: list[dict] = []
    gb_info: dict = {}
    gb_editions: list[dict] = []
    ol_info: dict = {}
    ol_editions: list[dict] = []

    with ThreadPoolExecutor(max_workers=4) as pool:
        f_direct = pool.submit(_fetch_direct_url, existing_url, publisher) if existing_url else None
        f_ky = pool.submit(_search_kitapyurdu_parallel, title, author, publisher, edition, is_static, existing_url, book.get("series_name", ""))
        f_gb = pool.submit(_search_google_books, title, author, "" if is_static else publisher)
        f_ol = pool.submit(_search_open_library, title, author)

        if f_direct:
            direct_info = f_direct.result() or {}
        ky_info, ky_editions = f_ky.result()
        gb_info, gb_editions = f_gb.result()
        ol_info, ol_editions = f_ol.result()

    # Merge metadata by priority: Direct Publisher Page -> Kitapyurdu -> Google Books -> Open Library
    result: dict[str, str] = {}
    for src_dict in (direct_info, ky_info, gb_info, ol_info):
        for k, v in src_dict.items():
            if v and not result.get(k):
                result[k] = v

    # For static list books, merge all discovered publishers across Kitapyurdu + Google Books + Open Library
    if is_static:
        merged_pubs: dict[str, dict] = {}
        # Kitapyurdu first (has live in_print / out_of_print stock status)
        for ed in ky_editions:
            pk = _canonical_pub_key(ed["publisher"])
            if pk not in merged_pubs or (ed["in_print"] and not merged_pubs[pk]["in_print"]):
                merged_pubs[pk] = ed
        # Add any Turkish publishers from Google Books / Open Library not already found on Kitapyurdu
        for ed in (gb_editions + ol_editions):
            pk = _canonical_pub_key(ed["publisher"])
            if pk not in merged_pubs:
                merged_pubs[pk] = ed

        editions_sorted = sorted(
            merged_pubs.values(),
            key=lambda x: (0 if x["in_print"] is True else (1 if x["in_print"] is None else 2), x["publisher"]),
        )
        in_print_count = sum(1 for e in editions_sorted if e["in_print"] is True)
        if in_print_count > 0:
            print_status = f"Baskısı Var ({in_print_count} güncel yayınevi)"
        elif editions_sorted:
            print_status = "Güncel Baskısı Tükenmiş / Katalog"
        else:
            print_status = "Güncel Türkçe Baskı Bulunamadı"

        sources_used = ["Kitapyurdu", "Google Books", "Open Library"]
        extra_payload = {
            "print_status": print_status,
            "has_in_print": in_print_count > 0,
            "publishers": editions_sorted,
            "sources": sources_used,
        }
        # Preserve existing author_meta if this book belongs to an author_list
        try:
            prev_extra = json.loads(book.get("extra_info") or "{}")
            if isinstance(prev_extra, dict) and "author_meta" in prev_extra:
                extra_payload["author_meta"] = prev_extra["author_meta"]
        except Exception:
            pass
        result["extra_info"] = json.dumps(extra_payload, ensure_ascii=False)

    # Download & cache cover locally
    cover_url = result.get("cover_url") or book.get("cover_url") or ""
    if cover_url:
        with httpx.Client(headers=HTTP_HEADERS, follow_redirects=True, timeout=8.0) as client:
            local_fname = _download_cover(cover_url, client)
            if local_fname:
                result["cover_local"] = local_fname
                result["cover_url"] = cover_url

    return result
