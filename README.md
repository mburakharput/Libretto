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
  <a href="#english"><img src="https://img.shields.io/badge/Language-English-2563EB?style=for-the-badge" alt="English" /></a>
  <a href="#türkçe"><img src="https://img.shields.io/badge/Dil-Türkçe-E30A17?style=for-the-badge" alt="Türkçe" /></a>
</p>

---

## English

<details open>
<summary><strong>🇬🇧 English — Expand / Collapse</strong></summary>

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

</details>

---

## Türkçe

<details>
<summary><strong>🇹🇷 Türkçe — Aç / Kapat</strong></summary>

Türkçe yayınevi kitap dizilerini otomatik takip eden, Excel listeleriyle çift yönlü senkronize çalışan yerel kişisel kütüphane uygulaması.

## Öne Çıkan Özellikler

- **Otomatik Yayınevi Dizi Takibi:** Türkiye İş Bankası Kültür Yayınları, İletişim Yayınları, İthaki Yayınları, Yapı Kredi Yayınları ve Kitapyurdu / Kitapambarı / BKM Kitap üzerindeki herhangi bir yayınevi dizisinde yeni çıkan kitapları otomatik tespit eder.
- **Kapak Türü Ayrımı:** Her dizi için **Karton / Normal Kapak**, **Ciltli**, **Sert Kapak** veya **Tümü** seçeneklerini ayrı tutar; ciltli/sert kapak baskıları normal listeye karıştırmaz.
- **Güvenli Çift Yönlü Excel Senkronizasyonu:**
  - Mevcut `.xlsx` listelerinizi (dizi listeleri, sabit okuma listeleri ve yazar odaklı listeler) otomatik içe aktarır.
  - Yeni kitap eklendiğinde önce `data/backups/` klasörüne tarihli yedek alır, ardından mevcut hücre biçimlerini bozmadan satır ekler.
  - Uygulamada işaretlediğiniz **Kitaplığımda Var / Okunuyor / Okundu** durumlarını tek tıkla (`Excel'e İşle`) Excel'e geri işler.
- **Paralel Çoklu Kaynak Kitap Detayları:** Bir kitaba tıkladığınızda yayınevi sayfası, Kitapyurdu, Google Books API ve Open Library API eşzamanlı taranarak **yayınevine ve dizisine özel** doğru kapak, çevirmen, sayfa sayısı, yayın yılı, ISBN ve arka kapak özeti çekilip yerel olarak önbelleğe alınır.
- **Sabit Listelerde Güncel Basım & Yayınevi Takibi:** Sabit listelerdeki kitaplar için Türkiye'deki güncel baskı durumunu (*Baskıda / Tükenmiş*) ve aktif yayınevlerini gösterir.
- **Yazar Odaklı Listeler:** `•` ile ayrılmış toplu yazar eser listelerini otomatik ayrıştırıp yazar kartları altında tekil tıklanabilir kitaplara dönüştürür.
- **Modern Yerel Masaüstü Deneyimi:**
  - **Açık / Koyu tema** desteği ve **%100 çevrimdışı** çalışan yerel arayüz.
  - **Dar / Kompakt / Geniş** pencere boyutları + son pencere boyutu ve son açık sekme hatırlama.
  - Tam ekran **kapak büyütme önizlemesi** (lightbox).
  - Pencere kapatıldığında arka plan sunucusunu otomatik ve temiz kapatma.
  - **Windows Görev Zamanlayıcı** ile haftalık/günlük arka plan kontrolü ve **Windows masaüstü bildirimi**.

---

## Kurulum

### 1. Depoyu klonlayın ve sanal ortam oluşturun
```powershell
git clone https://github.com/mburakharput/Libretto.git
cd Libretto
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
```

### 2. Excel klasörünüzü ayarlayın
Varsayılan olarak `~/Desktop/Kitap` klasöründeki `.xlsx` dosyaları otomatik içe aktarılır. Farklı bir klasör kullanmak isterseniz uygulama içindeki **Ayarlar** menüsünden değiştirebilir veya `KITAP_EXCEL_DIR` ortam değişkenini tanımlayabilirsiniz.

