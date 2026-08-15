# PDF MASTER PRO — TAM TASARIM DOKÜMANI
## Modern / Açık Tasarım Dili + Dark Mode + Responsive Desktop UI

> Bu doküman, PDF Master Pro benzeri %100 yerel çalışan masaüstü PDF araç uygulamasının **görsel tasarım sistemi, UI/UX kuralları, component dili, responsive davranışı, light/dark theme sistemi ve ekran mimarisini** tanımlar.
>
> Kaynak şartnameye göre uygulama %100 yerel/offline çalışmalı, dosyaları harici sunuculara göndermemeli, dosya boyutu ve işlem kotası uygulamamalı, toplu işlem ve arka plan worker yapısını desteklemelidir. Büyük belgelerde lazy loading / streaming / disk cache yaklaşımı kullanılmalıdır. fileciteturn0file0L7-L25

---

# 1. TASARIM VİZYONU

## 1.1 Ana fikir

Uygulamanın temel UX yaklaşımı:

**“PDF ile ne yapmak istiyorsun?”**

Kullanıcı uygulamayı açtığında teknik detaylarla karşılaşmamalıdır.

İlk ekranda:

- En sık kullanılan PDF araçları
- Dosya ekleme
- Son kullanılan dosyalar
- Arama
- Offline / Privacy durumu

görünmelidir.

## 1.2 Tasarım karakteri

Arayüz:

- Modern
- Minimal
- Profesyonel
- Ferah
- Hızlı
- Güvenilir
- Teknik ama karmaşık olmayan
- Desktop uygulaması hissi veren
- Privacy-first

olmalıdır.

## 1.3 Görsel yaklaşım

Ana görsel referans:

**Modern / Açık tasarım**

Bu tasarımın temel özellikleri:

- Açık gri uygulama arka planı
- Beyaz surface/card
- İnce border
- Hafif shadow
- Kırmızı marka rengi
- Renkli ama küçük tool ikonları
- Sol sidebar
- Üst search bar
- Grid tabanlı hızlı araçlar
- Son kullanılan dosyalar
- Büyük drag & drop alanı

---

# 2. TASARIM SİSTEMİ MİMARİSİ

Tasarım sistemi şu katmanlardan oluşmalıdır:

```text
Design Tokens
    ↓
Foundation
    ↓
Components
    ↓
Patterns
    ↓
Pages
    ↓
Responsive Layout
    ↓
Light / Dark Theme
```

Component'ler renkleri ve ölçüleri doğrudan hard-code etmemelidir.

Yanlış:

```css
background: #ffffff;
```

Doğru:

```css
background: var(--bg-surface);
```

---

# 3. COLOR TOKENS

## 3.1 Light Mode

```css
:root {
  --bg-app: #F7F8FA;
  --bg-surface: #FFFFFF;
  --bg-subtle: #F1F3F5;
  --bg-hover: #F8F9FA;
  --bg-active: #FDECEC;

  --border: #E5E7EB;
  --border-hover: #D1D5DB;
  --border-focus: #E53935;

  --text-primary: #17181A;
  --text-secondary: #667085;
  --text-muted: #98A2B3;
  --text-disabled: #C4C9D0;

  --brand: #E53935;
  --brand-hover: #C62828;
  --brand-soft: #FDECEC;

  --success: #16A34A;
  --success-soft: #ECFDF3;

  --warning: #F59E0B;
  --warning-soft: #FFFAEB;

  --danger: #DC2626;
  --danger-soft: #FEF2F2;

  --info: #2563EB;
  --info-soft: #EFF6FF;
}
```

## 3.2 Dark Mode

```css
[data-theme="dark"] {
  --bg-app: #15171A;
  --bg-surface: #1D2024;
  --bg-subtle: #25292E;
  --bg-hover: #282D33;
  --bg-active: #392124;

  --border: #30353B;
  --border-hover: #424850;
  --border-focus: #FF4B47;

  --text-primary: #F5F7FA;
  --text-secondary: #A8B0BB;
  --text-muted: #737C87;
  --text-disabled: #4B525B;

  --brand: #FF4B47;
  --brand-hover: #FF625E;
  --brand-soft: #392124;

  --success: #34D399;
  --success-soft: #123326;

  --warning: #FBBF24;
  --warning-soft: #352C16;

  --danger: #F87171;
  --danger-soft: #351A1A;

  --info: #60A5FA;
  --info-soft: #17283F;
}
```

---

# 4. COLOR KULLANIM KURALLARI

Marka kırmızısı ekranın tamamında kullanılmamalıdır.

Kırmızı:

- Primary CTA
- Aktif sidebar
- Ana tool icon
- Progress
- Important action
- Focus state

için kullanılmalıdır.

Ana yüzeyler:

```text
App Background
    ↓
Surface
    ↓
Card
    ↓
Component
```

şeklinde çok hafif ton farklarıyla ayrılmalıdır.

---

# 5. TYPOGRAPHY

Önerilen font:

```text
Inter
```

Fallback:

```css
font-family:
  Inter,
  ui-sans-serif,
  system-ui,
  -apple-system,
  BlinkMacSystemFont,
  "Segoe UI",
  sans-serif;
```

## Type Scale

```text
Display       28px / 700
H1            24px / 700
H2            20px / 650
H3            16px / 600
Body          14px / 400
Body Medium   14px / 500
Small         12px / 400
Caption       11px / 500
```

