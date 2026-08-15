"""Güvenlik araçları: şifrele, kilit aç, karart (redact), imzala, filigran, sayfa numarası."""
from __future__ import annotations

import re
from pathlib import Path

import fitz
import pikepdf

from .. import settings
from ..errors import (
    EncryptedPdfError,
    FileNotFoundOrUnreadable,
    PdfToolError,
    WrongPasswordError,
)
from ..jobs import JobContext
from ..pdfio import open_pdf, parse_page_range
from ..tempfiles import unique_output_path

# Türkiye odaklı hassas veri desenleri (şartname §2.E — Redact)
REDACT_PRESETS = {
    "tckn": r"\b[1-9]\d{10}\b",                                   # TC Kimlik No
    "credit_card": r"\b(?:\d[ -]?){13,16}\b",                     # kart numarası
    "iban": r"\bTR\d{2}[ ]?(?:\d{4}[ ]?){5}\d{2}\b",              # TR IBAN
    "email": r"\b[\w.+-]+@[\w-]+\.[\w.]+\b",
    "phone": r"(?:\+90|0)?[ ]?5\d{2}[ ]?\d{3}[ ]?\d{2}[ ]?\d{2}\b",
}


def _out(stem: str, suffix: str, params: dict) -> Path:
    directory = Path(params.get("output_dir") or settings.output_dir())
    return unique_output_path(directory, stem, suffix)


def protect(ctx: JobContext, params: dict) -> dict:
    """AES-128/256 şifreleme + yazdırma/kopyalama/değiştirme kısıtlamaları."""
    user_pw = params.get("user_password", "")
    owner_pw = params.get("owner_password", "") or user_pw
    if not user_pw and not owner_pw:
        raise PdfToolError(user_message="En az bir parola girmelisiniz.")
    aes256 = params.get("encryption", "aes-256") == "aes-256"
    allow = pikepdf.Permissions(
        print_highres=not params.get("restrict_print", False),
        print_lowres=not params.get("restrict_print", False),
        extract=not params.get("restrict_copy", False),
        modify_annotation=not params.get("restrict_modify", False),
        modify_assembly=not params.get("restrict_modify", False),
        modify_form=not params.get("restrict_modify", False),
        modify_other=not params.get("restrict_modify", False),
    )
    outputs = []
    files = params["files"]
    for i, f in enumerate(files):
        src = Path(f["path"])
        ctx.progress(i / len(files), src.name)
        try:
            with pikepdf.open(str(src), password=f.get("password", "")) as pdf:
                out = _out(src.stem + "_korumali", ".pdf", params)
                pdf.save(
                    str(out),
                    encryption=pikepdf.Encryption(
                        user=user_pw, owner=owner_pw,
                        R=6 if aes256 else 4, allow=allow,
                    ),
                )
        except pikepdf.PasswordError as exc:
            raise EncryptedPdfError(detail=str(src)) from exc
        outputs.append(str(out))
    return {"outputs": outputs}


def unlock(ctx: JobContext, params: dict) -> dict:
    """Parolası bilinen PDF'ten şifre ve kısıtlamaları kaldırır."""
    outputs = []
    files = params["files"]
    password = params.get("unlock_password", "")
    for i, f in enumerate(files):
        src = Path(f["path"])
        ctx.progress(i / len(files), src.name)
        pw = f.get("password") or password
        try:
            with pikepdf.open(str(src), password=pw) as pdf:
                out = _out(src.stem + "_kilitsiz", ".pdf", params)
                pdf.save(str(out))  # şifresiz kayıt = tüm kısıtlama baytları sıfırlanır
        except pikepdf.PasswordError as exc:
            if not pw:
                raise EncryptedPdfError(detail=str(src)) from exc
            raise WrongPasswordError(detail=str(src)) from exc
        outputs.append(str(out))
    return {"outputs": outputs}


def redact(ctx: JobContext, params: dict) -> dict:
    """Kalıcı karartma: PyMuPDF apply_redactions — metin/vektör katmanı silinir.

    params: terms (satır satır aranacak metinler), presets (tckn, iban...),
    use_regex (terms'i regex olarak yorumla)
    """
    f = params["files"][0]
    terms = [t.strip() for t in (params.get("terms") or "").splitlines() if t.strip()]
    patterns = [REDACT_PRESETS[p] for p in params.get("presets", []) if p in REDACT_PRESETS]
    if params.get("use_regex"):
        patterns += terms
        terms = []
    if not terms and not patterns:
        raise PdfToolError(user_message="Karartılacak metin veya en az bir hazır desen seçin.")

    doc = open_pdf(f["path"], f.get("password", ""))
    total_hits = 0
    try:
        pages = parse_page_range(params.get("ranges", ""), doc.page_count)
        for n, pno in enumerate(pages):
            ctx.progress(n / len(pages), f"Sayfa {pno + 1} taranıyor")
            page = doc[pno]
            rects: list[fitz.Rect] = []
            for term in terms:
                rects += page.search_for(term)
            if patterns:
                words = page.get_text("words")  # (x0,y0,x1,y1, kelime, ...)
                page_text = page.get_text()
                for pat in patterns:
                    try:
                        for match in re.finditer(pat, page_text):
                            snippet = match.group(0).strip()
                            if snippet:
                                rects += page.search_for(snippet)
                    except re.error as exc:
                        raise PdfToolError(
                            user_message=f"Geçersiz düzenli ifade: {pat}", detail=str(exc)
                        ) from exc
            for r in rects:
                page.add_redact_annot(r, fill=(0, 0, 0))
            if rects:
                total_hits += len(rects)
                page.apply_redactions()  # metin + görsel + vektör kalıcı silinir
        if total_hits == 0:
            raise PdfToolError(
                user_message="Aranan metin belgede bulunamadı. Yazımı kontrol edin; taranmış PDF'lerde önce OCR gerekir."
            )
        out = _out(Path(f["path"]).stem + "_karartilmis", ".pdf", params)
        # karartılmış belgede meta veriyi de temizle
        doc.set_metadata({})
        doc.del_xml_metadata()
        doc.save(out, garbage=4, deflate=True, clean=True)
    finally:
        doc.close()
    return {"outputs": [str(out)], "redacted_count": total_hits}


