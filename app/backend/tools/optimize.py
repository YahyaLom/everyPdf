"""Optimizasyon: sıkıştırma, PDF/A, onarım, doğrusallaştırma (Fast Web View)."""
from __future__ import annotations

import io
from pathlib import Path

import fitz
import pikepdf

from .. import settings
from ..deps import find_binary, run_binary
from ..errors import CorruptPdfError, MissingDependencyError, PdfToolError
from ..jobs import JobContext
from ..pdfio import open_pdf
from ..tempfiles import job_workspace, unique_output_path

# Şartname §2.D: Düşük 72 DPI / Önerilen 150 DPI / Hafif 300 DPI
COMPRESS_PROFILES = {
    "extreme": {"dpi": 72, "quality": 45},
    "recommended": {"dpi": 150, "quality": 70},
    "less": {"dpi": 300, "quality": 88},
}


def _out(stem: str, suffix: str, params: dict) -> Path:
    directory = Path(params.get("output_dir") or settings.output_dir())
    return unique_output_path(directory, stem, suffix)


def _compress_with_ghostscript(src: str, out: Path, profile: str, password: str) -> bool:
    gs = find_binary("ghostscript")
    if not gs:
        return False
    preset = {"extreme": "/screen", "recommended": "/ebook", "less": "/printer"}[profile]
    cmd = [
        gs, "-sDEVICE=pdfwrite", "-dCompatibilityLevel=1.6",
        f"-dPDFSETTINGS={preset}", "-dNOPAUSE", "-dQUIET", "-dBATCH",
        "-dDetectDuplicateImages=true",
        f"-sOutputFile={out}",
    ]
    if password:
        cmd.insert(1, f"-sPDFPassword={password}")
    cmd.append(src)
    proc = run_binary(cmd, timeout=1800)
    return proc.returncode == 0 and out.exists() and out.stat().st_size > 0


def _compress_with_pymupdf(ctx: JobContext, src: str, out: Path, profile: str, password: str) -> None:
    """Yerel motor: görselleri hedef DPI'ya indirip JPEG olarak yeniden kodlar."""
    from PIL import Image

    cfg = COMPRESS_PROFILES[profile]
    doc = open_pdf(src, password)
    try:
        seen: set[int] = set()
        total = doc.page_count
        for pno in range(total):
            ctx.progress(pno / max(total, 1), f"Sayfa {pno + 1}/{total}")
            page = doc[pno]
            for img in page.get_images(full=True):
                xref = img[0]
                if xref in seen:
                    continue
                seen.add(xref)
                try:
                    bbox = page.get_image_bbox(img)
                    base = doc.extract_image(xref)
                    pil = Image.open(io.BytesIO(base["image"]))
                    # görüntülenen boyuta göre hedef piksel sayısı
                    target_w = max(16, int(bbox.width / 72 * cfg["dpi"]))
                    target_h = max(16, int(bbox.height / 72 * cfg["dpi"]))
                    if pil.width > target_w * 1.1 or pil.height > target_h * 1.1:
                        pil.thumbnail((target_w, target_h), Image.LANCZOS)
                    if pil.mode in ("RGBA", "P", "LA"):
                        pil = pil.convert("RGB")
                    buf = io.BytesIO()
                    pil.save(buf, format="JPEG", quality=cfg["quality"], optimize=True)
                    if buf.tell() < len(base["image"]):
                        page.replace_image(xref, stream=buf.getvalue())
                except Exception:
                    continue  # tek görsel hatası tüm işlemi durdurmasın
        doc.save(out, garbage=4, deflate=True, clean=True)
    finally:
        doc.close()


def compress(ctx: JobContext, params: dict) -> dict:
    """Ghostscript varsa onu, yoksa yerel PyMuPDF motorunu kullanır."""
    outputs = []
    files = params["files"]
    profile = params.get("profile", "recommended")
    if profile not in COMPRESS_PROFILES:
        raise PdfToolError(user_message="Sıkıştırma profili extreme/recommended/less olmalıdır.")
    for i, f in enumerate(files):
        src = Path(f["path"])
        ctx.progress(i / len(files), src.name)
        out = _out(src.stem + "_sikistirilmis", ".pdf", params)
        used_gs = False
        if not params.get("force_local_engine"):
            used_gs = _compress_with_ghostscript(str(src), out, profile, f.get("password", ""))
        if not used_gs:
            _compress_with_pymupdf(ctx, str(src), out, profile, f.get("password", ""))
        original, compressed = src.stat().st_size, out.stat().st_size
        if compressed >= original:
            # kazanç yoksa orijinali koru (kalite kaybını boşuna yaşatma)
            out.unlink(missing_ok=True)
            out = _out(src.stem + "_sikistirilmis", ".pdf", params)
            doc = open_pdf(str(src), f.get("password", ""))
            doc.save(out, garbage=4, deflate=True, clean=True)
            doc.close()
            compressed = out.stat().st_size
        outputs.append(str(out))
    return {
        "outputs": outputs,
        "original_size": original,
        "compressed_size": compressed,
        "engine": "ghostscript" if used_gs else "pymupdf",
    }


