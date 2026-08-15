# Yerel (Offline) PDF Araç Seti: Kapsamlı Mimari, Özellikler ve Sistem Kuralları Şartnamesi

Bu belge, **iLovePDF** ve **Smallpdf** gibi popüler bulut tabanlı PDF platformlarının tüm ücretsiz ve ücretli (premium) özelliklerini içeren, **%100 yerel (offline)** çalışan, gizlilik odaklı ve limitsiz bir masaüstü/yerel PDF yönetim uygulamasının kapsamlı teknik şartnamesidir.

---

## 1. Temel Sistem Paradigmaları ve Mimari İlkeler

1. **%100 Yerel ve Çevrimdışı (Privacy-First Architecture):**
   - Hiçbir dosya veya telemetri verisi harici sunuculara aktarılmaz.
   - Tüm işlemler yerel CPU, RAM ve gerektiğinde GPU hızlandırması ile yürütülür.
   - Hassas kurumsal, yasal ve kişisel belgeler için maksimum veri güvenliği sağlanır.

2. **Sıfır Bulut Limiti ve Kotasız Çalışma:**
   - Dosya boyutu kısıtlaması yoktur (RAM ve disk alanı ile sınırlıdır).
   - Saatlik/günlük işlem limitleri veya kuyruk bekleme süreleri bulunmaz.
   - Sınırsız toplu işleme (batch processing) desteklenir.

3. **Asenkron ve Çok İş Parçacıklı (Multi-Threading / Worker Pipeline):**
   - Büyük belgeler veya çoklu dosya işlemleri ana arayüzü (UI) dondurmaz.
   - İşlemler arka plan iş parçacıklarında (Worker Threads / Subprocesses) çalışır.
   - İlerleme çubuğu (progress bar), iptal etme (cancel) ve duraklatma mekanizmaları bulunur.

4. **Akıllı Bellek Yönetimi (Stream & Chunk Processing):**
   - 500 MB+ veya binlerce sayfalık taranmış dokümanlarda bellek taşmasını (OOM) önlemek için sayfa sayfa (lazy loading) ve disk önbellekli akış (streaming) mimarisi kullanılır.

---

## 2. Kapsamlı Özellik Matrisi ve İşlem Şartları

### A. Sayfa Yönetimi ve Organizasyon (Organize & Page Tools)

| Özellik | Açıklama ve Detaylar | Girdi Formatı | Çıktı Formatı | Kullanılacak Kütüphaneler / Motorlar | Şartlar ve Kurallar |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **PDF Birleştirme (Merge)** | Birden fazla PDF dosyasını kullanıcının belirlediği sıralamaya göre tek bir PDF belgesinde toplar. | Çoklu `.pdf` | Tek `.pdf` | `PyMuPDF (fitz)`, `pdf-lib`, `QPDF` | Sayfa yönelimleri ve yer imleri (bookmarks) korunmalıdır. |
| **PDF Ayırma (Split)** | Belgeyi belirli sayfa aralıklarına, tek tek sayfalara veya boyuta göre parçalara böler. | Tek `.pdf` | Çoklu `.pdf` / `.zip` | `PyMuPDF`, `pypdf`, `pdf-lib` | Aralık formatı desteklenmelidir (örn: `1-3, 5, 7-12`). |
| **Sayfa Sıralama & Düzenleme (Organize)** | Sayfaların sırasını sürükle-bırak yöntemiyle değiştirme, boş sayfa ekleme/silme. | `.pdf` | `.pdf` | `PDF.js` (UI render), `PyMuPDF` | Hızlı küçük resim (thumbnail) önbellekleme yapılmalıdır. |
| **Sayfa Döndürme (Rotate)** | Seçili sayfaları veya tüm belgeyi 90°, 180°, 270° döndürme. | `.pdf` | `.pdf` | `PyMuPDF`, `pdf-lib` | Kalıcı dönüşüm meta verilere (`/Rotate`) doğru işlenmelidir. |
| **Sayfa Kırpma (Crop)** | Sayfa kenar boşluklarını manuel veya otomatik olarak kırpma. | `.pdf` | `.pdf` | `PyMuPDF`, `QPDF` | `CropBox` ve `MediaBox` değerleri güncellenmelidir. |
| **Sayfa Ayıklama (Extract Pages)** | Yalnızca seçilen sayfaları alıp yeni bir PDF oluşturma. | `.pdf` | `.pdf` | `PyMuPDF`, `pypdf` | Orijinal dosya değiştirilmeden yeni dosya üretilmelidir. |

---

### B. Dönüştürme Modülleri: PDF'ten Diğer Formatlara (Export / Convert From PDF)

