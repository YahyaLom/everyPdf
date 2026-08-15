"""OCR: taranmış PDF'lere görünmez, aranabilir metin katmanı ekler (Tesseract)."""
from __future__ import annotations

from pathlib import Path

import fitz

from .. import settings
from ..deps import find_binary
from ..errors import MissingDependencyError, PdfToolError
from ..jobs import JobContext
from ..pdfio import open_pdf, parse_page_range
from ..tempfiles import unique_output_path


def _out(stem: str, suffix: str, params: dict) -> Path:
    directory = Path(params.get("output_dir") or settings.output_dir())
    return unique_output_path(directory, stem, suffix)


def _configure_tesseract() -> str:
    exe = find_binary("tesseract")
    if not exe:
        raise MissingDependencyError(
            "tesseract",
            hint="OCR için Tesseract gereklidir. Kurulum: winget install UB-Mannheim.TesseractOCR "
            "— kurulumdan sonra Ayarlar > OCR bölümünden yolu doğrulayın.",
        )
    import pytesseract

    pytesseract.pytesseract.tesseract_cmd = exe
    return exe


def searchable_pdf(ctx: JobContext, params: dict) -> dict:
    """Sayfaları render edip Tesseract'ın PDF çıktı katmanını orijinalle birleştirir.

    Metin katmanı zaten olan sayfalar atlanır (force=True değilse).
    """
    import pytesseract

    _configure_tesseract()
    lang = params.get("language") or settings.load().get("ocr_language", "tur+eng")
    dpi = int(params.get("dpi", 300))
    force = bool(params.get("force", False))
    psm_config = "--psm 1" if params.get("auto_rotate", True) else ""

    f = params["files"][0]
    src = Path(f["path"])
    doc = open_pdf(str(src), f.get("password", ""))
    ocr_doc = fitz.open()
    ocred_pages = 0
    try:
        pages = parse_page_range(params.get("ranges", ""), doc.page_count)
        for n, pno in enumerate(pages):
            ctx.progress(n / len(pages), f"Sayfa {pno + 1}/{doc.page_count} OCR")
            page = doc[pno]
            if not force and page.get_text().strip():
                # zaten metin katmanı var — olduğu gibi taşı
                ocr_doc.insert_pdf(doc, from_page=pno, to_page=pno)
                continue
            pix = page.get_pixmap(dpi=dpi)
            try:
                pdf_bytes = pytesseract.image_to_pdf_or_hocr(
                    __pix_to_pil(pix), extension="pdf", lang=lang, config=psm_config
                )
            except pytesseract.TesseractError as exc:
                if "Failed loading language" in str(exc):
                    raise MissingDependencyError(
                        "tesseract",
                        hint=f"'{lang}' dil paketi kurulu değil. Tesseract kurulumunda "
                        "Turkish dil verisini seçin veya tessdata dizinine tur.traineddata ekleyin.",
                        detail=str(exc),
                    ) from exc
                raise PdfToolError(
                    user_message="OCR işlemi başarısız oldu.", detail=str(exc)
                ) from exc
            one = fitz.open("pdf", pdf_bytes)
            ocr_doc.insert_pdf(one)
            one.close()
            ocred_pages += 1
        out = _out(src.stem + "_aranabilir", ".pdf", params)
        ctx.progress(0.97, "Kaydediliyor")
        ocr_doc.save(out, garbage=3, deflate=True)
    finally:
        ocr_doc.close()
        doc.close()
    return {"outputs": [str(out)], "ocred_pages": ocred_pages}


def __pix_to_pil(pix: fitz.Pixmap):
    from PIL import Image

    if pix.alpha:
        pix = fitz.Pixmap(pix, 0)
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
