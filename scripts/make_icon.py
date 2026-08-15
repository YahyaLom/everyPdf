"""app.ico üretimi — logo.svg ile aynı tasarımı Pillow ile rasterize eder.

Kullanım:  python scripts/make_icon.py
Çıktı:     app/assets/app.ico  (16–256 px çok boyutlu Windows ikonu)
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "app" / "assets" / "app.ico"

BRAND = (229, 57, 53, 255)       # #E53935
BRAND_SOFT = (253, 236, 236, 255)  # #FDECEC
WHITE = (255, 255, 255, 255)


def draw_logo(size: int) -> Image.Image:
    # 4x süperörnekleme: küçük boyutlarda kenar yumuşatma için
    ss = 4
    n = size * ss
    s = n / 64
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, n - 1, n - 1], radius=14 * s, fill=BRAND)
    # belge gövdesi (sağ üst köşesi katlanmış)
    d.polygon(
        [(22 * s, 14 * s), (36 * s, 14 * s), (46 * s, 24 * s),
         (46 * s, 48 * s), (22 * s, 48 * s)],
        fill=WHITE,
    )
    d.polygon([(36 * s, 14 * s), (46 * s, 24 * s), (36 * s, 24 * s)], fill=BRAND_SOFT)
    # metin satırları
    for width, y in ((16, 31), (16, 36.5), (11, 42)):
        d.rounded_rectangle(
            [27 * s, y * s, (27 + width) * s, (y + 2.6) * s],
            radius=1.3 * s, fill=BRAND,
        )
    return img.resize((size, size), Image.LANCZOS)


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    sizes = [16, 24, 32, 48, 64, 128, 256]
    base = draw_logo(256)
    base.save(OUT, format="ICO", sizes=[(x, x) for x in sizes])
    print(f"OK: {OUT} ({OUT.stat().st_size} bayt, {len(sizes)} boyut)")


if __name__ == "__main__":
    main()
