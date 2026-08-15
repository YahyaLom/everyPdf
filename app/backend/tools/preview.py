"""Önizleme: sayfa thumbnail'ları — lazy render + disk önbelleği (şartname §1.4)."""
from __future__ import annotations

import hashlib
from pathlib import Path

import fitz

from ..errors import PdfToolError
from ..pdfio import open_pdf
from ..tempfiles import THUMB_CACHE_DIR, ensure_dirs


def page_count(path: str, password: str = "") -> dict:
    doc = open_pdf(path, password)
    try:
        return {"page_count": doc.page_count, "needs_password": False}
    finally:
        doc.close()


def render_thumbnail(path: str, page: int, width: int = 160, password: str = "") -> bytes:
    """Tek sayfa PNG thumbnail; dosya (yol+mtime+sayfa+genişlik) anahtarıyla önbelleklenir."""
    ensure_dirs()
    p = Path(path)
    if not p.is_file():
        raise PdfToolError(user_message="Dosya bulunamadı.")
    key = hashlib.sha1(
        f"{p.resolve()}|{p.stat().st_mtime_ns}|{page}|{width}".encode()
    ).hexdigest()
    cached = THUMB_CACHE_DIR / f"{key}.png"
    if cached.is_file():
        return cached.read_bytes()

    doc = open_pdf(path, password)
    try:
        if not (0 <= page < doc.page_count):
            raise PdfToolError(user_message=f"Sayfa {page + 1} mevcut değil.")
        pg = doc[page]
        zoom = width / max(pg.rect.width, 1)
        pix = pg.get_pixmap(matrix=fitz.Matrix(zoom, zoom))
        data = pix.tobytes("png")
    finally:
        doc.close()
    try:
        cached.write_bytes(data)
    except OSError:
        pass  # önbellek yazılamazsa görüntü yine döner
    return data