| Özellik | Açıklama ve Detaylar | Çıktı Formatı | Motor & Araçlar | Şartlar ve Kurallar |
| :--- | :--- | :--- | :--- | :--- |
| **PDF $ightarrow$ Word** | Metin, paragraf yapıları, tablolar ve görseller korunarak Word formatına dönüştürülür. | `.docx` | `pdf2docx`, `LibreOffice (headless)`, `Pandoc` | Taranmış dokümansa otomatik OCR'a yönlendirilmelidir. |
| **PDF $ightarrow$ Excel** | Tablo çizgileri ve hücre verileri tespit edilerek elektronik tabloya aktarılır. | `.xlsx` | `pdfplumber`, `Camelot`, `Tabula-py` | Tablosuz metinler ayrı sütun/not olarak korunmalıdır. |
| **PDF $ightarrow$ PowerPoint** | Her sayfa slayt düzenine ve metin kutularına ayrıştırılır. | `.pptx` | `pdf2pptx`, `LibreOffice` | Vektörel grafikler ve arka planlar korunmalıdır. |
| **PDF $ightarrow$ Resim** | PDF sayfalarını yüksek kaliteli görsellere dönüştürür. | `.png`, `.jpg`, `.webp`, `.tiff` | `pdf2image`, `Poppler`, `PyMuPDF` | Çözünürlük seçeneği (72, 150, 300, 600 DPI) sunulmalıdır. |
| **PDF $ightarrow$ Metin / Markdown** | Ham metin ve başlık hiyerarşisi çıkarılır. | `.txt`, `.md` | `pdfminer.six`, `pymupdf4llm` | Okuma sırası ve UTF-8 karakter seti tam korunmalıdır. |
| **PDF $ightarrow$ HTML / EPUB** | E-kitap ve web formatına duyarlı dönüştürme. | `.html`, `.epub` | `pdf2htmlEX`, `Calibre (CLI)` | CSS stilleri gömülü (inline) olarak üretilmelidir. |

---

### C. Dönüştürme Modülleri: Diğer Formatlardan PDF'e (Import / Convert To PDF)

| Girdi Formatı | Açıklama | Çıktı | Motor & Araçlar | Şartlar ve Kurallar |
| :--- | :--- | :--- | :--- | :--- |
| **Word / Excel / PPT** (`.docx`, `.xlsx`, `.pptx`, `.odt`, `.rtf`) | Ofis dosyalarını doğrudan PDF'e derler. | `.pdf` | `LibreOffice (CLI)`, `docx2pdf`, `comtypes` | Yazı tipi gömme ve sayfa düzeni birebir korunmalıdır. |
| **Görseller** (`.jpg`, `.png`, `.webp`, `.tiff`, `.bmp`, `.svg`) | Tek veya çoklu görseli PDF sayfalarına birleştirir. | `.pdf` | `Pillow (PIL)`, `img2pdf` | Kayıpsız yerleştirme ve sayfa boyutu uyumu (A4/Fit) seçeneği olmalıdır. |
| **HTML / URL / Markdown** | Web sayfalarını veya MD dosyalarını PDF raporuna dönüştürür. | `.pdf` | `WeasyPrint`, `Playwright (headless)` | Sayfalama kuralları (`@page CSS`) ve UTF-8 tam desteklenmelidir. |
| **Taranmış Kağıtlar (Tarayıcı Entegrasyonu)** | Yerel tarayıcı donanımından doğrudan PDF oluşturma. | `.pdf` | `SANE` (Linux), `TWAIN` / `WIA` (Windows) | Otomatik eğrilik düzeltme (deskew) ve kırpma uygulanmalıdır. |

---

### D. Optimizasyon, Sıkıştırma ve Onarım (Optimize & Repair)

| Özellik | Detay | Kullanılan Araçlar | Parametreler ve Kurallar |
| :--- | :--- | :--- | :--- |
| **PDF Sıkıştırma (Compress)** | Dosya boyutunu küçültürken okunabilirliği optimize eder. | `Ghostscript`, `QPDF`, `PyMuPDF` | **Düşük (Extreme):** 72 DPI, yüksek görsel sıkıştırma.<br>**Önerilen (Recommended):** 150 DPI, optimum kalite/boyut.<br>**Hafif (Less):** 300 DPI, minimum kayıp. |
| **PDF/A Dönüştürme (Arşivleme)** | Uzun vadeli dijital arşivleme standardına uygunluk (PDF/A-1b, PDF/A-2b, PDF/A-3b). | `Ghostscript`, `VeraPDF` | Tüm yazı tipleri gömülmeli, aygıt bağımlı renkler standartlaştırılmalıdır. |
| **Bozuk PDF Onarma (Repair)** | Hasarlı XREF tablolarını ve bozuk akışları (streams) onarır. | `Ghostscript`, `QPDF`, `mutool clean` | Kurtarılabilecek tüm sayfalar taranarak yeniden indekslenir. |
| **Doğrusallaştırma (Fast Web View)** | Web üzerinden sayfaların anında yüklenmesi için bayt aralığı optimizasyonu. | `qpdf --linearize` | Akış nesneleri başa taşınır. |

---

