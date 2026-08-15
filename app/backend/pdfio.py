"""Ortak PDF G/Ç yardımcıları: güvenli açma, sayfa aralığı ayrıştırma."""
from __future__ import annotations

from pathlib import Path

import fitz  # PyMuPDF

from .errors import (
    CorruptPdfError,
    EncryptedPdfError,
    FileNotFoundOrUnreadable,
    InvalidRangeError,
    WrongPasswordError,
)


def open_pdf(path: str | Path, password: str = "") -> fitz.Document:
    """PDF'i açar; şifreli/bozuk durumlarda tiplenmiş hata fırlatır."""
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundOrUnreadable(detail=str(p))
    try:
        doc = fitz.open(p)
    except Exception as exc:
        raise CorruptPdfError(detail=str(exc)) from exc
    if doc.needs_pass:
        if not password:
            doc.close()
            raise EncryptedPdfError(detail=str(p))
        if not doc.authenticate(password):
            doc.close()
            raise WrongPasswordError(detail=str(p))
    return doc


def parse_page_range(spec: str, page_count: int) -> list[int]:
    """'1-3, 5, 7-12' -> 0 tabanlı sayfa indeksleri. 'all'/boş = tüm sayfalar."""
    spec = (spec or "").strip().lower()
    if not spec or spec == "all" or spec == "tümü":
        return list(range(page_count))
    pages: list[int] = []
    try:
        for chunk in spec.split(","):
            chunk = chunk.strip()
            if not chunk:
                continue
            if "-" in chunk:
                start_s, end_s = chunk.split("-", 1)
                start, end = int(start_s), int(end_s)
                if start < 1 or end < start:
                    raise ValueError(chunk)
                pages.extend(range(start - 1, min(end, page_count)))
            else:
                idx = int(chunk)
                if idx < 1:
                    raise ValueError(chunk)
                if idx <= page_count:
                    pages.append(idx - 1)
    except ValueError as exc:
        raise InvalidRangeError(detail=f"'{spec}' ayrıştırılamadı") from exc
    if not pages:
        raise InvalidRangeError(detail=f"'{spec}' belgede sayfa seçmiyor (toplam {page_count})")
    # sırayı koru, tekrarları at
    seen: set[int] = set()
    unique: list[int] = []
    for i in pages:
        if i not in seen:
            seen.add(i)
            unique.append(i)
    return unique


def file_info(path: str | Path) -> dict:
    p = Path(path)
    return {
        "name": p.name,
        "path": str(p),
        "size": p.stat().st_size if p.is_file() else 0,
    }
