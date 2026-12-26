<p align="center">
  <img src="static/icon-256.png" alt="Libretto Logo" width="96" height="96" />
</p>

<h1 align="center">Libretto</h1>

<p align="center">
  <strong>Türkçe yayınevi kitap dizilerini otomatik takip eden, Excel listeleriyle çift yönlü senkronize çalışan yerel kişisel kütüphane uygulaması.</strong>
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

## Öne Çıkan Özellikler

- **Ortak `multisource` Adaptörü & Geniş Yayınevi Desteği:** Türkiye İş Bankası Kültür Yayınları, İletişim, İthaki, Alfa, Everest, Ayrıntı, Sel, Jaguar, Doğan Kitap, Yordam Kitap, Timaş, Ketebe ve Ötüken Neşriyat dizilerini doğrudan tarar. Doğrudan erişilemeyen yayınevleri (ör. YKY, Can Yayınları) için **D&R + Kitapambarı** kaynaklarını ortak `multisource` adaptörü üzerinden birleştirip yayınevi tutarlılığına göre tekilleştirir.
- **SQLite WAL, Online Yedekleme & Etiketler:** `WAL` modu, tek tıkla zaman damgalı veritabanı yedeği (`/api/backup/export`), varsayılan dizileri eşitleme (`/api/series/sync-defaults`), manuel / ISBN ile kitap ekleme (`/api/books`) ve kitap etiketleri (`tags`) desteklenir.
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
│       ├── multisource.py    # Ortak çoklu kaynak adaptörü (D&R + Kitapambarı + otomatik yönlendirme)
│       ├── dr.py             # D&R arama adaptörü (data-gtm JSON ayrıştırıcı)
│       ├── otuken.py         # Ötüken Neşriyat adaptörü
│       ├── dogan.py          # Doğan Kitap adaptörü
│       ├── ketebe.py         # Ketebe Yayınları adaptörü
│       ├── yordam.py         # Yordam Kitap adaptörü
│       ├── timas.py          # Timaş Yayınları adaptörü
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
