"""Diğer formatlardan PDF'e dönüştürme: Office, görsel, HTML/Markdown, TXT, UDF (UYAP)."""
from __future__ import annotations

import shutil
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import fitz

from .. import settings
from ..deps import find_binary, has_ms_word, run_binary
from ..errors import CorruptPdfError, MissingDependencyError, PdfToolError, UnsupportedFormatError
from ..jobs import JobContext
from ..tempfiles import job_workspace, unique_output_path

OFFICE_EXTS = {".docx", ".doc", ".xlsx", ".xls", ".pptx", ".ppt", ".odt", ".ods", ".odp", ".rtf", ".txt"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".tiff", ".tif", ".bmp", ".gif"}


def _out(stem: str, suffix: str, params: dict) -> Path:
    directory = Path(params.get("output_dir") or settings.output_dir())
    return unique_output_path(directory, stem, suffix)


def _office_via_libreoffice(src: Path, workdir: Path) -> Path:
    soffice = find_binary("libreoffice")
    if not soffice:
        raise MissingDependencyError("libreoffice")
    proc = run_binary(
        [soffice, "--headless", "--norestore", "--convert-to", "pdf",
         "--outdir", str(workdir), str(src)],
        timeout=300,
    )
    produced = workdir / (src.stem + ".pdf")
    if proc.returncode != 0 or not produced.exists():
        raise PdfToolError(
            user_message="Ofis belgesi dönüştürülemedi. Dosyanın bozuk olmadığından emin olun.",
            detail=proc.stderr.decode(errors="replace")[:2000],
        )
    return produced


def _office_via_com(src: Path, workdir: Path) -> Path:
    """comtypes olmadan, docx için Word COM'u doğrudan kullanır."""
    import comtypes.client  # type: ignore

    out = workdir / (src.stem + ".pdf")
    ext = src.suffix.lower()
    if ext in (".docx", ".doc", ".rtf", ".odt", ".txt"):
        app = comtypes.client.CreateObject("Word.Application")
        app.Visible = False
        try:
            doc = app.Documents.Open(str(src), ReadOnly=True)
            doc.SaveAs(str(out), FileFormat=17)  # wdFormatPDF
            doc.Close(False)
        finally:
            app.Quit()
    elif ext in (".xlsx", ".xls", ".ods"):
        app = comtypes.client.CreateObject("Excel.Application")
        app.Visible = False
        try:
            wb = app.Workbooks.Open(str(src), ReadOnly=True)
            wb.ExportAsFixedFormat(0, str(out))  # xlTypePDF
            wb.Close(False)
        finally:
            app.Quit()
    elif ext in (".pptx", ".ppt", ".odp"):
        app = comtypes.client.CreateObject("PowerPoint.Application")
        try:
            pres = app.Presentations.Open(str(src), ReadOnly=True, WithWindow=False)
            pres.SaveAs(str(out), 32)  # ppSaveAsPDF
            pres.Close()
        finally:
            app.Quit()
    else:
        raise UnsupportedFormatError(detail=ext)
    if not out.exists():
        raise PdfToolError(user_message="Ofis belgesi dönüştürülemedi.")
    return out


def _txt_to_pdf(src: Path, workdir: Path) -> Path:
    """Saf PyMuPDF ile metin dosyasını sayfalayarak PDF'e döker (motorsuz yedek)."""
    text = src.read_text(encoding="utf-8", errors="replace")
    doc = fitz.open()
    rect = fitz.paper_rect("a4")
    margin = 50
    box = fitz.Rect(rect.x0 + margin, rect.y0 + margin, rect.x1 - margin, rect.y1 - margin)
    remaining = text
    while True:
        page = doc.new_page(width=rect.width, height=rect.height)
        rc = page.insert_textbox(box, remaining, fontsize=10, fontname="helv")
        if rc >= 0:
            break
        # rc < 0: sığmayan karakter kaldı — kabaca böl ve devam et
        fit_guess = max(200, int(len(remaining) * 0.8))
        while page.insert_textbox(box, remaining[:fit_guess], fontsize=10, fontname="helv") < 0:
            fit_guess = int(fit_guess * 0.9)
            page.clean_contents()
        remaining = remaining[fit_guess:]
        if not remaining.strip():
            break
    out = workdir / (src.stem + ".pdf")
    doc.save(out)
    doc.close()
    return out


