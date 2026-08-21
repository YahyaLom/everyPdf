"""Önizleme motoru — PDF sayfaları ve görseller için thumbnail üretir.

Şartname §1.4: lazy render + disk önbelleği. Tek giriş noktası
``render_thumbnail()``; dosya türüne göre PDF (PyMuPDF) veya görsel (Pillow)
işleyicisine yönlenir. Böylece arayüz, kuyruktaki her dosyayı adıyla değil
gerçek görüntüsüyle gösterebilir (PDF'lerde ilk sayfa = kapak).
"""
from __future__ import annotations

import hashlib
import io
import os
from pathlib import Path

import fitz

from ..errors import PdfToolError
from ..pdfio import open_pdf
from ..tempfiles import THUMB_CACHE_DIR, ensure_dirs

PDF_EXTS = {".pdf"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".tiff", ".tif", ".bmp", ".gif"}
PREVIEW_EXTS = sorted(PDF_EXTS | IMAGE_EXTS)

MIN_THUMB_WIDTH = 32
MAX_THUMB_WIDTH = 1600
MAX_ASPECT = 6  # çok uzun görsellerde önizleme yüksekliği sınırlanır


def is_previewable(path: str | Path) -> bool:
    """Bu dosya için thumbnail üretilebilir mi? (arayüz bu listeye göre karar verir)"""
    return Path(path).suffix.lower() in set(PREVIEW_EXTS)


def page_count(path: str, password: str = "") -> dict:
    """Sayfa/kare sayısı. PDF ve görsellerde aynı sözleşme ile döner."""
    if Path(path).suffix.lower() in IMAGE_EXTS:
        return _image_info(path)
    doc = open_pdf(path, password)
    try:
        return {"page_count": doc.page_count, "needs_password": False, "kind": "pdf"}
    finally:
        doc.close()


def render_thumbnail(path: str, page: int = 0, width: int = 160, password: str = "") -> bytes:
    """Tek sayfa/kare PNG thumbnail; (yol+mtime+sayfa+genişlik) anahtarıyla önbelleklenir."""
    ensure_dirs()
    p = Path(path)
    if not p.is_file():
        raise PdfToolError(user_message="Dosya bulunamadı.")
    width = max(MIN_THUMB_WIDTH, min(int(width or 160), MAX_THUMB_WIDTH))
    page = max(0, int(page or 0))

    # Parola anahtara dahil: parolayla üretilmiş bir önizleme, parolasız gelen
    # isteğe önbellekten servis edilemez (kilitli belge içeriği sızmaz).
    key = hashlib.sha1(
        f"{p.resolve()}|{p.stat().st_mtime_ns}|{page}|{width}|{password}".encode()
    ).hexdigest()
    cached = THUMB_CACHE_DIR / f"{key}.png"
    if cached.is_file():
        try:
            os.utime(cached, None)  # LRU budaması erişim zamanına bakar
        except OSError:
            pass
        return cached.read_bytes()

    if p.suffix.lower() in IMAGE_EXTS:
        data = _render_image(p, page, width)
    else:
        data = _render_pdf_page(p, page, width, password)

    try:
        cached.write_bytes(data)
    except OSError:
        pass  # önbellek yazılamazsa görüntü yine döner
    return data


# ----------------------------- PDF -----------------------------
def _render_pdf_page(p: Path, page: int, width: int, password: str) -> bytes:
    doc = open_pdf(p, password)
    try:
        if not (0 <= page < doc.page_count):
            raise PdfToolError(user_message=f"Sayfa {page + 1} mevcut değil.")
        pg = doc[page]
        zoom = width / max(pg.rect.width, 1)
        pix = pg.get_pixmap(matrix=fitz.Matrix(zoom, zoom))
        return pix.tobytes("png")
    finally:
        doc.close()


# ----------------------------- Görsel -----------------------------
def _pillow():
    try:
        from PIL import Image, ImageOps
    except ImportError as exc:  # pragma: no cover - Pillow zorunlu bağımlılık
        raise PdfToolError(
            user_message="Görsel önizleme için Pillow bileşeni gerekli.", detail=str(exc)
        ) from exc
    return Image, ImageOps


def _image_info(path: str) -> dict:
    Image, _ = _pillow()
    p = Path(path)
    if not p.is_file():
        raise PdfToolError(user_message="Dosya bulunamadı.")
    try:
        with Image.open(p) as im:
            frames = int(getattr(im, "n_frames", 1) or 1)
            w, h = im.size
    except Exception as exc:
        raise PdfToolError(
            user_message=f"Görsel okunamadı: {p.name}", detail=str(exc)
        ) from exc
    return {"page_count": frames, "needs_password": False, "kind": "image",
            "width": w, "height": h}


def _render_image(p: Path, page: int, width: int) -> bytes:
    Image, ImageOps = _pillow()
    try:
        with Image.open(p) as im:
            if page > 0 and int(getattr(im, "n_frames", 1) or 1) > 1:
                im.seek(min(page, im.n_frames - 1))
            im = ImageOps.exif_transpose(im) or im  # telefon fotoğraflarında yön düzeltme
            if im.mode == "P":
                im = im.convert("RGBA" if "transparency" in im.info else "RGB")
            elif im.mode not in ("RGB", "RGBA", "L"):
                im = im.convert("RGB")
            if im.width > width:
                new_h = max(1, round(im.height * width / im.width))
                im = im.resize((width, new_h), Image.LANCZOS)
            if im.height > im.width * MAX_ASPECT:  # panorama/uzun ekran görüntüsü
                im = im.crop((0, 0, im.width, im.width * MAX_ASPECT))
            buf = io.BytesIO()
            im.save(buf, "PNG")
            return buf.getvalue()
    except PdfToolError:
        raise
    except Exception as exc:
        raise PdfToolError(
            user_message=f"Görsel önizlenemedi: {p.name}", detail=str(exc)
        ) from exc
