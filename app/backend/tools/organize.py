"""Sayfa yönetimi araçları: birleştir, ayır, döndür, kırp, ayıkla, düzenle."""
from __future__ import annotations

import zipfile
from pathlib import Path

import fitz

from .. import settings
from ..errors import InvalidRangeError, PdfToolError
from ..jobs import JobContext
from ..pdfio import open_pdf, parse_page_range
from ..tempfiles import job_workspace, unique_output_path


def _out(stem: str, suffix: str, params: dict) -> Path:
    directory = Path(params.get("output_dir") or settings.output_dir())
    return unique_output_path(directory, stem, suffix)


def merge(ctx: JobContext, params: dict) -> dict:
    """Çoklu PDF'i sırayla tek belgede toplar; yer imleri ve yönelim korunur."""
    files: list[dict] = params["files"]  # [{path, password?}]
    if len(files) < 2:
        raise PdfToolError(user_message="Birleştirme için en az 2 PDF dosyası ekleyin.")
    merged = fitz.open()
    toc_all: list = []
    skipped: list[str] = []
    try:
        for i, f in enumerate(files):
            ctx.progress(i / len(files), f"{Path(f['path']).name} ekleniyor")
            try:
                src = open_pdf(f["path"], f.get("password", ""))
            except PdfToolError as exc:
                if params.get("skip_errors"):
                    skipped.append(f"{Path(f['path']).name}: {exc.user_message}")
                    continue
                raise
            base = merged.page_count
            merged.insert_pdf(src)
            # yer imlerini sayfa kaydırmasıyla taşı
            for level, title, page, *rest in src.get_toc(simple=True):
                toc_all.append([level, title, page + base])
            src.close()
        if merged.page_count == 0:
            raise PdfToolError(user_message="Hiçbir dosya birleştirilemedi.")
        if toc_all:
            # TOC hiyerarşisi bozuksa (seviye atlaması) PyMuPDF hata verir; düzelt
            fixed, prev = [], 0
            for level, title, page in toc_all:
                level = min(level, prev + 1) if level > prev + 1 else level
                fixed.append([max(1, level), title, page])
                prev = max(1, level)
            merged.set_toc(fixed)
        out = _out(params.get("output_name") or "Birlesik", ".pdf", params)
        ctx.progress(0.95, "Kaydediliyor")
        merged.save(out, garbage=3, deflate=True)
    finally:
        merged.close()
    return {"outputs": [str(out)], "skipped": skipped}


def split(ctx: JobContext, params: dict) -> dict:
    """Modlar: ranges (aralıklar tek PDF), each (her sayfa ayrı), every_n (n'li parçalar)."""
    path = params["files"][0]["path"]
    password = params["files"][0].get("password", "")
    mode = params.get("mode", "ranges")
    doc = open_pdf(path, password)
    stem = Path(path).stem
    outputs: list[str] = []
    try:
        if mode == "each":
            chunks = [[i] for i in range(doc.page_count)]
        elif mode == "every_n":
            n = max(1, int(params.get("every_n", 1)))
            chunks = [
                list(range(s, min(s + n, doc.page_count)))
                for s in range(0, doc.page_count, n)
            ]
        else:
            pages = parse_page_range(params.get("ranges", ""), doc.page_count)
            chunks = [pages]

        for idx, chunk in enumerate(chunks):
            ctx.progress(idx / len(chunks), f"Parça {idx + 1}/{len(chunks)}")
            part = fitz.open()
            for p in chunk:
                part.insert_pdf(doc, from_page=p, to_page=p)
            label = (
                f"{stem}_sayfa_{chunk[0] + 1}"
                if len(chunk) == 1
                else f"{stem}_{chunk[0] + 1}-{chunk[-1] + 1}"
            )
            out = _out(label, ".pdf", params)
            part.save(out, garbage=3, deflate=True)
            part.close()
            outputs.append(str(out))

        if params.get("zip_output") and len(outputs) > 1:
            zpath = _out(f"{stem}_bolunmus", ".zip", params)
            with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as zf:
                for o in outputs:
                    zf.write(o, Path(o).name)
                    Path(o).unlink(missing_ok=True)
            outputs = [str(zpath)]
    finally:
        doc.close()
    return {"outputs": outputs}


def rotate(ctx: JobContext, params: dict) -> dict:
    """Seçili sayfaları /Rotate meta değeri üzerinden kalıcı döndürür."""
    angle = int(params.get("angle", 90))
    if angle % 90 != 0:
        raise PdfToolError(user_message="Döndürme açısı 90, 180 veya 270 olmalıdır.")
    outputs = []
    files = params["files"]
    for i, f in enumerate(files):
        ctx.progress(i / len(files), Path(f["path"]).name)
        doc = open_pdf(f["path"], f.get("password", ""))
        try:
            pages = parse_page_range(params.get("ranges", ""), doc.page_count)
            for p in pages:
                page = doc[p]
                page.set_rotation((page.rotation + angle) % 360)
            out = _out(Path(f["path"]).stem + "_dondurulmus", ".pdf", params)
            doc.save(out, garbage=3, deflate=True)
            outputs.append(str(out))
        finally:
            doc.close()
    return {"outputs": outputs}