Ana sayfa başlığı:

```text
24–28px
```

Mobile:

```text
20–24px
```

---

# 6. SPACING SYSTEM

8 px tabanlı sistem:

```text
4px   xs
8px   sm
12px  md
16px  lg
20px  xl
24px  2xl
32px  3xl
40px  4xl
48px  5xl
64px  6xl
```

Öneriler:

```text
Card padding:       16–24px
Section spacing:    24–32px
Form spacing:       12–16px
Sidebar item:       36–40px
Button height:      36–44px
Input height:       40–44px
```

---

# 7. BORDER RADIUS

```text
Button          8px
Input           8px
Sidebar item    8px
Small card      10px
Tool card       12px
Large panel     14–16px
Modal           16px
Upload zone     14px
```

Aşırı yuvarlak / bubble UI kullanılmamalıdır.

---

# 8. SHADOW SYSTEM

## Light

```css
--shadow-sm:
  0 1px 2px rgba(16, 24, 40, 0.04);

--shadow-md:
  0 4px 12px rgba(16, 24, 40, 0.05);

--shadow-lg:
  0 8px 24px rgba(16, 24, 40, 0.08);
```

## Dark

Dark mode'da shadow yerine:

- Border
- Surface contrast
- Background contrast

daha fazla kullanılmalıdır.

---

# 9. ICON SYSTEM

Tek bir icon family kullanılmalıdır.

Önerilen:

**Lucide Icons**

Boyutlar:

```text
Sidebar:       16–18px
Button:        16px
Tool icon:     20–24px
Empty state:   40–48px
```

Aynı ekranda farklı icon library kullanılmamalıdır.

---

# 10. DESKTOP APP SHELL

Ana layout:

```text
┌─────────────────────────────────────────────────────────────┐
│ SIDEBAR │ TOPBAR                                             │
│         ├────────────────────────────────────────────────────┤
│         │                                                    │
│         │ PAGE CONTENT                                       │
│         │                                                    │
│         │                                                    │
│         │                                                    │
└─────────┴────────────────────────────────────────────────────┘
```

---

# 11. SIDEBAR

Desktop genişliği:

```text
148–180px
```

Sidebar bölümleri:

```text
LOGO

Ana Sayfa
Tüm Araçlar
Birleştir
Ayır
Dönüştür
Sayfa Yönetimi
Güvenlik
OCR / Tarama
Toplu İşlemler
Sık Kullanılanlar

-----------------

Ayarlar
Hakkında
```

## Active State

Light:

```text
background: var(--brand-soft)
icon: var(--brand)
text: var(--text-primary)
```

Dark:

```text
background: var(--brand-soft)
icon: var(--brand)
text: var(--text-primary)
```

---

# 12. SIDEBAR RESPONSIVE DAVRANIŞ

## Wide Desktop

Tam sidebar:

```text
Logo + icon + text
```

## Medium Desktop

Collapsed sidebar:

```text
Icon only
```

## Tablet

Sidebar:

```text
Drawer
```

## Mobile

Sidebar:

```text
Hamburger → Drawer
```

---

# 13. TOPBAR

Topbar:

```text
┌─────────────────────────────────────────────────────────────┐
│ Search                │ Notification │ Help │ Window       │
└─────────────────────────────────────────────────────────────┘
```

Search:

```text
Araçlarda ara...
```

Search kullanıcıların şu ifadeleri yazmasına izin vermelidir:

```text
PDF birleştir
OCR
Word
Excel
Sıkıştır
Şifre
İmza
```

---

# 14. PRIMARY CTA

Ana CTA:

```text
[ Dosya Ekle ]
```

veya tool context içinde:

```text
[ PDF'leri Birleştir ]
```

Primary:

```css
background: var(--brand);
color: white;
border-radius: 8px;
height: 40px;
```

Hover:

```css
background: var(--brand-hover);
```

---

# 15. BUTTON SYSTEM

## Primary

```text
[ PDF'i Birleştir ]
```

## Secondary

```text
[ Dosya Ekle ]
```

## Ghost

```text
[ İptal ]
```

## Danger

```text
[ Sil ]
```

## Icon Button

```text
[ ⋮ ]
```

Icon-only button mutlaka tooltip ve accessibility label taşımalıdır.

---

# 16. INPUT

Default:

```text
┌─────────────────────────────┐
│ 🔎  Araçlarda ara...        │
└─────────────────────────────┘
```

Height:

```text
40px
```

Touch:

```text
44px
```

Focus:

```css
border-color: var(--brand);
box-shadow: 0 0 0 3px var(--brand-soft);
```

---

# 17. ANA SAYFA

Ana sayfa:

```text
┌──────────────────────────────────────────────────────────────┐
│                                                              │
│ Tüm PDF araçlarınız. %100 Yerel. Limitsiz.                  │
│ Hiçbir dosyanız sunuculara yüklenmez.                        │
│                                                              │
│ Hızlı Araçlar                                                │
│                                                              │
│ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐         │
│ │ Birleştir│ │ PDF Ayır │ │ PDF Word │ │ PDF Excel│         │
│ └──────────┘ └──────────┘ └──────────┘ └──────────┘         │
│                                                              │
│ ┌───────────────────────────────┐ ┌────────────────────────┐ │
│ │ Son Kullanılanlar             │ │ Dosya Ekle             │ │
│ │                               │ │                        │ │
│ │ Report.pdf                    │ │   ↓ Dosyaları buraya  │ │
│ │ Invoice.pdf                   │ │     sürükleyin         │ │
│ │ Contract.pdf                  │ │                        │ │
│ └───────────────────────────────┘ └────────────────────────┘ │
└──────────────────────────────────────────────────────────────┘
```

