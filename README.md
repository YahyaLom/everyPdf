# PDF Master Pro

**%100 yerel (offline), limitsiz, gizlilik odaklı masaüstü PDF araç seti.**

Hiçbir dosya veya telemetri verisi dışarı gönderilmez; tüm işlemler yerel CPU/RAM üzerinde,
arka plan worker'larında çalışır. Dosya boyutu sınırı ve işlem kotası yoktur.

## İndirme

**Seçenek 1 — Hazır uygulama (Python gerekmez):**
[Releases](../../releases) sayfasından `PDFMasterPro-win64.zip` dosyasını indirin
("Source code" arşivleri değil), zip'e sağ tıklayıp **Özellikler → Engellemeyi kaldır**
işaretleyin, klasöre çıkarın ve `PDFMasterPro.exe`'yi çalıştırın.

> **"Python.Runtime" hatası alıyorsanız:** Windows, internetten indirilen dosyaları
> engeller (Mark of the Web) ve .NET bileşeni yüklenemez. Çözüm: klasördeki
> `Baslat.bat` dosyasını bir kez çalıştırın — engeli kaldırıp uygulamayı açar.
> Sonraki açılışlarda doğrudan exe kullanılabilir.

> **Kısayol:** Uygulama ilk açılışta masaüstüne ve Başlat menüsüne kısayol eklemeyi
> teklif eder. İstediğiniz zaman **Ayarlar → Kısayollar** bölümünden ekleyip
> kaldırabilirsiniz. Klasörü taşırsanız kısayolu Ayarlar'dan bir kez yeniden ekleyin.

**Seçenek 2 — Kaynak koddan (Python 3.11+ gerekir):**

```powershell
git clone <depo-adresi>
cd everyPdf
.\run.ps1          # ilk çalıştırmada venv kurar, sonra pencereyi açar
```

Geliştiriciler için exe paketleme: `.\scripts\build_exe.ps1` → `dist\PDFMasterPro-win64.zip`.
`v*` etiketi push'landığında GitHub Actions aynı paketi otomatik derleyip Release'e ekler.

## Hızlı Başlangıç

```powershell
# Windows
.\run.ps1          # veya run.bat — ilk çalıştırmada venv kurar, sonra pencereyi açar
```

Geliştirme modu (yalnız yerel sunucu + tarayıcı):

```powershell
.\run.ps1 --browser
```

> Uygulama penceresi Windows 11'de hazır gelen **Edge WebView2** üzerinde açılır.
> Sunucu yalnızca `127.0.0.1`'e bağlanır; dışarıya hiçbir bağlantı kurulmaz.

## Mimari

```
app/
├── main.py                  # giriş: uvicorn thread + pywebview native pencere + JS köprüsü
├── backend/
│   ├── server.py            # FastAPI (yalnız 127.0.0.1): araçlar, işler, önizleme, ayarlar
│   ├── jobs.py              # asenkron iş kuyruğu: progress / pause / cancel (non-blocking UI)
│   ├── errors.py            # tiplenmiş, kullanıcı dostu hata katmanı
│   ├── tempfiles.py         # izole geçici dizinler, try/finally temizlik, LRU thumb cache
│   ├── deps.py              # harici motor tespiti (tesseract/ghostscript/libreoffice/MS Office)
│   ├── settings.py          # JSON ayarlar (%APPDATA%\PdfMasterPro)
│   ├── pdfio.py             # güvenli PDF açma + sayfa aralığı ayrıştırma
│   └── tools/
│       ├── registry.py      # 28 aracın tek kaynak kataloğu (UI formları bu şemadan üretilir)
│       ├── organize.py      # merge, split, rotate, crop, extract, organize, boş sayfa
│       ├── convert_from.py  # PDF → Word/Excel/PPT/görsel/metin/MD/HTML/EPUB
│       ├── convert_to.py    # Office/görsel/HTML/MD/TXT → PDF
│       ├── optimize.py      # sıkıştırma, PDF/A, onarım, doğrusallaştırma
│       ├── security.py      # şifrele, kilit aç, karart, imzala, filigran, sayfa no/Bates
│       ├── ocr.py           # Tesseract ile aranabilir PDF
│       ├── smart.py         # karşılaştırma, metadata düzenleme/temizleme
│       └── preview.py       # lazy thumbnail render + disk önbelleği
└── frontend/                # saf HTML/CSS/JS SPA — design token sistemi, dark mode, sıfır CDN
```