def to_pdfa(ctx: JobContext, params: dict) -> dict:
    """PDF/A dönüşümü Ghostscript gerektirir (font gömme + renk standardizasyonu)."""
    gs = find_binary("ghostscript")
    if not gs:
        raise MissingDependencyError(
            "ghostscript",
            hint="PDF/A arşiv dönüşümü için Ghostscript gereklidir. "
            "Kurulum: winget install ArtifexSoftware.GhostScript",
        )
    f = params["files"][0]
    src = Path(f["path"])
    level = params.get("level", "2")  # 1 | 2 | 3
    out = _out(src.stem + f"_pdfa{level}b", ".pdf", params)
    ctx.progress(0.2, "Ghostscript PDF/A dönüşümü")
    cmd = [
        gs, f"-dPDFA={level}", "-dBATCH", "-dNOPAUSE", "-dQUIET",
        "-sColorConversionStrategy=UseDeviceIndependentColor",
        "-sDEVICE=pdfwrite", "-dPDFACompatibilityPolicy=1",
        f"-sOutputFile={out}", str(src),
    ]
    proc = run_binary(cmd, timeout=1800)
    if proc.returncode != 0 or not out.exists():
        raise PdfToolError(
            user_message="PDF/A dönüşümü başarısız oldu. Dosya onarım gerektiriyor olabilir.",
            detail=proc.stderr.decode(errors="replace")[:2000],
        )
    return {"outputs": [str(out)]}


def repair(ctx: JobContext, params: dict) -> dict:
    """Onarım zinciri: pikepdf (qpdf) kurtarma -> PyMuPDF sayfa sayfa kurtarma."""
    f = params["files"][0]
    src = Path(f["path"])
    out = _out(src.stem + "_onarilmis", ".pdf", params)
    ctx.progress(0.1, "QPDF onarımı deneniyor")
    try:
        with pikepdf.open(str(src), password=f.get("password", "")) as pdf:
            pdf.save(str(out))
        return {"outputs": [str(out)], "engine": "qpdf", "recovered_pages": len(pikepdf.open(str(out)).pages)}
    except Exception:
        pass

    ctx.progress(0.4, "Sayfa sayfa kurtarma")
    try:
        doc = fitz.open(str(src))
    except Exception as exc:
        raise CorruptPdfError(
            user_message="Dosya onarılamadı. PDF yapısı kurtarılamayacak kadar hasarlı.",
            detail=str(exc),
        ) from exc
    try:
        if doc.needs_pass and not doc.authenticate(f.get("password", "")):
            from ..errors import EncryptedPdfError

            raise EncryptedPdfError()
        new = fitz.open()
        recovered, failed = 0, []
        for pno in range(doc.page_count):
            ctx.progress(0.4 + 0.5 * pno / max(doc.page_count, 1), f"Sayfa {pno + 1}")
            try:
                new.insert_pdf(doc, from_page=pno, to_page=pno)
                recovered += 1
            except Exception:
                failed.append(pno + 1)
        if recovered == 0:
            raise CorruptPdfError(user_message="Hiçbir sayfa kurtarılamadı.")
        new.save(out, garbage=4, deflate=True, clean=True)
        new.close()
    finally:
        doc.close()
    return {
        "outputs": [str(out)],
        "engine": "pymupdf",
        "recovered_pages": recovered,
        "failed_pages": failed,
    }


def linearize(ctx: JobContext, params: dict) -> dict:
    """qpdf --linearize eşleniği: pikepdf ile Fast Web View."""
    outputs = []
    files = params["files"]
    for i, f in enumerate(files):
        src = Path(f["path"])
        ctx.progress(i / len(files), src.name)
        out = _out(src.stem + "_web", ".pdf", params)
        try:
            with pikepdf.open(str(src), password=f.get("password", "")) as pdf:
                pdf.save(str(out), linearize=True)
        except pikepdf.PasswordError as exc:
            from ..errors import EncryptedPdfError

            raise EncryptedPdfError(detail=str(src)) from exc
        outputs.append(str(out))
    return {"outputs": outputs}
