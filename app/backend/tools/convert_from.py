"""PDF'ten diğer formatlara dönüştürme: Word, Excel, PowerPoint, görsel, metin, HTML, EPUB, UDF."""
from __future__ import annotations

import html as html_mod
import zipfile
from pathlib import Path

import fitz

from .. import settings
from ..errors import NoTextLayerError, PdfToolError
from ..jobs import JobContext
from ..pdfio import open_pdf, parse_page_range
from ..tempfiles import unique_output_path


def _out(stem: str, suffix: str, params: dict) -> Path:
    directory = Path(params.get("output_dir") or settings.output_dir())
    return unique_output_path(directory, stem, suffix)


def _has_text_layer(doc: fitz.Document, sample: int = 5) -> bool:
    step = max(1, doc.page_count // sample)
    return any(doc[i].get_text().strip() for i in range(0, doc.page_count, step))


def pdf_to_word(ctx: JobContext, params: dict) -> dict:
    """pdf2docx ile düzen korumalı dönüşüm. Taranmış PDF'te OCR'a yönlendirir."""
    from pdf2docx import Converter

    f = params["files"][0]
    doc = open_pdf(f["path"], f.get("password", ""))
    try:
        if not _has_text_layer(doc):
            raise NoTextLayerError()
        page_count = doc.page_count
    finally:
        doc.close()

    out = _out(Path(f["path"]).stem, ".docx", params)
    ctx.progress(0.05, "Word dönüşümü başladı")
    cv = Converter(f["path"], password=f.get("password") or None)
    try:
        pages = None
        if params.get("ranges"):
            pages = parse_page_range(params["ranges"], page_count)
        cv.convert(str(out), pages=pages)
    finally:
        cv.close()
    return {"outputs": [str(out)]}


def pdf_to_excel(ctx: JobContext, params: dict) -> dict:
    """pdfplumber tablo tespiti -> openpyxl. Tablosuz sayfa metni ayrı sekmeye yazılır."""
    import pdfplumber
    from openpyxl import Workbook

    f = params["files"][0]
    out = _out(Path(f["path"]).stem, ".xlsx", params)
    wb = Workbook()
    wb.remove(wb.active)
    tables_found = 0
    notes: list[tuple[int, str]] = []
    with pdfplumber.open(f["path"], password=f.get("password") or None) as pdf:
        total = len(pdf.pages)
        wanted = set(parse_page_range(params.get("ranges", ""), total))
        for i, page in enumerate(pdf.pages):
            if i not in wanted:
                continue
            ctx.progress(i / total, f"Sayfa {i + 1}/{total} taranıyor")
            tables = page.extract_tables()
            for t_idx, table in enumerate(tables):
                tables_found += 1
                ws = wb.create_sheet(f"S{i + 1}_Tablo{t_idx + 1}"[:31])
                for row in table:
                    ws.append([cell if cell is not None else "" for cell in row])
            if not tables:
                text = (page.extract_text() or "").strip()
                if text:
                    notes.append((i + 1, text))
    if notes:
        ws = wb.create_sheet("Metin_Notlari")
        ws.append(["Sayfa", "Metin"])
        for pno, text in notes:
            ws.append([pno, text[:32000]])
    if not wb.sheetnames:
        raise PdfToolError(
            user_message="Belgede tablo veya metin bulunamadı. Taranmış bir PDF ise önce OCR uygulayın."
        )
    wb.save(out)
    return {"outputs": [str(out)], "tables": tables_found}


def pdf_to_pptx(ctx: JobContext, params: dict) -> dict:
    """Her sayfayı yüksek çözünürlüklü görsel olarak slayta yerleştirir (vektör sadakati)."""
    from pptx import Presentation
    from pptx.util import Emu

    f = params["files"][0]
    doc = open_pdf(f["path"], f.get("password", ""))
    try:
        pages = parse_page_range(params.get("ranges", ""), doc.page_count)
        dpi = int(params.get("dpi", 150))
        first = doc[pages[0]].rect
        prs = Presentation()
        # EMU: 1 pt = 12700 emu
        prs.slide_width = Emu(int(first.width * 12700))
        prs.slide_height = Emu(int(first.height * 12700))
        blank = prs.slide_layouts[6]
        import io

        for n, p in enumerate(pages):
            ctx.progress(n / len(pages), f"Slayt {n + 1}/{len(pages)}")
            pix = doc[p].get_pixmap(dpi=dpi)
            slide = prs.slides.add_slide(blank)
            stream = io.BytesIO(pix.tobytes("png"))
            slide.shapes.add_picture(
                stream, 0, 0, width=prs.slide_width, height=prs.slide_height
            )
        out = _out(Path(f["path"]).stem, ".pptx", params)
        prs.save(str(out))
    finally:
        doc.close()
    return {"outputs": [str(out)]}


def pdf_to_images(ctx: JobContext, params: dict) -> dict:
    """PyMuPDF render — Poppler gerektirmez. 72/150/300/600 DPI, png/jpg/webp/tiff."""
    f = params["files"][0]
    fmt = params.get("format", "png").lower()
    if fmt not in ("png", "jpg", "jpeg", "webp", "tiff"):
        raise PdfToolError(user_message="Görsel biçimi png, jpg, webp veya tiff olmalıdır.")
    dpi = int(params.get("dpi", 150))
    doc = open_pdf(f["path"], f.get("password", ""))
    outputs = []
    try:
        pages = parse_page_range(params.get("ranges", ""), doc.page_count)
        stem = Path(f["path"]).stem
        for n, p in enumerate(pages):
            ctx.progress(n / len(pages), f"Sayfa {p + 1} render ediliyor")
            pix = doc[p].get_pixmap(dpi=dpi)
            out = _out(f"{stem}_sayfa_{p + 1}", f".{fmt}", params)
            if fmt in ("jpg", "jpeg"):
                pix.save(out, jpg_quality=int(params.get("quality", 90)))
            elif fmt in ("webp", "tiff"):
                from PIL import Image
                import io

                img = Image.open(io.BytesIO(pix.tobytes("png")))
                img.save(out, quality=int(params.get("quality", 90)))
            else:
                pix.save(out)
            outputs.append(str(out))
    finally:
        doc.close()
    return {"outputs": outputs}


def pdf_to_text(ctx: JobContext, params: dict) -> dict:
    """Okuma sıralı düz metin veya başlık sezgili Markdown (UTF-8)."""
    f = params["files"][0]
    as_markdown = params.get("format", "txt") == "md"
    doc = open_pdf(f["path"], f.get("password", ""))
    try:
        pages = parse_page_range(params.get("ranges", ""), doc.page_count)
        parts: list[str] = []
        # gövde font boyutunu belirle (markdown başlık sezgisi için)
        sizes: dict[float, int] = {}
        if as_markdown:
            for p in pages[: min(10, len(pages))]:
                for b in doc[p].get_text("dict")["blocks"]:
                    for line in b.get("lines", []):
                        for span in line.get("spans", []):
                            s = round(span["size"], 1)
                            sizes[s] = sizes.get(s, 0) + len(span["text"])
        body_size = max(sizes, key=sizes.get) if sizes else 11.0

        for n, p in enumerate(pages):
            ctx.progress(n / len(pages), f"Sayfa {p + 1}")
            page = doc[p]
            if not as_markdown:
                parts.append(page.get_text("text", sort=True))
                continue
            md_lines: list[str] = []
            for b in page.get_text("dict", sort=True)["blocks"]:
                for line in b.get("lines", []):
                    text = "".join(s["text"] for s in line.get("spans", [])).strip()
                    if not text:
                        continue
                    max_size = max((s["size"] for s in line["spans"]), default=body_size)
                    if max_size >= body_size * 1.6:
                        md_lines.append(f"# {text}")
                    elif max_size >= body_size * 1.3:
                        md_lines.append(f"## {text}")
                    elif max_size >= body_size * 1.15:
                        md_lines.append(f"### {text}")
                    else:
                        md_lines.append(text)
                md_lines.append("")
            parts.append("\n".join(md_lines))
        content = "\n\n".join(parts).strip()
        if not content:
            raise NoTextLayerError()
        out = _out(Path(f["path"]).stem, ".md" if as_markdown else ".txt", params)
        out.write_text(content, encoding="utf-8")
    finally:
        doc.close()
    return {"outputs": [str(out)]}


def pdf_to_html(ctx: JobContext, params: dict) -> dict:
    """PyMuPDF HTML çıktısı — CSS stilleri gömülü tek dosya."""
    f = params["files"][0]
    doc = open_pdf(f["path"], f.get("password", ""))
    try:
        pages = parse_page_range(params.get("ranges", ""), doc.page_count)
        bodies = []
        for n, p in enumerate(pages):
            ctx.progress(n / len(pages), f"Sayfa {p + 1}")
            bodies.append(doc[p].get_text("html"))
        title = html_mod.escape(Path(f["path"]).stem)
        html_doc = (
            "<!DOCTYPE html><html><head><meta charset='utf-8'>"
            f"<title>{title}</title>"
            "<style>body{margin:0;background:#eee}div[id^='page']{margin:12px auto;"
            "box-shadow:0 2px 8px rgba(0,0,0,.15);background:#fff}</style></head><body>"
            + "\n".join(bodies)
            + "</body></html>"
        )
        out = _out(Path(f["path"]).stem, ".html", params)
        out.write_text(html_doc, encoding="utf-8")
    finally:
        doc.close()
    return {"outputs": [str(out)]}


# ---------------------------------------------------------------------------
# PDF → UDF (UYAP Doküman Formatı)
# UDF akışkan bir metin biçimidir: metin + kalın/italik + hizalama aktarılır;
# sabit yerleşim (tablo, sütun, görsel) düz metin akışına iner.
# ---------------------------------------------------------------------------
_ALIGN_CODE = {"left": "0", "center": "1", "right": "2", "justify": "3"}
_BOLD_FLAG, _ITALIC_FLAG = 16, 2  # PyMuPDF span bayrakları


def _block_alignment(bbox: tuple, page_width: float) -> str:
    """Blok konumundan paragraf hizasını sezer (kaba ama pratik bir sezgi)."""
    x0, _, x1, _ = bbox
    left_gap, right_gap = x0, page_width - x1
    if left_gap > 100 and right_gap > 100 and abs(left_gap - right_gap) < 18:
        return "center"
    if right_gap < 30 and left_gap > 100:
        return "right"
    return "left"


def _extract_udf_paragraphs(doc: fitz.Document, pages: list[int], ctx: JobContext) -> list[dict]:
    """Sayfaları paragraf listesine indirger: [{align, runs:[{text, bold, italic}]}]."""
    paragraphs: list[dict] = []
    for n, pno in enumerate(pages):
        ctx.progress(0.7 * n / len(pages), f"Sayfa {pno + 1} çözümleniyor")
        page = doc[pno]
        data = page.get_text("dict", sort=True)
        for block in data["blocks"]:
            if block.get("type") != 0:  # görsel blokları akışa alınmaz
                continue
            runs: list[dict] = []
            for li, line in enumerate(block.get("lines", [])):
                if li > 0 and runs and not runs[-1]["text"].endswith(" "):
                    runs.append({"text": " ", "bold": False, "italic": False})
                for span in line.get("spans", []):
                    text = span.get("text", "")
                    if not text:
                        continue
                    bold = bool(span.get("flags", 0) & _BOLD_FLAG)
                    italic = bool(span.get("flags", 0) & _ITALIC_FLAG)
                    if runs and runs[-1]["bold"] == bold and runs[-1]["italic"] == italic:
                        runs[-1]["text"] += text  # aynı stildeki koşuları birleştir
                    else:
                        runs.append({"text": text, "bold": bold, "italic": italic})
            if any(r["text"].strip() for r in runs):
                paragraphs.append({
                    "align": _block_alignment(block["bbox"], page.rect.width),
                    "runs": runs,
                })
    return paragraphs


def _build_udf(paragraphs: list[dict], out: Path) -> None:
    """Paragraf listesinden UYAP content.xml üretir ve .udf (ZIP) paketler."""
    text_parts: list[str] = []
    para_xml: list[str] = []
    offset = 0
    for p in paragraphs:
        runs_xml: list[str] = []
        for r in p["runs"]:
            # "]]>" CDATA'yı bozar; offset hesabından ÖNCE zararsızlaştır
            t = r["text"].replace("]]>", "]] >")
            if not t:
                continue
            attrs = f' startOffset="{offset}" length="{len(t)}" family="Times New Roman" size="12"'
            if r["bold"]:
                attrs += ' bold="true"'
            if r["italic"]:
                attrs += ' italic="true"'
            runs_xml.append(f"<content{attrs}/>")
            text_parts.append(t)
            offset += len(t)
        text_parts.append("\n")
        offset += 1
        para_xml.append(f'<paragraph Alignment="{_ALIGN_CODE[p["align"]]}">{"".join(runs_xml)}</paragraph>')

    xml = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\"?>"
        "<template format_id=\"1.8\">"
        f"<content><![CDATA[{''.join(text_parts)}]]></content>"
        "<properties><pageFormat mediaSizeName=\"1\" leftMargin=\"42.52\" rightMargin=\"42.52\" "
        "topMargin=\"42.52\" bottomMargin=\"42.52\" paperOrientation=\"1\" "
        "headerFOffset=\"20.0\" footerFOffset=\"20.0\"/></properties>"
        f"<elements resolver=\"hvl-default\">{''.join(para_xml)}</elements>"
        "</template>"
    )
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("content.xml", xml.encode("utf-8"))


