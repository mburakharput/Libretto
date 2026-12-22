<p align="center">
  <img src="static/icon-256.png" alt="Libretto Logo" width="96" height="96" />
</p>

<h1 align="center">Libretto</h1>

<p align="center">
  <strong>A local personal library application that automatically tracks Turkish publishers’ book series and synchronizes Excel lists in both directions.</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/SQLite-Local-003B57?logo=sqlite&logoColor=white" alt="SQLite" />
  <img src="https://img.shields.io/badge/License-MIT-indigo" alt="MIT License" />
</p>

<p align="center">
  <a href="README.en.md"><img src="https://img.shields.io/badge/Language-English-2563EB?style=for-the-badge" alt="English" /></a>
  <a href="README.md"><img src="https://img.shields.io/badge/Dil-Türkçe-E30A17?style=for-the-badge" alt="Türkçe" /></a>
</p>

---

## Key Features

- **Automatic Publisher Series Tracking:** Automatically detects new books in series from Türkiye İş Bankası Kültür Yayınları, İletişim Yayınları, İthaki Yayınları, Yapı Kredi Yayınları, and any publisher series listed on Kitapyurdu, Kitapambarı or BKM Kitap.
- **Cover Type Separation:** Maintains separate **Paperback / Standard Cover**, **Bound Edition**, **Hardcover** and **All** options for each series, keeping bound and hardcover editions out of standard lists.
- **Safe Two-Way Excel Synchronization:**
  - Automatically imports existing `.xlsx` files (series lists, fixed reading lists and author-based lists).
  - Before adding a new book, creates a dated backup in `data/backups/`, then inserts a row without altering existing cell formatting.
  - Writes **In My Library / Reading / Read** (`Kitaplığımda Var / Okunuyor / Okundu`) statuses back to Excel with one click (`Excel'e İşle`).
- **Parallel Multi-Source Book Details:** When a book is selected, the publisher website, Kitapyurdu, Google Books API and Open Library API are queried concurrently to retrieve the correct cover, translator, page count, publication year, ISBN and back-cover summary **specific to the publisher and series**, and cache them locally.
- **Current Edition & Publisher Tracking for Fixed Lists:** Displays current publication availability in Türkiye (*In Print / Out of Print*) and active publishers for books in fixed lists.
- **Author-Based Lists:** Automatically parses bulk author bibliographies separated by `•` into individually clickable books grouped under author cards.
- **Modern Local Desktop Experience:**
  - **Light / Dark themes** and a **fully offline** local interface.
  - **Narrow / Compact / Wide** window sizes, with the last window size and open tab remembered.
  - Full-screen **cover enlargement preview** (lightbox).
  - Automatic, clean shutdown of the background server when the window closes.
  - Weekly or daily background checks through **Windows Task Scheduler**, with **Windows desktop notifications**.

---

## Installation

### 1. Clone the repository and create a virtual environment
```powershell
git clone https://github.com/mburakharput/Libretto.git
cd Libretto
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
```

### 2. Configure your Excel folder
By default, `.xlsx` files in `~/Desktop/Kitap` are imported automatically. To use another folder, change it in the application's **Settings** (`Ayarlar`) menu or define the `KITAP_EXCEL_DIR` environment variable.

### 3. Launch the application
- **Windows (One Click):** Double-click `Libretto.bat`.
- **From the Command Line:**
  ```powershell
  .\.venv\Scripts\python.exe run.py
  ```
The application opens in standalone window mode at `http://127.0.0.1:8765`.

---

## Automatic Scheduled Updates (Windows)

To check for new books in the background at your chosen frequency, update Excel and send Windows notifications:

```powershell
# Default: Every Sunday at 11:00
.\setup_schedule.ps1

# For daily checks:
.\setup_schedule.ps1 -Frequency Daily -Time "10:00"

# To remove the scheduled task:
.\setup_schedule.ps1 -Remove
```

To run a manual check from the command line:
```powershell
.\.venv\Scripts\python.exe check_updates.py
```

---

## Project Structure

```text
libretto/
├── app/
│   ├── config.py             # Paths and default publisher series definitions
│   ├── db.py                 # SQLite schema, migrations and CRUD operations
│   ├── excel_sync.py         # Excel import, backed-up insertion and two-way status updates
│   ├── updater.py            # Series scanning, change detection, Excel sync and notifications
│   ├── main.py               # FastAPI server and REST API endpoints
│   └── scrapers/
│       ├── base.py           # Turkish text normalization and cover type detection
│       ├── iskultur.py       # Türkiye İş Bankası Kültür Yayınları adapter
│       ├── iletisim.py       # İletişim Yayınları adapter
│       ├── ithaki.py         # İthaki Yayın Grubu adapter
│       ├── kitapambari.py    # Kitapambarı adapter (YKY, etc.)
│       ├── kitapyurdu.py     # Universal Kitapyurdu adapter
│       ├── bkmkitap.py       # Universal BKM Kitap adapter
│       ├── generic.py        # Generic JSON-LD / HTML fallback adapter
│       └── details.py        # Parallel multi-source book details and cover engine
├── static/
│   ├── index.html            # Main interface
│   ├── app.js                # Client-side logic
│   ├── style.css             # Theme and window scaling styles
│   ├── logo.svg              # Libretto vector logo
│   ├── icon-256.png          # High-resolution PNG icon
│   ├── libretto.ico          # Multi-resolution Windows icon
│   └── vendor/tailwindcss.js # Offline local Tailwind CSS
├── tests/
│   └── test_libretto.py      # Automated pytest suite
├── run.py                    # Desktop launcher and clean shutdown monitor
├── check_updates.py          # Scheduled / CLI updater
├── Libretto.bat              # One-click Windows launcher
├── setup_schedule.ps1        # Windows Task Scheduler setup script
├── pyproject.toml
├── requirements.txt
└── LICENSE
```

---

## Building the Windows Application (PackPilot Compatible)

```powershell
.\build-windows.ps1 -Version "1.0.0"
```

This command generates `dist\Libretto.exe` and supporting files. The `windows-build.json` configuration enables direct packaging with PackPilot.

---

## Running Tests

```powershell
.\.venv\Scripts\pytest.exe -v
```

---

## License

This project is licensed under the [MIT License](LICENSE).
