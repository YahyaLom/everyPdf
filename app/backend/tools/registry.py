"""Araç kayıt sistemi — tek kaynak (single source of truth).

Her araç: kimlik, kategori, UI meta verisi (ikon, renk, açıklama), kabul edilen
dosya türleri, seçenek şeması (frontend formu bu şemadan üretir) ve handler.
Tasarım dokümanı §23/§81: 30+ araç tek workspace pattern'i + araç-özel seçenekler.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from . import convert_from, convert_to, ocr, optimize, organize, security, smart

PDF = [".pdf"]
OFFICE = sorted(convert_to.OFFICE_EXTS)
IMAGES = sorted(convert_to.IMAGE_EXTS)
WEB = [".html", ".htm", ".md", ".markdown"]


@dataclass
class Tool:
    id: str
    title: str
    description: str
    category: str
    icon: str            # lucide ikon adı (frontend sözlüğünde)
    color: str           # tool icon rengi: red|orange|blue|green|cyan|purple|dark|amber
    handler: Callable
    accept: list[str] = field(default_factory=lambda: PDF)
    multiple: bool = False
    min_files: int = 1
    action_label: str = "Başlat"
    options: list[dict] = field(default_factory=list)
    quick: bool = False       # ana sayfa hızlı araçlar
    custom_ui: str = ""       # "organize" gibi özel ekranlar
    notice: str = ""          # işlem öncesi kullanıcıya gösterilen uyarı/risk notu

    def to_dict(self) -> dict:
        return {
            "id": self.id, "title": self.title, "description": self.description,
            "category": self.category, "icon": self.icon, "color": self.color,
            "accept": self.accept, "multiple": self.multiple, "min_files": self.min_files,
            "action_label": self.action_label, "options": self.options,
            "quick": self.quick, "custom_ui": self.custom_ui, "notice": self.notice,
        }


def _opt(name, label, type_, default=None, **kw) -> dict:
    d = {"name": name, "label": label, "type": type_, "default": default}
    d.update(kw)
    return d


RANGES_OPT = _opt("ranges", "Sayfa aralığı", "text", "",
                  placeholder="örn: 1-3, 5, 7-12 (boş = tümü)")

TOOLS: list[Tool] = [
    # ---------- SAYFA YÖNETİMİ ----------
    Tool("merge", "PDF Birleştir", "Birden fazla PDF dosyasını tek bir belgede birleştirin.",
         "pages", "merge", "red", organize.merge, PDF, multiple=True, min_files=2,
         action_label="PDF'leri Birleştir", quick=True,
         options=[
             _opt("output_name", "Çıktı dosya adı", "text", "Birlesik",
                  placeholder="uzantı (.pdf) otomatik eklenir"),
             _opt("skip_errors", "Hatalı dosyaları atla", "checkbox", False),
         ]),
    Tool("split", "PDF Ayır", "Belgeyi sayfa aralıklarına veya tek sayfalara bölün.",
         "pages", "split", "orange", organize.split, PDF,
         action_label="PDF'i Ayır", quick=True,
         options=[
             _opt("mode", "Ayırma modu", "select", "ranges", choices=[
                 {"value": "ranges", "label": "Sayfa aralığı"},
                 {"value": "each", "label": "Her sayfa ayrı PDF"},
                 {"value": "every_n", "label": "Her N sayfada böl"},
             ]),
             _opt("ranges", "Sayfa aralığı", "text", "", placeholder="örn: 1-3, 5, 7-12",
                  show_if={"mode": "ranges"}),
             _opt("every_n", "N (sayfa)", "number", 2, min=1, show_if={"mode": "every_n"}),
             _opt("zip_output", "Çoklu çıktıyı ZIP'e paketle", "checkbox", False),
         ]),
    Tool("organize", "Sayfa Düzenle", "Sayfaları sürükleyerek sıralayın, silin, döndürün, boş sayfa ekleyin.",
         "pages", "organize", "purple", organize.organize, PDF,
         action_label="Değişiklikleri Uygula", custom_ui="organize"),
    Tool("rotate", "Sayfa Döndür", "Seçili sayfaları veya tüm belgeyi 90°, 180°, 270° döndürün.",
         "pages", "rotate", "cyan", organize.rotate, PDF, multiple=True,
         action_label="Döndür",
         options=[
             _opt("angle", "Açı", "select", 90, choices=[
                 {"value": 90, "label": "90° (saat yönü)"},
                 {"value": 180, "label": "180°"},
                 {"value": 270, "label": "270° (saat yönü tersi)"},
             ]),
             RANGES_OPT,
         ]),
    Tool("crop", "Sayfa Kırp", "Kenar boşluklarını elle veya otomatik olarak kırpın.",
         "pages", "crop", "green", organize.crop, PDF,
         action_label="Kırp",
         options=[
             _opt("auto", "Otomatik kırp (içeriğe göre)", "checkbox", False),
             _opt("top_mm", "Üst (mm)", "number", 10, min=0, show_if={"auto": False}),
             _opt("bottom_mm", "Alt (mm)", "number", 10, min=0, show_if={"auto": False}),
             _opt("left_mm", "Sol (mm)", "number", 10, min=0, show_if={"auto": False}),
             _opt("right_mm", "Sağ (mm)", "number", 10, min=0, show_if={"auto": False}),
             RANGES_OPT,
         ]),
    Tool("extract", "Sayfa Ayıkla", "Seçtiğiniz sayfalardan yeni bir PDF oluşturun.",
         "pages", "extract", "blue", organize.extract_pages, PDF,
         action_label="Sayfaları Ayıkla",
         options=[_opt("ranges", "Ayıklanacak sayfalar", "text", "",
                       placeholder="örn: 1-3, 5, 7-12", required=True)]),
    Tool("insert-blank", "Boş Sayfa Ekle", "Belgenin istediğiniz konumuna boş sayfa ekleyin.",
         "pages", "blank", "dark", organize.insert_blank, PDF,
         action_label="Boş Sayfa Ekle",
         options=[
             _opt("position", "Konum (bu sayfadan önce)", "number", 1, min=1),
             _opt("count", "Sayfa adedi", "number", 1, min=1),
         ]),

    # ---------- PDF'TEN DÖNÜŞTÜR ----------
    Tool("pdf-to-word", "PDF → Word", "Metin, tablo ve görselleri koruyarak Word'e dönüştürün.",
         "from-pdf", "word", "blue", convert_from.pdf_to_word, PDF,
         action_label="Word'e Dönüştür", quick=True, options=[RANGES_OPT]),
    Tool("pdf-to-excel", "PDF → Excel", "Tabloları tespit edip elektronik tabloya aktarın.",
         "from-pdf", "excel", "green", convert_from.pdf_to_excel, PDF,
         action_label="Excel'e Dönüştür", quick=True, options=[RANGES_OPT]),
    Tool("pdf-to-pptx", "PDF → PowerPoint", "Her sayfayı yüksek kaliteli slayta dönüştürün.",
         "from-pdf", "ppt", "orange", convert_from.pdf_to_pptx, PDF,
         action_label="Sunuya Dönüştür",
         options=[_opt("dpi", "Çözünürlük (DPI)", "select", 150, choices=[
             {"value": 96, "label": "96 DPI"}, {"value": 150, "label": "150 DPI"},
             {"value": 300, "label": "300 DPI"}]), RANGES_OPT]),
    Tool("pdf-to-image", "PDF → Görsel", "Sayfaları PNG, JPG, WEBP veya TIFF görsellerine dönüştürün.",
         "from-pdf", "image", "cyan", convert_from.pdf_to_images, PDF,
         action_label="Görsellere Dönüştür", quick=True,
         options=[
             _opt("format", "Biçim", "select", "png", choices=[
                 {"value": "png", "label": "PNG"}, {"value": "jpg", "label": "JPG"},
                 {"value": "webp", "label": "WEBP"}, {"value": "tiff", "label": "TIFF"}]),
             _opt("dpi", "Çözünürlük (DPI)", "select", 150, choices=[
                 {"value": 72, "label": "72"}, {"value": 150, "label": "150"},
                 {"value": 300, "label": "300"}, {"value": 600, "label": "600"}]),
             _opt("quality", "Kalite (JPG/WEBP)", "number", 90, min=10, max=100),
             RANGES_OPT,
         ]),
    Tool("pdf-to-text", "PDF → Metin", "Ham metni veya başlık yapılı Markdown çıktısını alın.",
         "from-pdf", "text", "dark", convert_from.pdf_to_text, PDF,
         action_label="Metne Dönüştür",
         options=[_opt("format", "Biçim", "select", "txt", choices=[
             {"value": "txt", "label": "Düz metin (.txt)"},
             {"value": "md", "label": "Markdown (.md)"}]), RANGES_OPT]),
    Tool("pdf-to-html", "PDF → HTML", "Belgeyi gömülü stillerle tek HTML dosyasına dönüştürün.",
         "from-pdf", "html", "amber", convert_from.pdf_to_html, PDF,
         action_label="HTML'e Dönüştür", options=[RANGES_OPT]),
    Tool("pdf-to-epub", "PDF → EPUB", "Belgeyi e-kitap (EPUB) biçimine dönüştürün.",
         "from-pdf", "epub", "purple", convert_from.pdf_to_epub, PDF,
         action_label="EPUB'a Dönüştür", options=[RANGES_OPT]),
    Tool("pdf-to-udf", "PDF → UDF", "PDF'i UYAP (UDF) belgesine dönüştürün.",
         "from-pdf", "office", "red", convert_from.pdf_to_udf, PDF,
         action_label="UDF'e Dönüştür", options=[RANGES_OPT],
         notice="UDF akışkan bir metin biçimidir: metin, kalın/italik ve hizalama büyük "
                "ölçüde korunur; tablolar, çok sütunlu düzenler ve görseller düz metin "
                "akışına dönüşür (görseller aktarılmaz). Taranmış PDF'lerde önce OCR "
                "uygulayın. Çıktıyı UYAP Editör'de açıp kontrol etmeniz önerilir."),

    # ---------- PDF'E DÖNÜŞTÜR ----------
    Tool("office-to-pdf", "Office → PDF", "Word, Excel, PowerPoint ve ODF belgelerini PDF'e dönüştürün.",
         "to-pdf", "office", "blue", convert_to.office_to_pdf, OFFICE, multiple=True,
         action_label="PDF'e Dönüştür", quick=True,
         options=[_opt("skip_errors", "Hatalı dosyaları atla", "checkbox", True)]),
    Tool("image-to-pdf", "Görsel → PDF", "Görselleri kayıpsız şekilde PDF sayfalarına dönüştürün.",
         "to-pdf", "image", "cyan", convert_to.images_to_pdf, IMAGES, multiple=True,
         action_label="PDF Oluştur",
         options=[
             _opt("page_size", "Sayfa boyutu", "select", "fit", choices=[
                 {"value": "fit", "label": "Görsel boyutunda"},
                 {"value": "a4", "label": "A4"}]),
             _opt("output_name", "Çıktı dosya adı", "text", "",
                  placeholder="boş = ilk görselin adı · uzantı otomatik eklenir"),
         ]),
    Tool("html-to-pdf", "HTML/MD → PDF", "HTML sayfalarını veya Markdown dosyalarını PDF raporuna dönüştürün.",
         "to-pdf", "html", "amber", convert_to.html_to_pdf, WEB,
         action_label="PDF'e Dönüştür"),
    Tool("udf-to-pdf", "UDF → PDF", "UYAP (UDF) belgelerini paragraf düzenini koruyarak PDF'e dönüştürün.",
         "to-pdf", "office", "red", convert_to.udf_to_pdf, [".udf"], multiple=True,
         action_label="PDF'e Dönüştür"),

    # ---------- OPTİMİZASYON ----------
    Tool("compress", "PDF Sıkıştır", "Dosya boyutunu kaliteyi koruyarak küçültün.",
         "optimize", "compress", "orange", optimize.compress, PDF, multiple=True,
         action_label="Sıkıştır", quick=True,
         options=[_opt("profile", "Sıkıştırma düzeyi", "select", "recommended", choices=[
             {"value": "extreme", "label": "Yüksek sıkıştırma (72 DPI)"},
             {"value": "recommended", "label": "Önerilen (150 DPI)"},
             {"value": "less", "label": "Hafif — en iyi kalite (300 DPI)"}])]),
    Tool("pdfa", "PDF/A Arşiv", "Uzun vadeli arşivleme standardına (PDF/A) dönüştürün.",
         "optimize", "archive", "dark", optimize.to_pdfa, PDF,
         action_label="PDF/A'ya Dönüştür",
         options=[_opt("level", "PDF/A düzeyi", "select", "2", choices=[
             {"value": "1", "label": "PDF/A-1b"}, {"value": "2", "label": "PDF/A-2b"},
             {"value": "3", "label": "PDF/A-3b"}])]),
    Tool("repair", "PDF Onar", "Bozuk XREF tablolarını ve akışları onarın, sayfaları kurtarın.",
         "optimize", "repair", "green", optimize.repair, PDF, action_label="Onar"),
    Tool("linearize", "Hızlı Web Görünümü", "Web'de anında yüklenme için PDF'i doğrusallaştırın.",
         "optimize", "zap", "cyan", optimize.linearize, PDF, multiple=True,
         action_label="Doğrusallaştır"),

    # ---------- GÜVENLİK ----------
    Tool("protect", "Şifre Koru", "Belgeye AES-128/256 parola ve yetki kısıtlamaları ekleyin.",
         "security", "lock", "red", security.protect, PDF, multiple=True,
         action_label="PDF'i Koru",
         options=[
             _opt("user_password", "Açılış parolası", "password", "", required=True),
             _opt("owner_password", "Yetki parolası (opsiyonel)", "password", ""),
             _opt("encryption", "Şifreleme", "select", "aes-256", choices=[
                 {"value": "aes-256", "label": "AES-256"},
                 {"value": "aes-128", "label": "AES-128"}]),
             _opt("restrict_print", "Yazdırmayı kısıtla", "checkbox", False),
             _opt("restrict_copy", "Kopyalamayı kısıtla", "checkbox", False),
             _opt("restrict_modify", "Değiştirmeyi kısıtla", "checkbox", False),
         ]),
    Tool("unlock", "Kilit Aç", "Parolasını bildiğiniz PDF'in şifresini ve kısıtlamalarını kaldırın.",
         "security", "unlock", "green", security.unlock, PDF, multiple=True,
         action_label="Kilidi Aç",
         options=[_opt("unlock_password", "PDF parolası", "password", "")]),
    Tool("redact", "Veri Karart", "Hassas verileri kalıcı olarak silin (geri getirilemez).",
         "security", "redact", "dark", security.redact, PDF,
         action_label="Kalıcı Olarak Karart",
         options=[
             _opt("terms", "Karartılacak metinler (her satıra bir)", "textarea", ""),
             _opt("presets", "Hazır desenler", "multicheck", [], choices=[
                 {"value": "tckn", "label": "TC Kimlik No"},
                 {"value": "credit_card", "label": "Kredi kartı numarası"},
                 {"value": "iban", "label": "IBAN"},
                 {"value": "email", "label": "E-posta adresi"},
                 {"value": "phone", "label": "Telefon numarası"}]),
             _opt("use_regex", "Metinleri düzenli ifade (regex) olarak yorumla", "checkbox", False),
             RANGES_OPT,
         ]),
    Tool("sign", "İmza Ekle", "El yazısı imza görseli yerleştirin veya PFX/P12 ile dijital imzalayın.",
         "security", "sign", "purple", security.sign, PDF,
         action_label="İmzala",
         options=[
             _opt("mode", "İmza türü", "select", "image", choices=[
                 {"value": "image", "label": "Görsel imza (PNG/JPG)"},
                 {"value": "digital", "label": "Dijital sertifika (PFX/P12)"}]),
             _opt("image_path", "İmza görseli", "file", "", accept=[".png", ".jpg", ".jpeg"],
                  show_if={"mode": "image"}),
             _opt("page", "Sayfa", "number", 1, min=1, show_if={"mode": "image"}),
             _opt("position", "Konum", "select", "bottom-right", choices=[
                 {"value": "bottom-right", "label": "Sağ alt"},
                 {"value": "bottom-left", "label": "Sol alt"},
                 {"value": "top-right", "label": "Sağ üst"},
                 {"value": "top-left", "label": "Sol üst"}], show_if={"mode": "image"}),
             _opt("scale", "Boyut (sayfa genişliği oranı)", "number", 0.25, min=0.05, max=1, step=0.05,
                  show_if={"mode": "image"}),
             _opt("pfx_path", "Sertifika dosyası (PFX/P12)", "file", "",
                  accept=[".pfx", ".p12"], show_if={"mode": "digital"}),
             _opt("pfx_password", "Sertifika parolası", "password", "", show_if={"mode": "digital"}),
             _opt("reason", "İmza nedeni", "text", "", show_if={"mode": "digital"}),
         ]),
    Tool("verify-sign", "İmza Doğrula", "Belgedeki dijital imzaların geçerliliğini denetleyin.",
         "security", "shield", "green", security.verify_signatures, PDF,
         action_label="İmzaları Doğrula"),
    Tool("watermark", "Filigran Ekle", "Metin veya logo filigranı ekleyin; opaklık ve açı ayarlayın.",
         "security", "watermark", "cyan", security.watermark, PDF, multiple=True,
         action_label="Filigran Ekle",
         options=[
             _opt("text", "Filigran metni", "text", "GİZLİ"),
             _opt("image_path", "Logo görseli (opsiyonel)", "file", "",
                  accept=[".png", ".jpg", ".jpeg"]),
             _opt("opacity", "Opaklık", "number", 0.15, min=0.05, max=1, step=0.05),
             _opt("angle", "Açı (derece)", "number", 45, min=0, max=360),
             _opt("fontsize", "Yazı boyutu", "number", 48, min=8, max=200),
             _opt("color", "Renk", "color", "#E53935"),
             _opt("layer", "Katman", "select", "front", choices=[
                 {"value": "front", "label": "Ön plan"},
                 {"value": "back", "label": "Arka plan"}]),
             RANGES_OPT,
         ]),
    Tool("page-numbers", "Sayfa Numarala", "Sayfa numarası veya Bates damgası ekleyin.",
         "security", "hash", "blue", security.page_numbers, PDF,
         action_label="Numaralandır",
         options=[
             _opt("format", "Biçim", "select", "{n}", choices=[
                 {"value": "{n}", "label": "1, 2, 3"},
                 {"value": "{n} / {total}", "label": "1 / 24"},
                 {"value": "Sayfa {n}", "label": "Sayfa 1"},
                 {"value": "{bates}", "label": "Bates damgası"}]),
             _opt("bates_prefix", "Bates ön eki", "text", "", show_if={"format": "{bates}"}),
             _opt("bates_digits", "Bates basamak sayısı", "number", 6, min=3, max=10,
                  show_if={"format": "{bates}"}),
             _opt("start", "Başlangıç değeri", "number", 1, min=0),
             _opt("position", "Konum", "select", "bottom-center", choices=[
                 {"value": "bottom-center", "label": "Alt orta"},
                 {"value": "bottom-right", "label": "Alt sağ"},
                 {"value": "bottom-left", "label": "Alt sol"},
                 {"value": "top-center", "label": "Üst orta"},
                 {"value": "top-right", "label": "Üst sağ"},
                 {"value": "top-left", "label": "Üst sol"}]),
             _opt("fontsize", "Yazı boyutu", "number", 10, min=6, max=36),
             RANGES_OPT,
         ]),

    # ---------- OCR / AKILLI ----------
    Tool("ocr", "OCR — Aranabilir PDF", "Taranmış belgelere görünmez metin katmanı ekleyin.",
         "smart", "scan", "purple", ocr.searchable_pdf, PDF,
         action_label="OCR Uygula", quick=True,
         options=[
             _opt("language", "Dil", "select", "tur+eng", choices=[
                 {"value": "tur+eng", "label": "Türkçe + İngilizce"},
                 {"value": "tur", "label": "Türkçe"},
                 {"value": "eng", "label": "İngilizce"},
                 {"value": "deu", "label": "Almanca"},
                 {"value": "fra", "label": "Fransızca"},
                 {"value": "ara", "label": "Arapça"}]),
             _opt("dpi", "Tarama çözünürlüğü", "select", 300, choices=[
                 {"value": 200, "label": "200 DPI (hızlı)"},
                 {"value": 300, "label": "300 DPI (önerilen)"},
                 {"value": 400, "label": "400 DPI (hassas)"}]),
             _opt("auto_rotate", "Otomatik yön düzeltme", "checkbox", True),
             _opt("force", "Metin katmanı olsa da yeniden OCR yap", "checkbox", False),
             RANGES_OPT,
         ]),
    Tool("compare", "PDF Karşılaştır", "İki belge arasındaki görsel ve metin farklarını raporlayın.",
         "smart", "compare", "amber", smart.compare, PDF, multiple=True, min_files=2,
         action_label="Karşılaştır"),
    Tool("metadata", "Metadata Düzenle", "Başlık, yazar gibi meta verileri görüntüleyin ve düzenleyin.",
         "smart", "info", "blue", smart.edit_metadata, PDF,
         action_label="Kaydet", custom_ui="metadata",
         options=[
             _opt("title", "Başlık", "text", ""),
             _opt("author", "Yazar", "text", ""),
             _opt("subject", "Konu", "text", ""),
             _opt("keywords", "Anahtar kelimeler", "text", ""),
         ]),
    Tool("metadata-clean", "Metadata Temizle", "Tüm meta verileri ve belge geçmişini kalıcı silin.",
         "smart", "eraser", "dark", smart.edit_metadata, PDF, multiple=False,
         action_label="Tümünü Temizle",
         options=[_opt("clean_all", "", "hidden", True)]),
]

CATEGORIES = [
    {"id": "pages", "title": "Sayfa Yönetimi"},
    {"id": "from-pdf", "title": "PDF'ten Dönüştür"},
    {"id": "to-pdf", "title": "PDF'e Dönüştür"},
    {"id": "optimize", "title": "Optimizasyon & Onarım"},
    {"id": "security", "title": "Güvenlik & İmza"},
    {"id": "smart", "title": "OCR & Akıllı Araçlar"},
]

TOOL_MAP: dict[str, Tool] = {t.id: t for t in TOOLS}


def get_tool(tool_id: str) -> Tool | None:
    return TOOL_MAP.get(tool_id)