def office_to_pdf(ctx: JobContext, params: dict) -> dict:
    """Motor zinciri: LibreOffice -> MS Office COM -> (txt için) yerel motor."""
    outputs, errors = [], []
    files = params["files"]
    with job_workspace("office2pdf") as workdir:
        for i, f in enumerate(files):
            src = Path(f["path"])
            ctx.progress(i / len(files), src.name)
            if src.suffix.lower() not in OFFICE_EXTS:
                raise UnsupportedFormatError(detail=src.suffix)
            try:
                if find_binary("libreoffice"):
                    produced = _office_via_libreoffice(src, workdir)
                elif has_ms_word():
                    produced = _office_via_com(src, workdir)
                elif src.suffix.lower() == ".txt":
                    produced = _txt_to_pdf(src, workdir)
                else:
                    raise MissingDependencyError(
                        "libreoffice",
                        hint="Ofis dönüşümü için LibreOffice veya Microsoft Office gereklidir. "
                        + "Kurulum: winget install TheDocumentFoundation.LibreOffice",
                    )
                out = _out(src.stem, ".pdf", params)
                shutil.move(str(produced), out)
                outputs.append(str(out))
            except PdfToolError as exc:
                if params.get("skip_errors"):
                    errors.append(f"{src.name}: {exc.user_message}")
                else:
                    raise
    if not outputs:
        raise PdfToolError(user_message="Hiçbir dosya dönüştürülemedi. " + " | ".join(errors))
    return {"outputs": outputs, "skipped": errors}


def images_to_pdf(ctx: JobContext, params: dict) -> dict:
    """img2pdf ile kayıpsız yerleştirme; A4 / orijinal boyut seçeneği."""
    import img2pdf
    from PIL import Image

    files = params["files"]
    page_mode = params.get("page_size", "fit")  # fit | a4
    paths = []
    with job_workspace("img2pdf") as workdir:
        for i, f in enumerate(files):
            src = Path(f["path"])
            ctx.progress(i / (len(files) + 1), src.name)
            if src.suffix.lower() not in IMAGE_EXTS:
                raise UnsupportedFormatError(detail=src.suffix)
            # img2pdf alfa kanalını kabul etmez -> RGB'ye düzle
            with Image.open(src) as im:
                if im.mode in ("RGBA", "LA", "P"):
                    background = Image.new("RGB", im.size, (255, 255, 255))
                    rgba = im.convert("RGBA")
                    background.paste(rgba, mask=rgba.split()[-1])
                    flat = workdir / f"{i}_{src.stem}.jpg"
                    background.save(flat, quality=95)
                    paths.append(str(flat))
                else:
                    paths.append(str(src))
        layout = None
        if page_mode == "a4":
            a4 = (img2pdf.mm_to_pt(210), img2pdf.mm_to_pt(297))
            layout = img2pdf.get_layout_fun(a4)
        ctx.progress(0.9, "PDF oluşturuluyor")
        stem = params.get("output_name") or (Path(files[0]["path"]).stem + "_gorseller")
        out = _out(stem, ".pdf", params)
        with open(out, "wb") as fh:
            fh.write(img2pdf.convert(paths, layout_fun=layout) if layout else img2pdf.convert(paths))
    return {"outputs": [str(out)]}



# ---------------------------------------------------------------------------
# UDF (UYAP Doküman Formatı) → PDF
# UDF dosyası bir ZIP konteyneridir; content.xml içinde tüm metin CDATA olarak,
# paragraf düzeni ise metne offset veren <elements> ağacında tutulur.
# ---------------------------------------------------------------------------
_UDF_ALIGN = {"0": "left", "1": "center", "2": "right", "3": "justify"}