def watermark(ctx: JobContext, params: dict) -> dict:
    """Metin veya görsel filigran; opaklık/açı/boyut ayarlı, ön/arka plan seçimli."""
    files = params["files"]
    text = params.get("text", "")
    image_path = params.get("image_path", "")
    if not text and not image_path:
        raise PdfToolError(user_message="Filigran metni girin veya bir logo görseli seçin.")
    opacity = min(1.0, max(0.05, float(params.get("opacity", 0.15))))
    angle = float(params.get("angle", 45))
    fontsize = float(params.get("fontsize", 48))
    overlay = params.get("layer", "front") == "front"
    color_hex = params.get("color", "#E53935")
    rgb = tuple(int(color_hex.lstrip("#")[i : i + 2], 16) / 255 for i in (0, 2, 4))

    outputs = []
    for i, f in enumerate(files):
        src = Path(f["path"])
        doc = open_pdf(str(src), f.get("password", ""))
        try:
            pages = parse_page_range(params.get("ranges", ""), doc.page_count)
            for n, pno in enumerate(pages):
                ctx.progress((i + n / len(pages)) / len(files), f"{src.name} — sayfa {pno + 1}")
                page = doc[pno]
                if image_path:
                    if not Path(image_path).is_file():
                        raise FileNotFoundOrUnreadable(detail=image_path)
                    r = page.rect
                    scale = float(params.get("image_scale", 0.5))
                    w, h = r.width * scale, r.height * scale
                    target = fitz.Rect(
                        (r.width - w) / 2, (r.height - h) / 2,
                        (r.width + w) / 2, (r.height + h) / 2,
                    )
                    page.insert_image(target, filename=image_path, overlay=overlay)
                if text:
                    # serbest açı için TextWriter + morph (insert_textbox yalnız 90° katlarını döndürür)
                    center = fitz.Point(page.rect.width / 2, page.rect.height / 2)
                    matrix = fitz.Matrix(1, 1).prerotate(angle)
                    tw = fitz.TextWriter(page.rect, opacity=opacity, color=rgb)
                    text_len = fitz.get_text_length(text, fontname="helv", fontsize=fontsize)
                    origin = fitz.Point(center.x - text_len / 2, center.y + fontsize / 3)
                    tw.append(origin, text, fontsize=fontsize)
                    tw.write_text(page, morph=(center, matrix), overlay=overlay)
            out = _out(src.stem + "_filigranli", ".pdf", params)
            doc.save(out, garbage=3, deflate=True)
            outputs.append(str(out))
        finally:
            doc.close()
    return {"outputs": outputs}


def page_numbers(ctx: JobContext, params: dict) -> dict:
    """Sayfa numarası / Bates damgası: konum, format, başlangıç değeri, marj ayarlı."""
    f = params["files"][0]
    fmt = params.get("format", "{n}")  # {n}=sayfa no, {total}=toplam, {bates}=artan sayaç
    position = params.get("position", "bottom-center")
    start = int(params.get("start", 1))
    fontsize = float(params.get("fontsize", 10))
    margin = float(params.get("margin", 24))
    bates_prefix = params.get("bates_prefix", "")
    bates_digits = int(params.get("bates_digits", 6))

    doc = open_pdf(f["path"], f.get("password", ""))
    try:
        pages = parse_page_range(params.get("ranges", ""), doc.page_count)
        for n, pno in enumerate(pages):
            ctx.progress(n / len(pages), f"Sayfa {pno + 1}")
            page = doc[pno]
            number = start + n
            label = fmt.replace("{n}", str(pno + 1)).replace("{total}", str(doc.page_count))
            if "{bates}" in fmt:
                label = fmt.replace("{bates}", f"{bates_prefix}{number:0{bates_digits}d}") \
                           .replace("{n}", str(pno + 1)).replace("{total}", str(doc.page_count))
            width = fitz.get_text_length(label, fontname="helv", fontsize=fontsize)
            r = page.rect
            x = {
                "left": r.x0 + margin,
                "center": (r.width - width) / 2,
                "right": r.x1 - margin - width,
            }[position.split("-")[1]]
            y = r.y0 + margin if position.startswith("top") else r.y1 - margin
            page.insert_text(fitz.Point(x, y), label, fontsize=fontsize, fontname="helv")
        out = _out(Path(f["path"]).stem + "_numarali", ".pdf", params)
        doc.save(out, garbage=3, deflate=True)
    finally:
        doc.close()
    return {"outputs": [str(out)]}