### Motor seçimleri

| İhtiyaç | Birincil motor | Not |
| --- | --- | --- |
| PDF çekirdeği | **PyMuPDF (fitz)** | render, merge, split, redact, watermark… |
| QPDF işlevleri | **pikepdf** (gömülü QPDF) | AES-256 şifreleme, unlock, linearize, repair — CLI gerekmez |
| PDF → Word | **pdf2docx** | taranmış belgede OCR'a yönlendirir |
| PDF → Excel | **pdfplumber + openpyxl** | tablosuz metin ayrı sekmeye düşer |
| Görsel → PDF | **img2pdf + Pillow** | kayıpsız yerleştirme |
| HTML/MD → PDF | **xhtml2pdf + markdown** | saf Python, `@page` CSS desteği |
| Dijital imza | **pyHanko** | PFX/P12 + imza doğrulama |
| Sıkıştırma | Ghostscript *(varsa)* → PyMuPDF yerel motor | kazanç yoksa kalite korunur |

### Opsiyonel harici motorlar (graceful degradation)

Bu araçlar **pip ile kurulamaz**; yoklarsa ilgili özellik kullanıcıya net bir kurulum
yönergesiyle hata verir, uygulamanın geri kalanı tam çalışır. Ayarlar ekranı kurulum
durumunu canlı gösterir; özel yol da atanabilir:

```powershell
winget install UB-Mannheim.TesseractOCR        # OCR (Türkçe dil paketini seçin)
winget install ArtifexSoftware.GhostScript     # PDF/A + daha güçlü sıkıştırma
winget install TheDocumentFoundation.LibreOffice  # Office → PDF (MS Office varsa gerekmez)
```

## Lisans

PDF Master Pro **GNU Affero General Public License v3.0 (AGPL-3.0)** ile
lisanslanmıştır. Tam metin: [LICENSE](LICENSE)

Copyright (C) 2026 Yahya Haliloğlu

> Bu program özgür yazılımdır: Free Software Foundation tarafından yayımlanan
> GNU Affero Genel Kamu Lisansı'nın 3. sürümü ya da (tercihinize bağlı olarak)
> daha sonraki bir sürümü koşulları altında yeniden dağıtabilir ve/veya
> değiştirebilirsiniz. Bu program faydalı olacağı umuduyla dağıtılmaktadır;
> ancak HİÇBİR GARANTİ VERİLMEZ — SATILABİLİRLİK veya BELİRLİ BİR AMACA
> UYGUNLUK zımni garantisi dahi yoktur. Ayrıntılar için GNU Affero Genel Kamu
> Lisansı'na bakınız.

Pratikte bu şu anlama gelir: yazılımı özgürce kullanabilir, inceleyebilir,
değiştirebilir ve dağıtabilirsiniz — **değiştirilmiş sürümü dağıtırsanız veya
ağ üzerinden hizmet olarak sunarsanız kaynak kodunu da aynı lisansla
sunmanız gerekir.**

**Neden AGPL?** Uygulamanın çekirdek PDF motoru olan PyMuPDF, AGPL-3.0 ile
dağıtılmaktadır (alternatifi Artifex'ten alınacak ticari lisanstır). AGPL bir
bileşeni içeren ve dağıtılan bir programın tamamı da AGPL koşullarına tabi
olduğundan, proje bu lisansı benimsemiştir.

Kullanılan tüm kütüphanelerin lisans listesi: [THIRD-PARTY-LICENSES.md](THIRD-PARTY-LICENSES.md)

> **Not:** v1.1.0 ve öncesi sürümler MIT lisansı ile yayımlanmıştı. Yayımlanmış
> sürümlerin lisansı geri alınamaz; bu değişiklik v1.1.1 ve sonrası için geçerlidir.

## Testler

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
```

Testler; mutlu yolların yanında bozuk PDF, yanlış parola, geçersiz sayfa aralığı ve
eksik bağımlılık senaryolarını da doğrular.

## Tasarım

UI, `TamTasarim.md` / `design.md` dokümanındaki design token sistemi ile birebir kuruludur:
semantic CSS değişkenleri, light/dark/system tema, 8px spacing, Lucide çizgi ikon seti,
ortak Tool Workspace pattern'i (Upload → Queue → Options → Action → Processing → Result),
`Ctrl+K` global arama, sürükle-bırak sayfa düzenleyici ve klavye erişilebilirliği.