def _parse_udf(src: Path) -> list[dict]:
    """UDF'i paragraf listesine çözer: [{text, align, bold, italic}]."""
    try:
        with zipfile.ZipFile(src) as zf:
            name = next((n for n in zf.namelist() if n.lower().endswith("content.xml")), None)
            if not name:
                raise KeyError("content.xml")
            xml_bytes = zf.read(name)
    except (zipfile.BadZipFile, KeyError) as exc:
        raise CorruptPdfError(
            user_message="UDF dosyası açılamadı. Dosya bozuk veya geçerli bir UYAP belgesi değil.",
            detail=str(exc),
        ) from exc

    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        raise CorruptPdfError(
            user_message="UDF içeriği çözümlenemedi (content.xml bozuk).", detail=str(exc)
        ) from exc

    content_el = root.find("content")
    full_text = (content_el.text or "") if content_el is not None else ""
    elements = root.find("elements")

    paragraphs: list[dict] = []
    if elements is not None:
        for para in elements.iter("paragraph"):
            align = _UDF_ALIGN.get(str(para.get("Alignment", "0")), "left")
            runs: list[dict] = []
            for child in para:
                tag = child.tag.lower()
                if tag == "content":
                    try:
                        start = int(child.get("startOffset", -1))
                        length = int(child.get("length", 0))
                    except (TypeError, ValueError):
                        continue
                    if start < 0 or length <= 0:
                        continue
                    runs.append({
                        "text": full_text[start : start + length],
                        "bold": str(child.get("bold", "")).lower() == "true",
                        "italic": str(child.get("italic", "")).lower() == "true",
                    })
                elif tag == "space":
                    runs.append({"text": " ", "bold": False, "italic": False})
                elif tag == "tab":
                    runs.append({"text": "\u00a0\u00a0\u00a0\u00a0", "bold": False, "italic": False})
            if runs:
                paragraphs.append({"align": align, "runs": runs})

    if not paragraphs:
        # elements çözümlenemedi → düz metin satırlarına geri düş
        paragraphs = [
            {"align": "left", "runs": [{"text": line, "bold": False, "italic": False}]}
            for line in full_text.split("\n")
        ]
    if not any(r["text"].strip() for p in paragraphs for r in p["runs"]):
        raise PdfToolError(user_message="UDF belgesinde metin içeriği bulunamadı.")
    return paragraphs


def _udf_fonts() -> dict:
    """Türkçe glifler (ğ ş ı İ) için Windows sistem fontlarını yükler.

    Dönen sözlük: (bold, italic) -> fitz.Font. Sistem fontu yoksa Base-14'e düşer.
    """
    families = [
        ("arial.ttf", "arialbd.ttf", "ariali.ttf", "arialbi.ttf"),
        ("calibri.ttf", "calibrib.ttf", "calibrii.ttf", "calibriz.ttf"),
        ("times.ttf", "timesbd.ttf", "timesi.ttf", "timesbi.ttf"),
    ]
    fonts_dir = Path("C:/Windows/Fonts")
    for regular, bold, italic, bold_italic in families:
        if (fonts_dir / regular).is_file():
            def load(name: str, fallback: str) -> fitz.Font:
                p = fonts_dir / name
                return fitz.Font(fontfile=str(p)) if p.is_file() else fitz.Font(fallback)

            return {
                (False, False): load(regular, "helv"),
                (True, False): load(bold, "hebo"),
                (False, True): load(italic, "heit"),
                (True, True): load(bold_italic, "hebi"),
            }
    return {
        (False, False): fitz.Font("helv"),
        (True, False): fitz.Font("hebo"),
        (False, True): fitz.Font("heit"),
        (True, True): fitz.Font("hebi"),
    }