def sign(ctx: JobContext, params: dict) -> dict:
    """İmzalama: 'image' modu el yazısı imza görseli basar; 'digital' modu PFX/P12
    sertifikayla pyHanko üzerinden kriptografik imza atar."""
    f = params["files"][0]
    src = Path(f["path"])
    mode = params.get("mode", "image")

    if mode == "image":
        image_path = params.get("image_path", "")
        if not image_path or not Path(image_path).is_file():
            raise FileNotFoundOrUnreadable(user_message="İmza görseli bulunamadı. PNG/JPG bir imza seçin.")
        doc = open_pdf(str(src), f.get("password", ""))
        try:
            pno = max(0, int(params.get("page", doc.page_count)) - 1)
            pno = min(pno, doc.page_count - 1)
            page = doc[pno]
            r = page.rect
            w = r.width * float(params.get("scale", 0.25))
            pix = fitz.Pixmap(image_path)
            h = w * pix.height / pix.width
            pos = params.get("position", "bottom-right")
            margin = 36
            x0 = r.x0 + margin if "left" in pos else r.x1 - margin - w
            y0 = r.y0 + margin if "top" in pos else r.y1 - margin - h
            page.insert_image(fitz.Rect(x0, y0, x0 + w, y0 + h), filename=image_path, overlay=True)
            out = _out(src.stem + "_imzali", ".pdf", params)
            ctx.progress(0.9, "Kaydediliyor")
            doc.save(out, garbage=3, deflate=True)
        finally:
            doc.close()
        return {"outputs": [str(out)], "mode": "image"}

    # dijital imza (PFX/P12)
    pfx_path = params.get("pfx_path", "")
    pfx_pass = params.get("pfx_password", "")
    if not pfx_path or not Path(pfx_path).is_file():
        raise FileNotFoundOrUnreadable(user_message="PFX/P12 sertifika dosyası bulunamadı.")
    try:
        from pyhanko.sign import signers
        from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
    except ImportError as exc:
        from ..errors import MissingDependencyError

        raise MissingDependencyError("pyhanko", hint="pip install pyhanko") from exc

    ctx.progress(0.2, "Sertifika yükleniyor")
    try:
        signer = signers.SimpleSigner.load_pkcs12(
            pfx_file=pfx_path, passphrase=pfx_pass.encode() if pfx_pass else None
        )
    except Exception as exc:
        raise PdfToolError(
            user_message="Sertifika açılamadı. PFX parolasını kontrol edin.", detail=str(exc)
        ) from exc
    if signer is None:
        raise PdfToolError(user_message="Sertifika açılamadı. PFX parolasını kontrol edin.")
    out = _out(src.stem + "_dijital_imzali", ".pdf", params)
    ctx.progress(0.5, "Belge imzalanıyor")
    with open(src, "rb") as inf:
        writer = IncrementalPdfFileWriter(inf)
        meta = signers.PdfSignatureMetadata(
            field_name=params.get("field_name", "Signature1"),
            reason=params.get("reason", ""),
            location=params.get("location", ""),
        )
        with open(out, "wb") as outf:
            signers.sign_pdf(writer, meta, signer=signer, output=outf)
    return {"outputs": [str(out)], "mode": "digital"}


def verify_signatures(ctx: JobContext, params: dict) -> dict:
    """Belgedeki dijital imzaların bütünlüğünü raporlar."""
    from pyhanko.pdf_utils.reader import PdfFileReader
    from pyhanko.sign.validation import validate_pdf_signature
    from pyhanko.sign.validation.settings import KeyUsageConstraints

    f = params["files"][0]
    results = []
    with open(f["path"], "rb") as fh:
        reader = PdfFileReader(fh)
        sigs = reader.embedded_signatures
        if not sigs:
            return {"signatures": [], "message": "Belgede dijital imza bulunamadı."}
        for i, sig in enumerate(sigs):
            ctx.progress(i / len(sigs), f"İmza {i + 1} doğrulanıyor")
            try:
                status = validate_pdf_signature(
                    sig, key_usage_settings=KeyUsageConstraints(key_usage=set())
                )
                results.append({
                    "field": sig.field_name,
                    "intact": bool(status.intact),
                    "valid_crypto": bool(status.valid),
                    "signer": str(status.signing_cert.subject.human_friendly)
                    if status.signing_cert else "?",
                    "summary": status.pretty_print_details()[:1000],
                })
            except Exception as exc:  # tek imza hatası raporu bozmasın
                results.append({"field": sig.field_name, "intact": False,
                                "valid_crypto": False, "error": str(exc)[:500]})
    return {"signatures": results}