### 3. Uygulamayı başlatın
- **Windows (Tek Tıkla):** `Libretto.bat` dosyasına çift tıklayın.
- **Komut Satırından:**
  ```powershell
  .\.venv\Scripts\python.exe run.py
  ```
Uygulama `http://127.0.0.1:8765` adresinde bağımsız pencere modunda açılır.

---

## Otomatik Zamanlı Güncelleme (Windows)

Arka planda belirlediğiniz sıklıkta yeni kitapları kontrol edip Excel'i güncellemesi ve Windows bildirimi göndermesi için:

```powershell
# Varsayılan: Her Pazar saat 11:00
.\setup_schedule.ps1

# Günlük kontrol için:
.\setup_schedule.ps1 -Frequency Daily -Time "10:00"

# Zamanlanmış görevi kaldırmak için:
.\setup_schedule.ps1 -Remove
```

Komut satırından manuel kontrol çalıştırmak için:
```powershell
.\.venv\Scripts\python.exe check_updates.py
```

---

## Proje Yapısı

```text
libretto/
├── app/
│   ├── config.py             # Yollar ve varsayılan yayınevi dizi tanımları
│   ├── db.py                 # SQLite şeması, migrasyonlar ve CRUD işlemleri
│   ├── excel_sync.py         # Excel içe aktarma, yedekli ekleme ve çift yönlü durum yazma
│   ├── updater.py            # Dizi tarama, fark bulma, Excel senkronizasyonu ve bildirim
│   ├── main.py               # FastAPI sunucusu ve REST API uç noktaları
│   └── scrapers/
│       ├── base.py           # Türkçe normalizasyon ve kapak türü tespiti
│       ├── iskultur.py       # Türkiye İş Bankası Kültür Yayınları adaptörü
│       ├── iletisim.py       # İletişim Yayınları adaptörü
│       ├── ithaki.py         # İthaki Yayın Grubu adaptörü
│       ├── kitapambari.py    # Kitapambarı adaptörü (YKY vb.)
│       ├── kitapyurdu.py     # Evrensel Kitapyurdu adaptörü
│       ├── bkmkitap.py       # Evrensel BKM Kitap adaptörü
│       ├── generic.py        # Genel JSON-LD / HTML yedek adaptörü
│       └── details.py        # Paralel çoklu kaynak kitap detay & kapak motoru
├── static/
│   ├── index.html            # Ana arayüz
│   ├── app.js                # İstemci mantığı
│   ├── style.css             # Tema ve pencere ölçekleme stilleri
│   ├── logo.svg              # Libretto vektörel logosu
│   ├── icon-256.png          # Yüksek çözünürlüklü PNG simge
│   ├── libretto.ico          # Çoklu çözünürlüklü Windows simgesi
│   └── vendor/tailwindcss.js # Çevrimdışı yerel Tailwind CSS
├── tests/
│   └── test_libretto.py      # pytest otomatik test paketi
├── run.py                    # Masaüstü başlatıcı ve temiz kapanış izleyicisi
├── check_updates.py          # Zamanlı / CLI güncelleyici
├── Libretto.bat              # Windows tek tık başlatıcı
├── setup_schedule.ps1        # Windows Görev Zamanlayıcı kurulum betiği
├── pyproject.toml
├── requirements.txt
└── LICENSE
```

---

## Windows Uygulaması Derleme (PackPilot Uyumlu)

```powershell
.\build-windows.ps1 -Version "1.0.0"
```

Bu komut `dist\Libretto.exe` ve destek dosyalarını üretir; `windows-build.json` sayesinde PackPilot ile doğrudan paketlenebilir.

---

## Testleri Çalıştırma

```powershell
.\.venv\Scripts\pytest.exe -v
```

---

## Lisans

Bu proje [MIT Lisansı](LICENSE) altında lisanslanmıştır.

</details>