def _render_paragraphs_pdf(paragraphs: list[dict], out: Path) -> None:
    """Paragraf listesini A4 sayfalara akıtır: kelime kaydırma, hizalama, sayfalama."""
    page_w, page_h = fitz.paper_size("a4")
    margin_x, margin_y = 56.7, 70.9  # 2 cm / 2.5 cm
    usable = page_w - 2 * margin_x
    fontsize, line_h, para_gap = 11.0, 11.0 * 1.45, 6.0
    fonts = _udf_fonts()

    doc = fitz.open()
    writer: fitz.TextWriter | None = None
    y = margin_y

    def flush():
        nonlocal writer
        if writer is not None:
            page = doc.new_page(width=page_w, height=page_h)
            writer.write_text(page)
        writer = None

    def ensure_writer():
        nonlocal writer, y
        if writer is None:
            writer = fitz.TextWriter(fitz.Rect(0, 0, page_w, page_h))
            y = margin_y

    def emit_line(words: list[tuple[str, fitz.Font]], align: str, is_last: bool):
        """words: (kelime, font). Satırı hizalayıp yazar; sayfa dolunca yenisine geçer."""
        nonlocal y
        ensure_writer()
        if y > page_h - margin_y:
            flush()
            ensure_writer()
        space_w = fonts[(False, False)].text_length(" ", fontsize)
        total_words = sum(f.text_length(w, fontsize) for w, f in words)
        gaps = max(0, len(words) - 1)
        if align == "justify" and not is_last and gaps > 0:
            gap_w = (usable - total_words) / gaps
            gap_w = max(space_w * 0.6, min(gap_w, space_w * 4))  # aşırı boşlukları frenle
        else:
            gap_w = space_w
        line_w = total_words + gaps * gap_w
        x = margin_x
        if align == "center":
            x = margin_x + max(0, (usable - line_w) / 2)
        elif align == "right":
            x = margin_x + max(0, usable - line_w)
        for word, font in words:
            writer.append(fitz.Point(x, y), word, font=font, fontsize=fontsize)
            x += font.text_length(word, fontsize) + gap_w
        y += line_h

    for para in paragraphs:
        align = para.get("align", "left")
        # koşuları kelime akışına çevir; \n zorunlu satır sonu üretir
        stream: list[tuple[str, fitz.Font] | None] = []
        for run in para["runs"]:
            font = fonts[(bool(run.get("bold")), bool(run.get("italic")))]
            segments = run["text"].replace("\u00a0", " ").split("\n")
            for si, seg in enumerate(segments):
                if si > 0:
                    stream.append(None)  # satır kırılımı işareti
                stream.extend((w, font) for w in seg.split())
        if not stream:
            ensure_writer()
            y += line_h  # boş paragraf = boş satır
            continue
        line: list[tuple[str, fitz.Font]] = []
        width = 0.0
        space_w = fonts[(False, False)].text_length(" ", fontsize)
        for item in stream:
            if item is None:
                if line:
                    emit_line(line, align, is_last=True)
                    line, width = [], 0.0
                continue
            word, font = item
            w_len = font.text_length(word, fontsize)
            if line and width + space_w + w_len > usable:
                emit_line(line, align, is_last=False)
                line, width = [], 0.0
            line.append((word, font))
            width += (space_w if len(line) > 1 else 0) + w_len
        if line:
            emit_line(line, align, is_last=True)
        y += para_gap

    if writer is None and doc.page_count == 0:
        doc.new_page(width=page_w, height=page_h)
    flush()
    doc.save(out, garbage=3, deflate=True)
    doc.close()


def udf_to_pdf(ctx: JobContext, params: dict) -> dict:
    """UYAP UDF belgesini paragraf hizası ve kalın/italik biçimini koruyarak PDF'e dönüştürür."""
    outputs = []
    files = params["files"]
    for i, f in enumerate(files):
        src = Path(f["path"])
        ctx.progress(i / len(files), src.name)
        if src.suffix.lower() != ".udf":
            raise UnsupportedFormatError(detail=src.suffix)
        paragraphs = _parse_udf(src)
        ctx.progress((i + 0.6) / len(files), "PDF üretiliyor")
        out = _out(src.stem, ".pdf", params)
        _render_paragraphs_pdf(paragraphs, out)
        outputs.append(str(out))
    return {"outputs": outputs}


def html_to_pdf(ctx: JobContext, params: dict) -> dict:
    """HTML/Markdown -> PDF. xhtml2pdf saf Python'dur, @page CSS destekler."""
    from xhtml2pdf import pisa

    f = params["files"][0]
    src = Path(f["path"])
    ctx.progress(0.1, "İçerik hazırlanıyor")
    if src.suffix.lower() in (".md", ".markdown"):
        import markdown as md_mod

        body = md_mod.markdown(
            src.read_text(encoding="utf-8", errors="replace"),
            extensions=["tables", "fenced_code"],
        )
        html_text = (
            "<html><head><meta charset='utf-8'><style>"
            "@page{size:a4;margin:2cm}body{font-family:Helvetica;font-size:11pt;line-height:1.5}"
            "h1,h2,h3{color:#111}table{border-collapse:collapse}td,th{border:1px solid #999;padding:4pt}"
            "code,pre{font-family:Courier;background:#f4f4f4}"
            f"</style></head><body>{body}</body></html>"
        )
    elif src.suffix.lower() in (".html", ".htm"):
        html_text = src.read_text(encoding="utf-8", errors="replace")
    else:
        raise UnsupportedFormatError(detail=src.suffix)
    out = _out(src.stem, ".pdf", params)
    ctx.progress(0.5, "PDF üretiliyor")
    with open(out, "wb") as fh:
        status = pisa.CreatePDF(html_text, dest=fh, encoding="utf-8")
    if status.err:
        raise PdfToolError(
            user_message="HTML dönüştürülemedi. Sayfa çok karmaşık CSS içeriyor olabilir.",
            detail=f"pisa errors: {status.err}",
        )
    return {"outputs": [str(out)]}
