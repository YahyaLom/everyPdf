# Üçüncü Taraf Lisansları

PDF Master Pro, aşağıdaki açık kaynak kütüphaneleri kullanır ve Windows
paketinde (`PDFMasterPro-win64.zip`) bunları birlikte dağıtır. Her kütüphane
kendi lisansı altındadır; telif hakları ilgili sahiplerine aittir.

Uygulamanın kendi kaynak kodu **AGPL-3.0** ile lisanslanmıştır — bkz. [LICENSE](LICENSE).
Bu tercihin nedeni, çekirdek PDF motoru olan **PyMuPDF**'in AGPL-3.0 ile
dağıtılıyor olmasıdır: AGPL bir bileşeni içeren ve dağıtılan bir program da
AGPL koşullarına tabidir.

## Pakete dahil edilen kütüphaneler

| Kütüphane | Sürüm | Lisans | Kullanıldığı yer |
|---|---|---|---|
| PyMuPDF | 1.28.2 | **AGPL-3.0** (veya Artifex ticari lisansı) | Render, birleştir, ayır, döndür, kırp, filigran, karart, önizleme |
| EbookLib | 0.20 | **AGPL-3.0+** | PDF → EPUB |
| img2pdf | 0.6.3 | **LGPL-3.0** | Görsel → PDF (kayıpsız) |
| pikepdf | 10.11.0 | MPL-2.0 | Şifreleme, kilit açma, doğrusallaştırma, onarım |
| pypdf | 6.16.1 | BSD-3-Clause | Yardımcı PDF işlemleri |
| pdf2docx | 0.5.13 | MIT | PDF → Word |
| pdfplumber | 0.11.10 | MIT | PDF → Excel (tablo tespiti) |
| openpyxl | 3.1.5 | MIT | .xlsx yazımı |
| python-pptx | 1.0.2 | MIT | PDF → PowerPoint |
| Pillow | 12.3.0 | MIT-CMU | Görsel işleme, önizleme, karşılaştırma |
| xhtml2pdf | 0.2.17 | Apache-2.0 | HTML/Markdown → PDF |
| Markdown | 3.10.3 | BSD-3-Clause | Markdown → HTML |
| pyHanko | 0.36.2 | MIT | PFX/P12 dijital imza |
| cryptography | 50.0.0 | Apache-2.0 OR BSD-3-Clause | İmza ve şifreleme altyapısı |
| pytesseract | 0.3.13 | Apache-2.0 | OCR sarmalayıcı |
| fastapi | 0.141.1 | MIT | Yerel API sunucusu |
| uvicorn | 0.52.3 | BSD-3-Clause | ASGI sunucusu |
| python-multipart | 0.0.32 | Apache-2.0 | İstek gövdesi ayrıştırma |
| pywebview | 6.2.1 | BSD-3-Clause | Masaüstü penceresi |
| comtypes | 1.4.16 | MIT | MS Office COM yedek motoru (yalnız Windows) |

## Pakete dahil olmayan, isteğe bağlı harici motorlar

Bu araçlar uygulamayla birlikte dağıtılmaz; kullanıcı isterse kendisi kurar ve
uygulama sistemde varsa tespit eder. Kendi lisansları altındadırlar.

| Araç | Lisans | Kullanıldığı yer |
|---|---|---|
| Tesseract OCR | Apache-2.0 | OCR — aranabilir PDF |
| Ghostscript | AGPL-3.0 (veya ticari lisans) | PDF/A dönüşümü, güçlü sıkıştırma |
| LibreOffice | MPL-2.0 | Office → PDF |
| MS Office | Tescilli (Microsoft) | Office → PDF (alternatif) |

## LGPL bileşeni hakkında (img2pdf)

img2pdf LGPL-3.0 ile lisanslıdır. LGPL, kütüphanenin değiştirilmiş sürümüyle
değiştirilebilmesini gerektirir. Uygulamanın tamamı AGPL-3.0 ile kaynak kodu
açık olarak dağıtıldığından bu koşul karşılanır: kaynak koddan derleyerek
kütüphaneyi kendi sürümünüzle değiştirebilirsiniz.

## Kaynak kod

Tüm kaynak kod ve derleme betikleri şu adreste yayınlanmaktadır:
https://github.com/YahyaLom/everyPdf