### E. Güvenlik, İmza ve Gizlilik (Security & Compliance)

| Özellik | Açıklama | Kullanılan Kütüphaneler | Güvenlik Şartları |
| :--- | :--- | :--- | :--- |
| **Şifreleme (Protect)** | Belgeye açılış ve yetkilendirme parolası koyar. | `QPDF`, `PyMuPDF`, `pycryptodome` | 128-bit ve 256-bit AES şifreleme desteği; yazdırma/kopyalama kısıtlamaları. |
| **Kilit Açma (Unlock)** | Parolası bilinen PDF'in kısıtlamalarını ve şifresini kaldırır. | `QPDF`, `pypdf` | Geçerli şifre girildiğinde kısıtlama baytları sıfırlanmalıdır. |
| **Hassas Veri Karartma (Redact)** | TC Kimlik, Kredi Kartı, İsim vb. verileri kalıcı olarak siler. | `PyMuPDF (apply_redactions)` | Sadece üzerini boyamak yetmez; altındaki metin ve vektör katmanı tamamen silinmelidir. |
| **Dijital / Elektronik İmza (Sign)** | El yazısı imza yerleştirme veya PFX/P12 dijital sertifika ile imzalama. | `pyHanko`, `cryptography`, `Canvas UI` | Zaman damgası (Timestamp Authority - TSA) ve sertifika zincir doğrulama. |
| **Filigran & Sayfa Numarası (Watermark & Bates)** | Belgenin arka veya ön planına metin/logo filigranı, sayfa numarası ekler. | `PyMuPDF`, `ReportLab` | Opaklık, açı, font boyutu ve marjin ayarları desteklenmelidir. |

---

### F. OCR ve Akıllı İşlemler (AI & OCR Tools)

| Özellik | Açıklama | Motor & Çözümler | Teknik Şartlar |
| :--- | :--- | :--- | :--- |
| **Aranabilir PDF (Searchable PDF)** | Taranmış veya fotoğraflanmış belgelere görünmez metin katmanı ekler. | `Tesseract OCR`, `OCRmyPDF`, `PaddleOCR` | Çok dilli sözlük desteği (Türkçe, İngilizce vb.) ve otomatik yön düzeltme. |
| **PDF Karşılaştırma (Compare)** | İki PDF arasındaki metin ve görsel farklarını vurgular. | `PyMuPDF`, `diff-match-patch`, `Pillow` | Sayfa sayfa görsel fark katmanı ve yan yana metin farkı görünümü. |
| **Meta Veri Temizleme & Düzenleme** | Yazar, oluşturulma tarihi, yazılım bilgisi vb. EXIF verilerini silme/düzenleme. | `PyMuPDF`, `exiftool` | Gizlilik için tüm geçmiş (history) ve meta veriler temizlenebilmelidir. |

---

## 3. Önerilen Teknoloji Mimarisi (Tech Stack)

### Seçenek 1: Modern Masaüstü (Tauri + Python / Rust Backend) - *En Önerilen*
- **Arayüz (Frontend):** React / Vue.js + Tailwind CSS + PDF.js (Ultra hafif, modern UI).
- **Masaüstü Katmanı:** Tauri (Rust tabanlı; düşük RAM kullanımı, yüksek güvenlik).
- **İşlem Motoru:** Python CLI / Rust Crates (`lopdf`, `pdf-extract`, `image-rs`, `tesseract-sys`).

### Seçenek 2: Tam Python Tabanlı (PyQt6 / PySide6 / CustomTkinter)
- **Arayüz & Mantık:** Tek dil (Python), hızlı prototipleme ve kolay kütüphane entegrasyonu.
- **Paketleme:** PyInstaller veya Briefcase ile tek tıklamayla çalışan `.exe` / `.dmg` / `.AppImage`.

---

## 4. Sistem Gereksinimleri ve Hata Yönetimi Kuralları

1. **Bağımlılık İzolasyonu:**
   - Harici ikili dosyalar (`poppler-utils`, `tesseract`, `ghostscript`, `libreoffice`) uygulamanın kurulum dizininde (portable) yer almalı veya ilk açılışta yerel olarak kurulmalıdır.
2. **Kritik Hata & Güvenli Çıkış (Graceful Degradation):**
   - Şifreli bir dosya açılmaya çalışıldığında kullanıcıya anında şifre diyaloğu sunulmalıdır.
   - Hatalı/bozuk sayfalarda işlem tamamen çökmek yerine hatalı sayfayı atlayıp kullanıcıya rapor vermelidir.
3. **Geçici Dosya Temizliği (Temp Clean-up):**
   - İşlem sırasında `/temp` dizininde oluşturulan ara dosyalar, işlem başarılı veya başarısız olsun her durumda `try...finally` bloklarıyla tamamen silinmelidir.

---
*Bu şartname belgesi yerel PDF araç seti geliştirme projesinin teknik kılavuzu olarak hazırlanmıştır.*
