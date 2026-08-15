"""Akıllı araçlar: PDF karşılaştırma, meta veri görüntüleme/düzenleme/temizleme."""
from __future__ import annotations

import difflib
from pathlib import Path

import fitz

from .. import settings
from ..errors import PdfToolError
from ..jobs import JobContext
from ..pdfio import open_pdf
from ..tempfiles import unique_output_path


def _out(stem: str, suffix: str, params: dict) -> Path:
    directory = Path(params.get("output_dir") or settings.output_dir())
    return unique_output_path(directory, stem, suffix)


def compare(ctx: JobContext, params: dict) -> dict:
    """İki PDF'i karşılaştırır: görsel fark katmanlı rapor PDF'i + metin diff'i üretir."""
    from PIL import Image, ImageChops

    files = params["files"]
    if len(files) < 2:
        raise PdfToolError(user_message="Karşılaştırma için tam olarak 2 PDF seçin.")
    a = open_pdf(files[0]["path"], files[0].get("password", ""))
    b = open_pdf(files[1]["path"], files[1].get("password", ""))
    report = fitz.open()
    dpi = int(params.get("dpi", 100))
    diff_pages: list[int] = []
    try:
        total = max(a.page_count, b.page_count)
        for pno in range(total):
            ctx.progress(pno / total, f"Sayfa {pno + 1}/{total} karşılaştırılıyor")
            pa = a[pno] if pno < a.page_count else None
            pb = b[pno] if pno < b.page_count else None
            if pa is None or pb is None:
                diff_pages.append(pno + 1)
                src_doc, src_pno = (a, pno) if pa is not None else (b, pno)
                report.insert_pdf(src_doc, from_page=src_pno, to_page=src_pno)
                note = report[report.page_count - 1]
                note.insert_text(
                    fitz.Point(40, 40),
                    f"Sayfa {pno + 1}: yalnızca {'1. belgede' if pa is not None else '2. belgede'} var",
                    fontsize=14, color=(0.8, 0, 0),
                )
                continue
            import io

            img_a = Image.open(io.BytesIO(pa.get_pixmap(dpi=dpi).tobytes("png"))).convert("RGB")
            img_b = Image.open(io.BytesIO(pb.get_pixmap(dpi=dpi).tobytes("png"))).convert("RGB")
            if img_a.size != img_b.size:
                img_b = img_b.resize(img_a.size)
            diff = ImageChops.difference(img_a, img_b)
            if diff.getbbox() is None:
                continue  # birebir aynı sayfa
            diff_pages.append(pno + 1)
            # fark maskesi: değişen pikselleri kırmızı vurgula
            mask = diff.convert("L").point(lambda v: 255 if v > 24 else 0)
            overlay = Image.new("RGB", img_a.size, (229, 57, 53))
            highlighted = Image.composite(overlay, img_a, mask.point(lambda v: int(v * 0.55)))
            buf = io.BytesIO()
            highlighted.save(buf, format="PNG")
            page = report.new_page(width=pa.rect.width, height=pa.rect.height)
            page.insert_image(page.rect, stream=buf.getvalue())
            page.insert_text(fitz.Point(24, 24), f"Sayfa {pno + 1} — fark bulundu",
                             fontsize=11, color=(0.8, 0, 0))

        # metin diff raporu
        ctx.progress(0.92, "Metin farkları çıkarılıyor")
        text_a = [a[i].get_text() for i in range(a.page_count)]
        text_b = [b[i].get_text() for i in range(b.page_count)]
        udiff = "\n".join(
            difflib.unified_diff(
                "\n".join(text_a).splitlines(), "\n".join(text_b).splitlines(),
                fromfile=Path(files[0]["path"]).name, tofile=Path(files[1]["path"]).name,
                lineterm="",
            )
        )
        outputs = []
        if report.page_count:
            out_pdf = _out("Karsilastirma_Raporu", ".pdf", params)
            report.save(out_pdf)
            outputs.append(str(out_pdf))
        if udiff.strip():
            out_txt = _out("Karsilastirma_Metin_Farki", ".txt", params)
            out_txt.write_text(udiff, encoding="utf-8")
            outputs.append(str(out_txt))
    finally:
        report.close()
        a.close()
        b.close()
    identical = not diff_pages and not udiff.strip()
    return {
        "outputs": outputs,
        "identical": identical,
        "diff_pages": diff_pages,
        "message": "Belgeler birebir aynı." if identical else f"{len(diff_pages)} sayfada fark bulundu.",
    }


def read_metadata(ctx: JobContext, params: dict) -> dict:
    """Meta verileri okur (düzenleme ekranının ilk adımı)."""
    f = params["files"][0]
    doc = open_pdf(f["path"], f.get("password", ""))
    try:
        meta = dict(doc.metadata or {})
        meta["page_count"] = doc.page_count
    finally:
        doc.close()
    return {"metadata": meta}


def edit_metadata(ctx: JobContext, params: dict) -> dict:
    """Meta verileri düzenler veya tamamen temizler (XMP dahil)."""
    f = params["files"][0]
    src = Path(f["path"])
    doc = open_pdf(str(src), f.get("password", ""))
    try:
        if params.get("clean_all"):
            ctx.progress(0.3, "Tüm meta veriler siliniyor")
            doc.set_metadata({})
            doc.del_xml_metadata()
            suffix = "_meta_temiz"
        else:
            ctx.progress(0.3, "Meta veriler güncelleniyor")
            current = dict(doc.metadata or {})
            for key in ("title", "author", "subject", "keywords", "creator", "producer"):
                if key in params:
                    current[key] = params[key]
            doc.set_metadata(current)
            suffix = "_meta_duzenli"
        out = _out(src.stem + suffix, ".pdf", params)
        doc.save(out, garbage=3, deflate=True)
    finally:
        doc.close()
    return {"outputs": [str(out)]}