def crop(ctx: JobContext, params: dict) -> dict:
    """Kenar boşluklarını mm cinsinden kırpar; auto modda içerik kutusuna kırpar."""
    f = params["files"][0]
    doc = open_pdf(f["path"], f.get("password", ""))
    mm = 72 / 25.4  # mm -> pt
    try:
        pages = parse_page_range(params.get("ranges", ""), doc.page_count)
        for i, p in enumerate(pages):
            ctx.progress(i / len(pages), f"Sayfa {p + 1}")
            page = doc[p]
            rect = page.rect
            if params.get("auto"):
                # içerik sınır kutusu: metin + çizim + görsel birleşimi
                blocks = page.get_text("blocks")
                boxes = [fitz.Rect(b[:4]) for b in blocks]
                boxes += [fitz.Rect(d["rect"]) for d in page.get_drawings()]
                boxes += [page.get_image_bbox(img) for img in page.get_images(full=True)]
                boxes = [b for b in boxes if not b.is_empty and b.is_valid]
                if not boxes:
                    continue
                content = boxes[0]
                for b in boxes[1:]:
                    content |= b
                margin = float(params.get("auto_margin_mm", 3)) * mm
                new_rect = fitz.Rect(
                    max(rect.x0, content.x0 - margin),
                    max(rect.y0, content.y0 - margin),
                    min(rect.x1, content.x1 + margin),
                    min(rect.y1, content.y1 + margin),
                )
            else:
                new_rect = fitz.Rect(
                    rect.x0 + float(params.get("left_mm", 0)) * mm,
                    rect.y0 + float(params.get("top_mm", 0)) * mm,
                    rect.x1 - float(params.get("right_mm", 0)) * mm,
                    rect.y1 - float(params.get("bottom_mm", 0)) * mm,
                )
            if new_rect.is_empty or new_rect.width < 10 or new_rect.height < 10:
                raise InvalidRangeError(
                    user_message="Kırpma değerleri sayfayı tamamen yok ediyor. Daha küçük kenar boşlukları girin."
                )
            page.set_cropbox(new_rect)
        out = _out(Path(f["path"]).stem + "_kirpilmis", ".pdf", params)
        doc.save(out, garbage=3, deflate=True)
    finally:
        doc.close()
    return {"outputs": [str(out)]}


def extract_pages(ctx: JobContext, params: dict) -> dict:
    """Seçilen sayfalardan yeni PDF üretir; orijinal dosyaya dokunulmaz."""
    f = params["files"][0]
    doc = open_pdf(f["path"], f.get("password", ""))
    try:
        pages = parse_page_range(params.get("ranges", ""), doc.page_count)
        new = fitz.open()
        for i, p in enumerate(pages):
            ctx.progress(i / len(pages), f"Sayfa {p + 1}")
            new.insert_pdf(doc, from_page=p, to_page=p)
        out = _out(Path(f["path"]).stem + "_ayiklanmis", ".pdf", params)
        new.save(out, garbage=3, deflate=True)
        new.close()
    finally:
        doc.close()
    return {"outputs": [str(out)]}


def organize(ctx: JobContext, params: dict) -> dict:
    """Organize ekranından gelen sayfa planını uygular.

    plan: [{page: 0tabanlı_kaynak_index | -1 (boş sayfa), rotation: 0/90/180/270}]
    """
    f = params["files"][0]
    plan: list[dict] = params.get("plan") or []
    if not plan:
        raise PdfToolError(user_message="Sayfa planı boş. En az bir sayfa kalmalı.")
    doc = open_pdf(f["path"], f.get("password", ""))
    try:
        new = fitz.open()
        for i, item in enumerate(plan):
            ctx.progress(i / len(plan), f"Sayfa {i + 1}/{len(plan)}")
            src_index = int(item.get("page", -1))
            if src_index == -1:
                # boş sayfa: önceki sayfanın (veya ilk kaynağın) boyutunda
                ref = doc[min(max(0, src_index), doc.page_count - 1)]
                new.new_page(width=ref.rect.width, height=ref.rect.height)
                continue
            if not (0 <= src_index < doc.page_count):
                raise InvalidRangeError(detail=f"plan index {src_index}")
            new.insert_pdf(doc, from_page=src_index, to_page=src_index)
            rot = int(item.get("rotation", 0)) % 360
            if rot:
                page = new[new.page_count - 1]
                page.set_rotation((page.rotation + rot) % 360)
        out = _out(Path(f["path"]).stem + "_duzenlenmis", ".pdf", params)
        new.save(out, garbage=3, deflate=True)
        new.close()
    finally:
        doc.close()
    return {"outputs": [str(out)]}


def insert_blank(ctx: JobContext, params: dict) -> dict:
    """Belirtilen konuma boş sayfa(lar) ekler."""
    f = params["files"][0]
    at = int(params.get("position", 1))  # 1 tabanlı: bu sayfadan ÖNCE eklenir
    count = max(1, int(params.get("count", 1)))
    doc = open_pdf(f["path"], f.get("password", ""))
    try:
        at_idx = min(max(0, at - 1), doc.page_count)
        ref = doc[min(at_idx, doc.page_count - 1)]
        w, h = ref.rect.width, ref.rect.height
        for i in range(count):
            ctx.progress(i / count)
            doc.new_page(pno=at_idx, width=w, height=h)
        out = _out(Path(f["path"]).stem + "_bos_sayfali", ".pdf", params)
        doc.save(out, garbage=3, deflate=True)
    finally:
        doc.close()
    return {"outputs": [str(out)]}