---

# 18. HERO

Başlık:

```text
Tüm PDF araçlarınız. %100 Yerel. Limitsiz.
```

Açıklama:

```text
Hiçbir dosyanız sunuculara yüklenmez.
Tüm işlemler bilgisayarınızda gerçekleşir.
```

Hero çok yüksek olmamalıdır.

Öneri:

```text
80–120px
```

---

# 19. QUICK TOOLS

8 temel hızlı araç:

```text
PDF Birleştir
PDF Ayır
PDF → Word
PDF → Excel
PDF → Görsel
Word → PDF
Sıkıştır PDF
OCR
```

Grid:

```text
Desktop: 4 columns
Tablet:  2–3 columns
Mobile:  1 column
```

---

# 20. TOOL CARD

```text
┌──────────────────────────────┐
│ [ PDF ICON ]                 │
│                              │
│ PDF Birleştir                │
│ Birden fazla PDF dosyasını   │
│ tek bir dosyada birleştir.   │
└──────────────────────────────┘
```

## Card

```text
background: var(--bg-surface)
border: 1px solid var(--border)
radius: 12px
padding: 16px
```

## Hover

```text
transform: translateY(-1px)
shadow: var(--shadow-lg)
border: var(--border-hover)
```

Transition:

```css
transition:
  transform 160ms ease,
  box-shadow 160ms ease,
  border-color 160ms ease;
```

---

# 21. TOOL ICON COLORS

Tool iconları küçük renk varyasyonlarına sahip olabilir.

Örnek:

```text
Merge      Red
Split      Orange
Word       Blue
Excel      Green
Image      Cyan
OCR        Purple
Security   Dark/Red
Compress   Orange
```

Bu renkler yalnızca ikon/container seviyesinde kullanılmalıdır.

---

# 22. TÜM ARAÇLAR EKRANI

Kategorik yapı:

```text
Tüm Araçlar

SAYFA YÖNETİMİ
────────────────────────────────────────────

Birleştir
Ayır
Düzenle
Döndür
Kırp
Sayfa Ayıkla
Sayfa Numarala
Boş Sayfa Ekle


PDF'DEN DÖNÜŞTÜR
────────────────────────────────────────────

PDF → Word
PDF → Excel
PDF → PowerPoint
PDF → Görsel
PDF → Metin
PDF → HTML
PDF → EPUB


PDF'E DÖNÜŞTÜR
────────────────────────────────────────────

Word → PDF
Excel → PDF
PPT → PDF
Görsel → PDF
HTML → PDF
TXT → PDF


GÜVENLİK
────────────────────────────────────────────

Şifre Koru
Şifre Kaldır
İmza Ekle
İmza Doğrula
Filigran Ekle
Filigran Kaldır
Yetkilendirme


OCR / AKILLI
────────────────────────────────────────────

OCR
PDF Karşılaştır
Metadata Düzenle
Metadata Temizle
```

Bu kategori yapısı kaynak şartnamedeki özellik gruplarına dayanır. fileciteturn0file0L31-L40 fileciteturn0file0L44-L70 fileciteturn0file0L74-L103

---

# 23. TOOL WORKSPACE

Tüm PDF işlemleri ortak bir workspace kullanmalıdır.

```text
Tool Header
    ↓
Upload
    ↓
File Queue
    ↓
Options
    ↓
Primary Action
    ↓
Processing
    ↓
Result
```

Bu sayede 30 farklı araç için 30 farklı UI sistemi oluşmaz.

---

# 24. TOOL HEADER

```text
← Geri

PDF Birleştir

Birden fazla PDF dosyasını
tek bir belgede birleştirin.
```

Sağ tarafta:

```text
Help / Settings
```

olabilir.

---

# 25. UPLOAD ZONE

```text
┌──────────────────────────────────────────────┐
│                                              │
│                  [ PDF ]                     │
│                                              │
│          Dosyaları buraya sürükleyin         │
│                                              │
│                    veya                      │
│                                              │
│                [ Dosya Seç ]                 │
│                                              │
│        PDF, DOCX, XLSX, JPG...               │
│                                              │
└──────────────────────────────────────────────┘
```

Normal:

```text
border: var(--border)
background: var(--bg-surface)
```

Hover:

```text
border: var(--brand)
background: var(--brand-soft)
```

---

# 26. FILE QUEUE

```text
┌────────────────────────────────────────────────────┐
│ Dosyalar                              3 dosya      │
├────────────────────────────────────────────────────┤
│ PDF  Proje.pdf        24.6 MB       ↑ ↓ ⋮          │
│ PDF  Rapor.pdf         5.1 MB       ↑ ↓ ⋮          │
│ PDF  Ekler.pdf         8.7 MB       ↑ ↓ ⋮          │
└────────────────────────────────────────────────────┘
```

Drag & drop reorder desteklenmelidir.

---

# 27. PDF THUMBNAIL