def pdf_to_udf(ctx: JobContext, params: dict) -> dict:
    """PDF'i UYAP (UDF) belgesine dönüştürür. Taranmış PDF'te OCR'a yönlendirir."""
    f = params["files"][0]
    doc = open_pdf(f["path"], f.get("password", ""))
    try:
        if not _has_text_layer(doc):
            raise NoTextLayerError()
        pages = parse_page_range(params.get("ranges", ""), doc.page_count)
        paragraphs = _extract_udf_paragraphs(doc, pages, ctx)
    finally:
        doc.close()
    if not paragraphs:
        raise NoTextLayerError()
    ctx.progress(0.85, "UDF paketleniyor")
    out = _out(Path(f["path"]).stem, ".udf", params)
    _build_udf(paragraphs, out)
    return {"outputs": [str(out)]}


def pdf_to_epub(ctx: JobContext, params: dict) -> dict:
    """Sayfa HTML'lerini bölümler halinde EPUB'a paketler."""
    from ebooklib import epub

    f = params["files"][0]
    doc = open_pdf(f["path"], f.get("password", ""))
    try:
        if not _has_text_layer(doc):
            raise NoTextLayerError()
        book = epub.EpubBook()
        stem = Path(f["path"]).stem
        book.set_identifier(stem)
        book.set_title(doc.metadata.get("title") or stem)
        book.set_language(params.get("language", "tr"))
        if doc.metadata.get("author"):
            book.add_author(doc.metadata["author"])
        chapters = []
        pages = parse_page_range(params.get("ranges", ""), doc.page_count)
        for n, p in enumerate(pages):
            ctx.progress(n / len(pages), f"Bölüm {n + 1}")
            text = doc[p].get_text("text", sort=True).strip()
            body = "".join(
                f"<p>{html_mod.escape(par)}</p>"
                for par in text.split("\n\n")
                if par.strip()
            ) or "<p></p>"
            ch = epub.EpubHtml(
                title=f"Sayfa {p + 1}", file_name=f"page_{p + 1}.xhtml", lang="tr"
            )
            ch.content = f"<html><body>{body}</body></html>"
            book.add_item(ch)
            chapters.append(ch)
        book.toc = chapters
        book.add_item(epub.EpubNcx())
        book.add_item(epub.EpubNav())
        book.spine = ["nav"] + chapters
        out = _out(stem, ".epub", params)
        epub.write_epub(str(out), book)
    finally:
        doc.close()
    return {"outputs": [str(out)]}