Thumbnail:

```text
width: 80–120px
radius: 8px
border: 1px
```

Özellikle:

- Merge
- Split
- Organize
- Rotate
- Crop
- Extract
- Compare

ekranlarında thumbnail kullanılmalıdır.

---

# 28. PAGE ORGANIZER

```text
┌─────────────────────────────────────────────────────────┐
│ Sayfalar                                                 │
│                                                         │
│ [01] [02] [03] [04] [05] [06]                           │
│                                                         │
│ [07] [08] [09] [10] [11] [12]                           │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

Her thumbnail:

```text
Page number
Selection state
Delete
Rotate
Drag handle
```

---

# 29. PROCESSING UI

Uygulama büyük dosyalarda UI'ı dondurmamalıdır.

Kaynak şartname worker threads/subprocess, progress, cancel ve pause mekanizmalarını zorunlu tutmaktadır. fileciteturn0file0L19-L25

UI:

```text
PDF işleniyor

████████████████░░░░░░░ 72%

3 / 5 dosya işlendi

[ Duraklat ]     [ İptal ]
```

---

# 30. BATCH PROCESSING

```text
Toplu İşlem

✓ Report.pdf
✓ Invoice.pdf
◉ Contract.pdf       72%
○ Archive.pdf
○ Notes.pdf
```

Status:

```text
✓ Completed
◉ Processing
○ Waiting
✕ Failed
```

---

# 31. RESULT STATE

```text
✓ İşlem tamamlandı

Proje_Sunumu_Birlesik.pdf

24.8 MB

[ Dosyayı Aç ]
[ Klasörde Göster ]
[ Tekrar İşle ]
```

Ana CTA:

```text
Dosyayı Aç
```

---

# 32. RECENT FILES

Tablo:

```text
Dosya             İşlem          Boyut       Son Kullanım
────────────────────────────────────────────────────────
Proje.pdf         Birleştir      24.6 MB     2 dk önce
Report.pdf        PDF → Word      5.1 MB     1 saat önce
Finance.pdf       PDF → Excel     2.8 MB     Dün
Scan.pdf          OCR             12.3 MB     Dün
```

Mobile'da tablo card/list haline dönüşür.

---

# 33. OFFLINE STATUS

Uygulamanın privacy avantajı görünür olmalıdır.

```text
● Yerel çalışıyor

Dosyalarınız bilgisayarınızdan çıkmaz.
```

Bu mesaj küçük ve sakin bir UI elementi olmalıdır.

Kaynak şartname uygulamanın %100 yerel/offline ve dış sunuculara veri göndermeyen yapı olmasını temel ilke olarak tanımlamaktadır. fileciteturn0file0L7-L17

---

# 34. EMPTY STATE

```text
              [ PDF ICON ]

            Henüz dosya yok

     Dosyalarınızı buraya sürükleyin
     veya bilgisayarınızdan seçin.

              [ Dosya Seç ]
```

Tek ana CTA.

---

# 35. ERROR STATE

Kötü:

```text
QPDF exit code 3
```

İyi:

```text
PDF işlenemedi.

Dosya bozuk veya erişim izni bulunmuyor.

[ Tekrar Dene ] [ Farklı Dosya Seç ]
```

Teknik detay:

```text
Teknik ayrıntılar ▾
```

Kaynak şartnameye göre hatalı/bozuk sayfalarda uygulamanın tamamen çökmesi yerine mümkün olan sayfaların işlenmesi ve raporlanması gerekir. fileciteturn0file0L120-L128

---

# 36. MODAL

Modal:

```text
┌──────────────────────────────────────────────┐
│ PDF'i Şifrele                         ×      │
├──────────────────────────────────────────────┤
│                                              │
│ Şifre                                        │
│ [ ••••••••••• ]                              │
│                                              │
│ Şifreleme                                    │
│ [ AES-256 ▼ ]                                │
│                                              │
│                                              │
│              [ İptal ] [ PDF'i Koru ]        │
└──────────────────────────────────────────────┘
```

Modal:

```text
max-width: 480–560px
radius: 16px
```

---

# 37. DRAWER

Tablet/mobile'da:

```text
┌──────────────────────────────┐
│ Tool Options            ×    │
├──────────────────────────────┤
│                              │
│ DPI                          │
│ [ 300 ▼ ]                    │
│                              │
│ Quality                      │
│ [ High ▼ ]                   │
│                              │
│ [ Uygula ]                   │
└──────────────────────────────┘
```

---

# 38. TOAST

Başarılı:

```text
✓ PDF başarıyla kaydedildi.
```

Hata:

```text
✕ PDF işlenemedi.
```

Info:

```text
Dosya işleme kuyruğuna eklendi.
```

Toast:

```text
bottom-right
```

Mobile:

```text
bottom-center
```

---

# 39. SETTINGS

## Genel

```text
Dil
Tema
Açılış ekranı
Varsayılan çıktı klasörü
```

## PDF

```text
Varsayılan sayfa boyutu
DPI
Görüntü kalitesi
Thumbnail cache
```

## OCR

```text
OCR dili
OCR motoru
Otomatik yön düzeltme
```

## Gizlilik

```text
Temporary files
Metadata temizleme
Local processing
```

## Sistem

```text
Worker sayısı
GPU acceleration
Cache boyutu
```

---

# 40. THEME SYSTEM

Tema seçenekleri:

```text
Light
Dark
System
```

Önerilen default:

```text
System
```

CSS:

```css
:root {
  --bg-app: #F7F8FA;
  --bg-surface: #FFFFFF;
  --text-primary: #17181A;
}

[data-theme="dark"] {
  --bg-app: #15171A;
  --bg-surface: #1D2024;
  --text-primary: #F5F7FA;
}
```

Component'ler yalnızca semantic token kullanmalıdır.

---

# 41. RESPONSIVE DESIGN

Responsive yaklaşım:

**Mobile-first değil, desktop-first uygulama + responsive adaptation**

çünkü ürün öncelikli olarak bilgisayarda kullanılacak bir PDF masaüstü uygulamasıdır.

---

# 42. BREAKPOINTS

```css
--mobile: 640px;
--tablet: 768px;
--desktop: 1024px;
--wide: 1440px;
```

---

# 43. DESKTOP ≥ 1440

```text
Sidebar: 180px
Content max-width: 1400px
Tool grid: 4 columns
Large whitespace
Full recent files table
```

---

# 44. DESKTOP 1024–1439

```text
Sidebar: 160px
Tool grid: 3–4 columns
Reduced page padding
```

---

# 45. TABLET 768–1023

```text
Sidebar: collapsed
Tool grid: 2 columns
Search narrower
Secondary actions icon-only
```

---

# 46. MOBILE < 768

```text
Sidebar → Drawer
Tool grid → 1 column
Table → List/Card
Upload → Full width
Primary buttons → Full width where necessary
Modal → Full-screen / bottom sheet
```

---

# 47. MOBILE ANA SAYFA

```text
┌───────────────────────────┐
│ ☰ PDF Master Pro      +  │
├───────────────────────────┤
│                           │
│ Tüm PDF araçlarınız       │
│ %100 Yerel. Limitsiz.     │
│                           │
│ [ 🔎 Araçlarda ara... ]   │
│                           │
│ Hızlı Araçlar             │
│                           │
│ ┌───────────────────────┐ │
│ │ 🔴 PDF Birleştir      │ │
│ └───────────────────────┘ │
│                           │
│ ┌───────────────────────┐ │
│ │ 🟠 PDF Ayır           │ │
│ └───────────────────────┘ │
│                           │
│ Son Kullanılanlar         │
│                           │
├───────────────────────────┤
│ Ana Sayfa Araçlar Ayarlar │
└───────────────────────────┘
```

---

# 48. TOOL GRID RESPONSIVE CSS

```css
.tool-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

@media (max-width: 1200px) {
  .tool-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 900px) {
  .tool-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 640px) {
  .tool-grid {
    grid-template-columns: 1fr;
  }
}
```

---

# 49. ACCESSIBILITY

Minimum:

```text
WCAG AA contrast
Keyboard navigation
Visible focus
ARIA labels
Screen reader friendly
Reduced motion
```

Renk tek başına anlam taşımamalıdır.

Yanlış:

```text
Sadece kırmızı border = hata
```

Doğru:

```text
✕ Hata
PDF açılamadı.
```

---

# 50. FOCUS SYSTEM

```css
:focus-visible {
  outline: none;
  box-shadow:
    0 0 0 3px var(--brand-soft);
}
```

---

# 51. ANIMATION

Önerilen:

```text
Hover:             120–160ms
Dropdown:          150–180ms
Modal:             180–220ms
Drawer:            220–280ms
Page transition:   150–200ms
```

Animasyonlar dekoratif değil, interaction feedback amacıyla kullanılmalıdır.

`prefers-reduced-motion` desteklenmelidir.

---

# 52. PDF THUMBNAIL PERFORMANCE

Büyük PDF'lerde tüm sayfalar aynı anda render edilmemelidir.

UI tarafında:

```text
Lazy loading
Virtualized grid/list
Thumbnail cache
Progressive rendering
```

kullanılmalıdır.

Kaynak şartname 500 MB+ veya binlerce sayfalık taranmış dokümanlarda lazy loading, streaming ve disk cache yaklaşımını belirtmektedir. fileciteturn0file0L19-L25

---

# 53. FILE DRAG & DROP

Global drag state:

```text
User drags file
        ↓
App detects drag
        ↓
Upload zone highlighted
        ↓
User drops file
        ↓
File validation
        ↓
Queue
```

Global overlay:

```text
┌──────────────────────────────────────────┐
│                                          │
│        PDF dosyalarınızı bırakın         │
│                                          │
└──────────────────────────────────────────┘
```

---

# 54. FILE STATUS

Her dosya şu state'lerden birine sahip olabilir:

```text
idle
queued
processing
paused
completed
failed
cancelled
```

UI karşılıkları:

```text
idle       → normal
queued     → waiting
processing → progress
paused     → pause icon
completed  → green check
failed     → red error
cancelled  → muted
```

---

# 55. GLOBAL SEARCH

Search sonuçları kategorili olmalıdır:

```text
Ara: "word"

PDF → Word
Word → PDF

Araçlar
PDF → Word
Word → PDF

Son Kullanılanlar
Report.pdf
```

Keyboard:

```text
Ctrl + K
```

search açabilir.

---

# 56. KEYBOARD SHORTCUTS

Önerilen:

```text
Ctrl + K        Search
Ctrl + O        File Open
Ctrl + S        Save
Ctrl + Z        Undo
Ctrl + Shift+Z  Redo
Ctrl + W        Close document
Delete          Remove selected page/file
Space           Preview
Esc             Close modal
```

---

# 57. CONTEXT MENU

PDF sayfasında:

```text
Sayfayı Döndür
Sayfayı Kopyala
Sayfayı Ayıkla
Sayfayı Sil
Sayfayı Taşı
```

Dosyada:

```text
Aç
Klasörde Göster
Yeniden Adlandır
Sil
Favorilere Ekle
```

---

# 58. FAVORITES

Sık kullanılan araçlar:

```text
★ PDF Birleştir
★ PDF → Word
★ OCR
★ PDF Sıkıştır
```

Sidebar:

```text
Sık Kullanılanlar
```

---

# 59. NOTIFICATION SYSTEM

Bildirimler:

```text
İşlem tamamlandı
OCR tamamlandı
Dosya oluşturuldu
Toplu işlem tamamlandı
Bir dosya işlenemedi
```

Notification icon:

```text
🔔
```

Badge:

```text
1
```

---

# 60. WINDOW STATES

Desktop uygulama:

```text
Normal
Maximized
Minimized
Fullscreen
```

Ana içerik responsive şekilde yeniden hesaplanmalıdır.

Window küçüldüğünde:

```text
Sidebar collapse
Tool grid reduction
Padding reduction
```

---

# 61. PERFORMANCE-FIRST UI

UI hiçbir zaman PDF işlemini beklememelidir.

```text
UI Thread
   │
   ├── Render
   ├── Interaction
   └── State

Worker
   │
   ├── PDF processing
   ├── OCR
   ├── Conversion
   ├── Compression
   └── Export
```

Kaynak şartname işlemlerin arka planda worker thread/subprocess ile yürütülmesini ve UI'ın büyük belgelerde donmamasını şart koşmaktadır. fileciteturn0file0L19-L25

---

# 62. PRIVACY-FIRST UI

Privacy uygulamanın ürün kimliğinin parçasıdır.

Kullanıcıya:

```text
%100 Yerel
```

ve

```text
Dosyalarınız bilgisayarınızdan çıkmaz.
```

mesajları uygun yerlerde gösterilebilir.

Ancak kullanıcıyı sürekli bilgilendiren banner'lar kullanılmamalıdır.

---

# 63. DESIGN PRINCIPLE — NO VISUAL NOISE

Kaçınılması gerekenler:

```text
❌ Büyük gradientler
❌ Aşırı shadow
❌ Çok fazla renk
❌ Her yerde kırmızı
❌ Dev iconlar
❌ Gereksiz animasyon
❌ Aşırı rounded UI
❌ 20 farklı font size
❌ Her işlemde popup
```

Tercih:

```text
✓ White space
✓ Clear hierarchy
✓ Small icons
✓ Subtle borders
✓ One primary accent
✓ Predictable interaction
✓ Consistent spacing
```

---

# 64. DESIGN PRINCIPLE — CONSISTENCY

Aynı davranış her yerde aynı görünmelidir.

Örneğin:

```text
Dosya ekle
```

her tool'da aynı component.

```text
Primary action
```

her tool'da aynı button.

```text
Processing
```

her tool'da aynı progress component.

```text
Result
```

her tool'da aynı result pattern.

---

# 65. COMPONENT ARCHITECTURE

Önerilen component ağacı:

```text
AppShell
│
├── Sidebar
│   ├── Logo
│   ├── NavItem
│   └── SidebarFooter
│
├── Topbar
│   ├── Search
│   ├── Notification
│   └── WindowControls
│
└── Main
    ├── PageHeader
    ├── ToolGrid
    │   └── ToolCard
    │
    ├── RecentFiles
    │   └── FileRow
    │
    └── UploadZone
```

Tool Workspace:

```text
ToolWorkspace
├── ToolHeader
├── UploadZone
├── FileQueue
│   └── FileRow
├── OptionsPanel
├── ActionBar
├── ProcessingState
└── ResultState
```

---

# 66. DESIGN TOKENS FULL CSS

```css
:root {
  --bg-app: #F7F8FA;
  --bg-surface: #FFFFFF;
  --bg-subtle: #F1F3F5;
  --bg-hover: #F8F9FA;
  --bg-active: #FDECEC;

  --border: #E5E7EB;
  --border-hover: #D1D5DB;
  --border-focus: #E53935;

  --text-primary: #17181A;
  --text-secondary: #667085;
  --text-muted: #98A2B3;

  --brand: #E53935;
  --brand-hover: #C62828;
  --brand-soft: #FDECEC;

  --success: #16A34A;
  --warning: #F59E0B;
  --danger: #DC2626;
  --info: #2563EB;

  --radius-sm: 8px;
  --radius-md: 12px;
  --radius-lg: 16px;

  --space-1: 4px;
  --space-2: 8px;
  --space-3: 12px;
  --space-4: 16px;
  --space-5: 20px;
  --space-6: 24px;
  --space-8: 32px;
  --space-10: 40px;
  --space-12: 48px;

  --shadow-sm:
    0 1px 2px rgba(16, 24, 40, 0.04);

  --shadow-md:
    0 4px 12px rgba(16, 24, 40, 0.05);

  --shadow-lg:
    0 8px 24px rgba(16, 24, 40, 0.08);
}

[data-theme="dark"] {
  --bg-app: #15171A;
  --bg-surface: #1D2024;
  --bg-subtle: #25292E;
  --bg-hover: #282D33;
  --bg-active: #392124;

  --border: #30353B;
  --border-hover: #424850;
  --border-focus: #FF4B47;

  --text-primary: #F5F7FA;
  --text-secondary: #A8B0BB;
  --text-muted: #737C87;

  --brand: #FF4B47;
  --brand-hover: #FF625E;
  --brand-soft: #392124;

  --success: #34D399;
  --warning: #FBBF24;
  --danger: #F87171;
  --info: #60A5FA;
}
```

---

# 67. RESPONSIVE CSS

```css
.page {
  width: 100%;
  max-width: 1440px;
  margin-inline: auto;
  padding: 24px 32px;
}

@media (max-width: 1024px) {
  .page {
    padding: 24px;
  }
}

@media (max-width: 768px) {
  .page {
    padding: 20px 16px;
  }
}

@media (max-width: 640px) {
  .page {
    padding: 16px;
  }
}
```

---

# 68. TOOL GRID CSS

```css
.tool-grid {
  display: grid;
  grid-template-columns:
    repeat(4, minmax(0, 1fr));
  gap: 12px;
}

@media (max-width: 1200px) {
  .tool-grid {
    grid-template-columns:
      repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 900px) {
  .tool-grid {
    grid-template-columns:
      repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 640px) {
  .tool-grid {
    grid-template-columns: 1fr;
  }
}
```

---

# 69. MOBILE NAVIGATION

Mobile navigation:

```text
Bottom navigation

┌─────────────────────────────┐
│                             │
│                             │
├─────────────────────────────┤
│ Home │ Tools │ Recent │ More│
└─────────────────────────────┘
```

Alternatif:

```text
Hamburger + Drawer
```

Masaüstü uygulaması için drawer yaklaşımı daha sade tutulabilir.

---

# 70. RESPONSIVE TABLE

Desktop:

```text
Table
```

Tablet:

```text
Condensed table
```

Mobile:

```text
Card list
```

Örnek mobile:

```text
┌─────────────────────────────┐
│ 📄 Report.pdf               │
│ PDF → Word                  │
│ 5.1 MB                      │
│ 1 saat önce          ✓      │
└─────────────────────────────┘
```

---

# 71. ACCESSIBILITY CHECKLIST

```text
Keyboard navigation
Focus states
ARIA labels
Semantic HTML
WCAG AA contrast
Reduced motion
Screen reader support
Tooltip for icon-only controls
Non-color error states
44px touch target
```

---

# 72. UX CHECKLIST

Her yeni tool tasarlanırken:

```text
[ ] Tool title var mı?
[ ] Açıklama anlaşılır mı?
[ ] Dosya ekleme kolay mı?
[ ] Drag & drop çalışıyor mu?
[ ] Dosya listesi var mı?
[ ] Options anlaşılır mı?
[ ] Primary action belirgin mi?
[ ] Progress gösteriliyor mu?
[ ] Pause var mı?
[ ] Cancel var mı?
[ ] Error state var mı?
[ ] Result state var mı?
[ ] Dark mode doğru mu?
[ ] Mobile layout doğru mu?
[ ] Keyboard navigation var mı?
```

---

# 73. EKRAN LİSTESİ

İlk sürümde tasarlanacak ekranlar:

```text
01 — Splash / Startup
02 — Ana Sayfa
03 — Tüm Araçlar
04 — PDF Birleştir
05 — PDF Ayır
06 — PDF Organize
07 — PDF Döndür
08 — PDF Kırp
09 — PDF Sayfa Ayıkla
10 — PDF → Word
11 — PDF → Excel
12 — PDF → PowerPoint
13 — PDF → Image
14 — PDF → Text
15 — Word → PDF
16 — Excel → PDF
17 — PPT → PDF
18 — Image → PDF
19 — PDF Sıkıştır
20 — PDF/A
21 — PDF Repair
22 — PDF Protect
23 — PDF Unlock
24 — PDF Redact
25 — PDF Sign
26 — Watermark
27 — Page Number
28 — OCR
29 — PDF Compare
30 — Metadata
31 — Batch Processing
32 — Processing Queue
33 — Result
34 — Favorites
35 — Recent Files
36 — Settings
37 — About
38 — Error / Recovery
```

Kaynak şartnamedeki ana özellik grupları; sayfa yönetimi, PDF dönüşümleri, optimizasyon/onarma, güvenlik, OCR ve akıllı işlemler şeklinde tanımlanmıştır. fileciteturn0file0L31-L40 fileciteturn0file0L44-L70 fileciteturn0file0L74-L103

---

# 74. İLK GELİŞTİRME SIRASI

Önerilen UI geliştirme sırası:

```text
1. Design Tokens
2. Theme System
3. AppShell
4. Sidebar
5. Topbar
6. Buttons
7. Inputs
8. ToolCard
9. UploadZone
10. FileList
11. ProcessingState
12. ResultState
13. Ana Sayfa
14. Tüm Araçlar
15. Tool Workspace
16. PDF Organize
17. Merge
18. Split
19. Convert
20. Security
21. OCR
22. Batch
23. Settings
```

---

# 75. DESIGN SYSTEM KURAL SETİ

## Kural 1

Her ekran aynı spacing sistemini kullanır.

## Kural 2

Her ekran semantic color token kullanır.

## Kural 3

Dark mode component bazında yeniden tasarlanmaz; theme token değiştirilir.

## Kural 4

Tool'lar aynı workspace pattern'ini kullanır.

## Kural 5

Responsive davranış sadece CSS küçültme değildir.

## Kural 6

Desktop'ta sidebar ana navigasyondur.

## Kural 7

Tablet'te sidebar collapse/drawer olur.

## Kural 8

Mobile'da tool grid tek kolona iner.

## Kural 9

Büyük PDF'lerde thumbnail rendering lazy olmalıdır.

## Kural 10

İşlem sırasında UI hiçbir zaman bloklanmamalıdır.

---

# 76. TASARIMIN SON GÖRSEL ÖZETİ

```text
PDF MASTER PRO

LIGHT
────────────────────────────────────────

Sidebar
    ↓
Light gray app background
    ↓
White cards
    ↓
Subtle border
    ↓
Red primary CTA
    ↓
Colored tool icons
    ↓
Clean typography
    ↓
Large whitespace


DARK
────────────────────────────────────────

Dark app background
    ↓
Dark gray surfaces
    ↓
Subtle borders
    ↓
Bright red CTA
    ↓
Light typography
    ↓
Reduced shadows


RESPONSIVE
────────────────────────────────────────

Desktop
Sidebar + 4 column grid

Tablet
Collapsed sidebar + 2 column grid

Mobile
Drawer + 1 column + card list
```

---

# 77. GELİŞTİRME İÇİN TASARIM KARARI

Bu doküman uygulamanın **source of truth** tasarım dokümanı olarak kullanılmalıdır.

Yeni bir ekran geliştirildiğinde önce şu sorular cevaplanmalıdır:

```text
1. Hangi mevcut component'leri kullanıyor?
2. Hangi design token'ları kullanıyor?
3. Light mode var mı?
4. Dark mode var mı?
5. Tablet davranışı ne?
6. Mobile davranışı ne?
7. Loading state ne?
8. Empty state ne?
9. Error state ne?
10. Success state ne?
11. Keyboard erişimi nasıl?
12. Büyük dosyalarda performans davranışı nasıl?
```

Yeni bir component yalnızca mevcut component'ler ihtiyacı karşılamıyorsa oluşturulmalıdır.

---

# 78. TEMEL ÜRÜN FELSEFESİ

PDF Master Pro'nun arayüzü kullanıcıya şunu hissettirmelidir:

> **“Dosyan burada. İşlem burada. Sonuç burada.”**

Bulut tabanlı PDF servislerinden farklı olarak ürünün görsel dili:

```text
LOCAL
PRIVATE
FAST
UNLIMITED
PROFESSIONAL
```

hissini vermelidir.

Arayüzdeki her tasarım kararı bu beş temel değeri desteklemelidir.

---

# 79. KAYNAK ŞARTNAME İLE UYUM

Bu tasarım dokümanı, kullanıcının sağladığı yerel PDF araç seti şartnamesindeki şu temel ürün gereksinimleri esas alınarak hazırlanmıştır:

- %100 yerel/offline çalışma
- Harici sunuculara dosya aktarılmaması
- Limitsiz dosya ve batch processing yaklaşımı
- Worker/thread tabanlı arka plan işlemleri
- Progress / pause / cancel
- Büyük PDF'lerde lazy loading / streaming
- Sayfa yönetimi
- PDF ↔ Office / image / text dönüşümleri
- Compression / PDF-A / Repair
- Protect / Unlock / Redact / Sign / Watermark
- OCR / Compare / Metadata

fileciteturn0file0L7-L25
fileciteturn0file0L31-L40
fileciteturn0file0L44-L70
fileciteturn0file0L74-L103

---

# 80. ÖNERİLEN TEKNOLOJİYE UYARLAMA

Kaynak şartname modern masaüstü için Tauri + React/Vue + Tailwind + PDF.js yaklaşımını en önerilen seçenek olarak belirtmektedir. fileciteturn0file0L107-L116

Bu tasarım sistemi için önerilen UI stack:

```text
Desktop
    Tauri

Frontend
    React + TypeScript

Styling
    Tailwind CSS
    + CSS Variables

Icons
    Lucide

PDF Rendering
    PDF.js

Backend / Processing
    Python veya Rust

State
    Zustand / Context

Animations
    CSS transitions
    Framer Motion gerekiyorsa sınırlı kullanım
```

Ana prensip:

**UI sistemi PDF işlem motorundan bağımsız olmalıdır.**

---

# 81. FINAL DESIGN RULE

Bu uygulamanın bütün ekranlarında görsel tutarlılık, özellik sayısından daha önemlidir.

Bir tool için özel UI yapmak yerine:

```text
COMMON COMPONENTS
       ↓
COMMON PATTERNS
       ↓
TOOL-SPECIFIC OPTIONS
```

yaklaşımı kullanılmalıdır.

Böylece 30+ PDF aracının tamamı tek bir ürünün parçaları gibi görünür.

**PDF Master Pro = Tek tasarım dili + çok sayıda PDF aracı.**
