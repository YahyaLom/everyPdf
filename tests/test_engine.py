"""Motor testleri — gerçek PDF'ler üretilir, araçlar uçtan uca doğrulanır.

Kapsam (şartname Aşama 5):
- mutlu yol: merge, split, rotate, crop, extract, organize, images, text,
  compress, protect/unlock, watermark, page numbers, redact, metadata,
  repair, linearize, compare, excel, word, pptx, epub, html, img2pdf
- önizleme: PDF kapak/sayfa ve görsel thumbnail'ları, parola kapsamlı önbellek
- kısayol: masaüstü/Başlat menüsü .lnk oluşturma, okuma, güvenli silme
- dosya adı: yasak karakter/uzantı temizliği, Farklı Kaydet uzantı güvencesi
- hata yolları: bozuk PDF, yanlış parola, geçersiz aralık, eksik bağımlılık
"""
from __future__ import annotations

import io
import os
import shutil
import sys
import zipfile
from pathlib import Path

import fitz
import pytest
from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.backend import server, settings, shortcuts
from app.backend.errors import (
    CorruptPdfError,
    EncryptedPdfError,
    InvalidRangeError,
    MissingDependencyError,
    PdfToolError,
    WrongPasswordError,
)
from app.backend.pdfio import open_pdf, parse_page_range
from app.backend.tempfiles import safe_stem, unique_output_path
from app.backend.tools import (
    convert_from,
    convert_to,
    optimize,
    organize,
    preview,
    security,
    smart,
)


class Ctx:
    """Testler için no-op JobContext."""

    def progress(self, *a, **k): ...
    def checkpoint(self): ...


@pytest.fixture()
def outdir(tmp_path, monkeypatch):
    """Çıktılar test tmp dizinine gitsin; ayarlar dosyasına dokunulmasın."""
    monkeypatch.setattr(settings, "output_dir", lambda: tmp_path / "out")
    return tmp_path


def make_pdf(path: Path, pages: int = 3, text_prefix: str = "Sayfa") -> Path:
    doc = fitz.open()
    for i in range(pages):
        page = doc.new_page(width=595, height=842)
        page.insert_text((72, 100), f"{text_prefix} {i + 1}", fontsize=24)
        page.insert_text((72, 160), "Gizli veri: 12345678901", fontsize=12)
    doc.save(path)
    doc.close()
    return path


def f(path, password=""):
    return {"path": str(path), "password": password}


# ---------------- pdfio ----------------
def test_parse_page_range():
    assert parse_page_range("1-3, 5", 10) == [0, 1, 2, 4]
    assert parse_page_range("", 3) == [0, 1, 2]
    assert parse_page_range("7-12", 10) == [6, 7, 8, 9]
    with pytest.raises(InvalidRangeError):
        parse_page_range("abc", 10)
    with pytest.raises(InvalidRangeError):
        parse_page_range("50", 10)


def test_open_corrupt_pdf(tmp_path):
    bad = tmp_path / "bozuk.pdf"
    bad.write_bytes(b"%PDF-1.7 tamamen bozuk icerik")
    with pytest.raises(CorruptPdfError):
        doc = open_pdf(bad)
        doc.close()


# ---------------- sayfa yönetimi ----------------
def test_merge(outdir):
    a = make_pdf(outdir / "a.pdf", 2, "A")
    b = make_pdf(outdir / "b.pdf", 3, "B")
    res = organize.merge(Ctx(), {"files": [f(a), f(b)]})
    doc = fitz.open(res["outputs"][0])
    assert doc.page_count == 5
    assert "A 1" in doc[0].get_text()
    assert "B 1" in doc[2].get_text()
    doc.close()


def test_merge_needs_two_files(outdir):
    a = make_pdf(outdir / "a.pdf", 2)
    with pytest.raises(PdfToolError):
        organize.merge(Ctx(), {"files": [f(a)]})


def test_split_ranges_and_each(outdir):
    src = make_pdf(outdir / "s.pdf", 5)
    res = organize.split(Ctx(), {"files": [f(src)], "mode": "ranges", "ranges": "2-4"})
    doc = fitz.open(res["outputs"][0])
    assert doc.page_count == 3
    doc.close()

    res2 = organize.split(Ctx(), {"files": [f(src)], "mode": "each"})
    assert len(res2["outputs"]) == 5

    res3 = organize.split(Ctx(), {"files": [f(src)], "mode": "each", "zip_output": True})
    assert res3["outputs"][0].endswith(".zip")
    with zipfile.ZipFile(res3["outputs"][0]) as zf:
        assert len(zf.namelist()) == 5


def test_rotate(outdir):
    src = make_pdf(outdir / "r.pdf", 2)
    res = organize.rotate(Ctx(), {"files": [f(src)], "angle": 90, "ranges": "1"})
    doc = fitz.open(res["outputs"][0])
    assert doc[0].rotation == 90
    assert doc[1].rotation == 0
    doc.close()


def test_crop(outdir):
    src = make_pdf(outdir / "c.pdf", 1)
    res = organize.crop(Ctx(), {"files": [f(src)], "top_mm": 10, "bottom_mm": 10,
                                "left_mm": 10, "right_mm": 10})
    doc = fitz.open(res["outputs"][0])
    assert doc[0].rect.width < 595
    doc.close()


def test_extract_and_organize(outdir):
    src = make_pdf(outdir / "e.pdf", 4)
    res = organize.extract_pages(Ctx(), {"files": [f(src)], "ranges": "1,3"})
    doc = fitz.open(res["outputs"][0])
    assert doc.page_count == 2
    doc.close()

    plan = [{"page": 2, "rotation": 90}, {"page": 0, "rotation": 0}, {"page": -1, "rotation": 0}]
    res2 = organize.organize(Ctx(), {"files": [f(src)], "plan": plan})
    doc2 = fitz.open(res2["outputs"][0])
    assert doc2.page_count == 3
    assert "Sayfa 3" in doc2[0].get_text()
    assert doc2[0].rotation == 90
    assert doc2[2].get_text().strip() == ""  # boş sayfa
    doc2.close()


def test_insert_blank(outdir):
    src = make_pdf(outdir / "ib.pdf", 2)
    res = organize.insert_blank(Ctx(), {"files": [f(src)], "position": 2, "count": 2})
    doc = fitz.open(res["outputs"][0])
    assert doc.page_count == 4
    doc.close()


# ---------------- dönüşümler ----------------
def test_pdf_to_images_and_back(outdir):
    src = make_pdf(outdir / "im.pdf", 2)
    res = convert_from.pdf_to_images(Ctx(), {"files": [f(src)], "format": "png", "dpi": 72})
    assert len(res["outputs"]) == 2
    assert all(Path(o).exists() for o in res["outputs"])

    imgs = [f(p) for p in res["outputs"]]
    res2 = convert_to.images_to_pdf(Ctx(), {"files": imgs, "page_size": "a4"})
    doc = fitz.open(res2["outputs"][0])
    assert doc.page_count == 2
    doc.close()


def test_pdf_to_text_and_markdown(outdir):
    src = make_pdf(outdir / "t.pdf", 2)
    res = convert_from.pdf_to_text(Ctx(), {"files": [f(src)], "format": "txt"})
    content = Path(res["outputs"][0]).read_text(encoding="utf-8")
    assert "Sayfa 1" in content

    res_md = convert_from.pdf_to_text(Ctx(), {"files": [f(src)], "format": "md"})
    md = Path(res_md["outputs"][0]).read_text(encoding="utf-8")
    assert "Sayfa" in md


def test_pdf_to_word(outdir):
    src = make_pdf(outdir / "w.pdf", 1)
    res = convert_from.pdf_to_word(Ctx(), {"files": [f(src)]})
    out = Path(res["outputs"][0])
    assert out.suffix == ".docx" and out.stat().st_size > 0


def test_pdf_to_excel(outdir):
    src = make_pdf(outdir / "x.pdf", 1)
    res = convert_from.pdf_to_excel(Ctx(), {"files": [f(src)]})
    from openpyxl import load_workbook

    wb = load_workbook(res["outputs"][0])
    assert "Metin_Notlari" in wb.sheetnames  # tablosuz metin nota düşer


def test_pdf_to_pptx(outdir):
    src = make_pdf(outdir / "p.pdf", 2)
    res = convert_from.pdf_to_pptx(Ctx(), {"files": [f(src)], "dpi": 72})
    from pptx import Presentation

    prs = Presentation(res["outputs"][0])
    assert len(prs.slides) == 2


def test_pdf_to_html_and_epub(outdir):
    src = make_pdf(outdir / "h.pdf", 1)
    res = convert_from.pdf_to_html(Ctx(), {"files": [f(src)]})
    assert "<html" in Path(res["outputs"][0]).read_text(encoding="utf-8").lower()

    res2 = convert_from.pdf_to_epub(Ctx(), {"files": [f(src)]})
    assert Path(res2["outputs"][0]).stat().st_size > 0


def test_markdown_to_pdf(outdir):
    md = outdir / "belge.md"
    md.write_text("# Başlık\n\nMerhaba **dünya**. Türkçe karakterler: ğüşiöç\n", encoding="utf-8")
    res = convert_to.html_to_pdf(Ctx(), {"files": [f(md)]})
    doc = fitz.open(res["outputs"][0])
    assert doc.page_count >= 1
    doc.close()


def test_txt_to_pdf_fallback(outdir, monkeypatch):
    """LibreOffice/MS Office yokken .txt yerel motorla dönüşmeli."""
    from app.backend.tools import convert_to as c2

    monkeypatch.setattr(c2, "find_binary", lambda name: None)
    monkeypatch.setattr(c2, "has_ms_word", lambda: False)
    txt = outdir / "not.txt"
    txt.write_text("Satır 1\nSatır 2\n" * 100, encoding="utf-8")
    res = c2.office_to_pdf(Ctx(), {"files": [f(txt)]})
    doc = fitz.open(res["outputs"][0])
    assert doc.page_count >= 1
    doc.close()


def _make_udf(path: Path, lines: list[tuple[str, str, bool]]) -> Path:
    """Sentetik UYAP UDF üretir: lines = [(metin, hizalama_kodu, bold)]"""
    full_text = "\n".join(t for t, _, _ in lines)
    paras, offset = [], 0
    for text, align, bold in lines:
        paras.append(
            f'<paragraph Alignment="{align}">'
            f'<content startOffset="{offset}" length="{len(text)}"'
            + (' bold="true"' if bold else "")
            + "/></paragraph>"
        )
        offset += len(text) + 1  # +1 = satır sonu karakteri
    xml = (
        "<?xml version='1.0' encoding='UTF-8'?>"
        "<template format_id='1.8'>"
        f"<content><![CDATA[{full_text}]]></content>"
        f"<elements resolver='hvl-default'>{''.join(paras)}</elements>"
        "</template>"
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("content.xml", xml.encode("utf-8"))
    return path


def test_udf_to_pdf(outdir):
    udf = _make_udf(outdir / "karar.udf", [
        ("T.C. ANKARA 1. ASLİYE HUKUK MAHKEMESİ", "1", True),
        ("Esas No: 2024/123", "0", False),
        ("Türkçe karakter denetimi: ğüşıöçİĞÜŞÖÇ", "3", False),
    ])
    res = convert_to.udf_to_pdf(Ctx(), {"files": [f(udf)]})
    doc = fitz.open(res["outputs"][0])
    text = "".join(doc[i].get_text() for i in range(doc.page_count))
    doc.close()
    assert "ANKARA" in text
    assert "2024/123" in text
    assert "ğüşıöç" in text  # Türkçe glifler gömülü fontla korunmalı


def test_pdf_to_udf_roundtrip(outdir):
    """PDF → UDF çıktısı, kendi UDF parser'ımızla geri okunup doğrulanır."""
    src = outdir / "kaynak.pdf"
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((72, 100), "MAHKEME KARARI", fontsize=16, fontname="hebo")  # kalın
    # Türkçe glifler (ğ ş ı) Base-14 fontlarda yok — gerçek PDF'lerdeki gibi TTF göm
    page.insert_font(fontname="artr", fontfile=r"C:\Windows\Fonts\arial.ttf")
    page.insert_text((72, 160), "Türkçe içerik: ğüşıöçİĞÜŞÖÇ sayfa metni.",
                     fontsize=11, fontname="artr")
    doc.save(src)
    doc.close()

    res = convert_from.pdf_to_udf(Ctx(), {"files": [f(src)]})
    out = Path(res["outputs"][0])
    assert out.suffix == ".udf"
    with zipfile.ZipFile(out) as zf:
        assert "content.xml" in zf.namelist()

    from app.backend.tools.convert_to import _parse_udf

    paras = _parse_udf(out)
    text = "".join(r["text"] for p in paras for r in p["runs"])
    assert "MAHKEME KARARI" in text
    assert "ğüşıöç" in text
    assert any(r["bold"] for p in paras for r in p["runs"])  # hebo → bold korunmalı


def test_pdf_to_udf_no_text_layer(outdir):
    """Metin katmansız (taranmış benzeri) PDF, OCR'a yönlendiren hata vermeli."""
    from app.backend.errors import NoTextLayerError

    src = outdir / "bos.pdf"
    doc = fitz.open()
    doc.new_page()
    doc.save(src)
    doc.close()
    with pytest.raises(NoTextLayerError):
        convert_from.pdf_to_udf(Ctx(), {"files": [f(src)]})


def test_udf_corrupt(outdir):
    bad = outdir / "bozuk.udf"
    bad.write_bytes(b"bu bir zip degil")
    with pytest.raises(CorruptPdfError):
        convert_to.udf_to_pdf(Ctx(), {"files": [f(bad)]})


def test_udf_fallback_without_elements(outdir):
    """elements ağacı yoksa düz metin satırlarına düşmeli."""
    xml = ("<?xml version='1.0' encoding='UTF-8'?><template>"
           "<content><![CDATA[Satır bir\nSatır iki]]></content></template>")
    udf = outdir / "duz.udf"
    with zipfile.ZipFile(udf, "w") as zf:
        zf.writestr("content.xml", xml.encode("utf-8"))
    res = convert_to.udf_to_pdf(Ctx(), {"files": [f(udf)]})
    doc = fitz.open(res["outputs"][0])
    assert "bir" in doc[0].get_text()
    doc.close()


def test_office_missing_dependency(outdir, monkeypatch):
    from app.backend.tools import convert_to as c2

    monkeypatch.setattr(c2, "find_binary", lambda name: None)
    monkeypatch.setattr(c2, "has_ms_word", lambda: False)
    docx = outdir / "belge.docx"
    docx.write_bytes(b"PK\x03\x04 sahte docx")
    with pytest.raises(MissingDependencyError):
        c2.office_to_pdf(Ctx(), {"files": [f(docx)]})


# ---------------- optimizasyon ----------------
def test_compress_local_engine(outdir):
    src = outdir / "buyuk.pdf"
    doc = fitz.open()
    import io

    from PIL import Image

    img = Image.new("RGB", (2000, 2000), (120, 30, 30))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    for _ in range(2):
        page = doc.new_page(width=595, height=842)
        page.insert_image(fitz.Rect(36, 36, 559, 806), stream=buf.getvalue())
    doc.save(src)
    doc.close()

    res = optimize.compress(Ctx(), {"files": [f(src)], "profile": "extreme",
                                    "force_local_engine": True})
    assert Path(res["outputs"][0]).stat().st_size < src.stat().st_size


def test_repair(outdir):
    src = make_pdf(outdir / "saglam.pdf", 2)
    data = src.read_bytes()
    broken = outdir / "bozuk.pdf"
    broken.write_bytes(data[:-120])  # xref kuyruğunu kes
    res = optimize.repair(Ctx(), {"files": [f(broken)]})
    doc = fitz.open(res["outputs"][0])
    assert doc.page_count >= 1
    doc.close()


def test_linearize(outdir):
    src = make_pdf(outdir / "lin.pdf", 2)
    res = optimize.linearize(Ctx(), {"files": [f(src)]})
    assert Path(res["outputs"][0]).exists()


def test_pdfa_missing_ghostscript(outdir, monkeypatch):
    from app.backend.tools import optimize as opt

    monkeypatch.setattr(opt, "find_binary", lambda name: None)
    src = make_pdf(outdir / "pa.pdf", 1)
    with pytest.raises(MissingDependencyError):
        opt.to_pdfa(Ctx(), {"files": [f(src)]})


# ---------------- güvenlik ----------------
def test_protect_unlock_cycle(outdir):
    src = make_pdf(outdir / "gizli.pdf", 2)
    res = security.protect(Ctx(), {"files": [f(src)], "user_password": "sifre123",
                                   "encryption": "aes-256", "restrict_copy": True})
    locked = res["outputs"][0]

    with pytest.raises(EncryptedPdfError):
        open_pdf(locked)
    doc = open_pdf(locked, "sifre123")
    assert doc.page_count == 2
    doc.close()

    res2 = security.unlock(Ctx(), {"files": [f(locked)], "unlock_password": "sifre123"})
    doc2 = fitz.open(res2["outputs"][0])
    assert not doc2.needs_pass
    doc2.close()

    with pytest.raises((WrongPasswordError, EncryptedPdfError)):
        security.unlock(Ctx(), {"files": [f(locked)], "unlock_password": "yanlis"})


def test_redact_removes_text(outdir):
    src = make_pdf(outdir / "kisisel.pdf", 1)
    res = security.redact(Ctx(), {"files": [f(src)], "terms": "Gizli veri",
                                  "presets": ["tckn"]})
    doc = fitz.open(res["outputs"][0])
    text = doc[0].get_text()
    assert "Gizli veri" not in text
    assert "12345678901" not in text  # TCKN preseti de silmiş olmalı
    doc.close()
    assert res["redacted_count"] >= 1


def test_redact_not_found(outdir):
    src = make_pdf(outdir / "temiz.pdf", 1)
    with pytest.raises(PdfToolError):
        security.redact(Ctx(), {"files": [f(src)], "terms": "boyle bir metin yok"})


def test_watermark(outdir):
    src = make_pdf(outdir / "wm.pdf", 1)
    res = security.watermark(Ctx(), {"files": [f(src)], "text": "GIZLI",
                                     "opacity": 0.2, "angle": 45})
    doc = fitz.open(res["outputs"][0])
    assert "GIZLI" in doc[0].get_text()
    doc.close()


def test_page_numbers_and_bates(outdir):
    src = make_pdf(outdir / "pn.pdf", 3)
    res = security.page_numbers(Ctx(), {"files": [f(src)], "format": "{n} / {total}"})
    doc = fitz.open(res["outputs"][0])
    assert "1 / 3" in doc[0].get_text()
    doc.close()

    res2 = security.page_numbers(Ctx(), {"files": [f(src)], "format": "{bates}",
                                         "bates_prefix": "DAVA-", "start": 100})
    doc2 = fitz.open(res2["outputs"][0])
    assert "DAVA-000100" in doc2[0].get_text()
    doc2.close()


def test_sign_image(outdir):
    from PIL import Image

    sig = outdir / "imza.png"
    Image.new("RGBA", (300, 100), (10, 10, 120, 255)).save(sig)
    src = make_pdf(outdir / "sozlesme.pdf", 2)
    res = security.sign(Ctx(), {"files": [f(src)], "mode": "image",
                                "image_path": str(sig), "page": 2})
    doc = fitz.open(res["outputs"][0])
    assert len(doc[1].get_images()) == 1
    doc.close()


# ---------------- akıllı araçlar ----------------
def test_compare_identical_and_different(outdir):
    a = make_pdf(outdir / "v1.pdf", 2)
    same = make_pdf(outdir / "v1_kopya.pdf", 2)
    res = smart.compare(Ctx(), {"files": [f(a), f(same)], "dpi": 60})
    assert res["identical"] is True

    b = make_pdf(outdir / "v2.pdf", 2, "Degisti")
    res2 = smart.compare(Ctx(), {"files": [f(a), f(b)], "dpi": 60})
    assert res2["identical"] is False
    assert len(res2["diff_pages"]) == 2


def test_metadata_edit_and_clean(outdir):
    src = make_pdf(outdir / "m.pdf", 1)
    res = smart.edit_metadata(Ctx(), {"files": [f(src)], "title": "Yeni Başlık",
                                      "author": "Test Yazar"})
    doc = fitz.open(res["outputs"][0])
    assert doc.metadata["title"] == "Yeni Başlık"
    doc.close()

    res2 = smart.edit_metadata(Ctx(), {"files": [f(src)], "clean_all": True})
    doc2 = fitz.open(res2["outputs"][0])
    assert not doc2.metadata.get("title")
    assert not doc2.metadata.get("producer")
    doc2.close()


def test_ocr_missing_tesseract(outdir, monkeypatch):
    from app.backend.tools import ocr as ocr_mod

    monkeypatch.setattr(ocr_mod, "find_binary", lambda name: None)
    src = make_pdf(outdir / "scan.pdf", 1)
    with pytest.raises(MissingDependencyError):
        ocr_mod.searchable_pdf(Ctx(), {"files": [f(src)]})


# ---------------- iş kuyruğu ----------------
def test_job_manager_completes_and_fails(outdir):
    import time

    from app.backend.jobs import JobManager

    mgr = JobManager()
    ok = mgr.submit("test", lambda ctx, p: {"outputs": ["x"]}, {})
    bad = mgr.submit("test", lambda ctx, p: (_ for _ in ()).throw(ValueError("boom")), {})
    deadline = time.time() + 10
    while time.time() < deadline and (
        ok.status not in ("completed", "failed") or bad.status not in ("completed", "failed")
    ):
        time.sleep(0.05)
    assert ok.status == "completed" and ok.result == {"outputs": ["x"]}
    assert bad.status == "failed" and bad.error["code"] == "internal_error"


def test_job_cancel(outdir):
    import time

    from app.backend.jobs import JobManager

    mgr = JobManager()

    def slow(ctx, p):
        for _ in range(200):
            ctx.checkpoint()
            time.sleep(0.02)
        return {}

    job = mgr.submit("slow", slow, {})
    time.sleep(0.2)
    assert mgr.cancel(job.id)
    deadline = time.time() + 10
    while time.time() < deadline and job.status != "cancelled":
        time.sleep(0.05)
    assert job.status == "cancelled"


# ---------------- önizleme (thumbnail) ----------------
def _png_width(data: bytes) -> int:
    from PIL import Image

    im = Image.open(io.BytesIO(data))
    assert im.format == "PNG"
    return im.width


def test_thumbnail_pdf_pages(tmp_path):
    src = make_pdf(tmp_path / "belge.pdf", pages=3)
    assert preview.page_count(str(src)) == {
        "page_count": 3, "needs_password": False, "kind": "pdf",
    }
    assert _png_width(preview.render_thumbnail(str(src), 0, 160)) == 160
    assert _png_width(preview.render_thumbnail(str(src), 2, 240)) == 240
    with pytest.raises(PdfToolError):
        preview.render_thumbnail(str(src), 9, 160)


def test_thumbnail_images(tmp_path):
    from PIL import Image

    wide = tmp_path / "genis.png"
    Image.new("RGB", (800, 400), (10, 90, 180)).save(wide)
    assert _png_width(preview.render_thumbnail(str(wide), 0, 200)) == 200
    # küçük görsel büyütülmez
    small = tmp_path / "kucuk.png"
    Image.new("RGB", (60, 60)).save(small)
    assert _png_width(preview.render_thumbnail(str(small), 0, 400)) == 60
    # CMYK ve palet modları PNG'ye çevrilir
    cmyk = tmp_path / "cmyk.jpg"
    Image.new("CMYK", (300, 200)).save(cmyk)
    assert _png_width(preview.render_thumbnail(str(cmyk), 0, 150)) == 150

    info = preview.page_count(str(wide))
    assert info["kind"] == "image" and (info["width"], info["height"]) == (800, 400)


def test_thumbnail_cache_is_password_scoped(tmp_path):
    """Parolayla üretilen önizleme, parolasız isteğe önbellekten servis edilmemeli."""
    src = make_pdf(tmp_path / "acik.pdf", pages=1)
    locked = tmp_path / "kilitli.pdf"
    doc = fitz.open(src)
    doc.save(locked, encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="parola")
    doc.close()

    assert _png_width(preview.render_thumbnail(str(locked), 0, 170, "parola")) == 170
    with pytest.raises(EncryptedPdfError):
        preview.render_thumbnail(str(locked), 0, 170)


def test_previewable_extensions():
    assert preview.is_previewable("a.PDF") and preview.is_previewable("b.JPEG")
    assert not preview.is_previewable("c.docx")
    assert ".pdf" in preview.PREVIEW_EXTS and ".png" in preview.PREVIEW_EXTS


# ---------------- kısayollar ----------------
@pytest.fixture()
def fake_shortcut_dirs(tmp_path, monkeypatch):
    """Kısayol konumlarını tmp'ye yönlendirir — gerçek Masaüstü'ne dokunulmaz."""
    desktop = tmp_path / "Masaustu"
    programs = tmp_path / "Programlar"
    desktop.mkdir()
    programs.mkdir()
    monkeypatch.setitem(shortcuts.LOCATIONS, "desktop", lambda: desktop)
    monkeypatch.setitem(shortcuts.LOCATIONS, "start_menu", lambda: programs)
    return desktop, programs


@pytest.mark.skipif(not shortcuts.IS_WINDOWS, reason="kısayollar yalnızca Windows'ta")
def test_shortcut_create_read_remove(fake_shortcut_dirs):
    desktop, _ = fake_shortcut_dirs
    assert shortcuts.exists("desktop") is False

    path = shortcuts.create("desktop")
    assert path.is_file() and path.parent == desktop
    assert shortcuts.exists("desktop") is True
    # .lnk gerçekten uygulamayı gösteriyor mu?
    expected = Path(shortcuts.launch_target()[0]).resolve()
    assert Path(shortcuts.read_link_target(path)).resolve() == expected

    shortcuts.create("desktop")  # tekrar oluşturma çoğaltmaz
    assert len(list(desktop.glob("*.lnk"))) == 1

    assert shortcuts.remove("desktop") is True
    assert shortcuts.exists("desktop") is False
    assert shortcuts.remove("desktop") is False


@pytest.mark.skipif(not shortcuts.IS_WINDOWS, reason="kısayollar yalnızca Windows'ta")
def test_shortcut_does_not_delete_foreign_link(fake_shortcut_dirs):
    """Aynı isimde başka uygulamaya ait kısayol varsa silinmemeli."""
    desktop, _ = fake_shortcut_dirs
    foreign = desktop / f"{shortcuts.SHORTCUT_NAME}.lnk"
    other = Path(os.environ["WINDIR"]) / "System32" / "notepad.exe"
    shortcuts._write_link(foreign, str(other), "", str(other.parent), str(other))

    with pytest.raises(shortcuts.ShortcutError):
        shortcuts.remove("desktop")
    assert foreign.is_file()


@pytest.mark.skipif(not shortcuts.IS_WINDOWS, reason="kısayollar yalnızca Windows'ta")
def test_shortcut_apply_touches_only_named_locations(fake_shortcut_dirs):
    desktop, programs = fake_shortcut_dirs
    result = shortcuts.apply({"desktop": True, "start_menu": True})
    assert result["desktop"] and result["start_menu"] and "errors" not in result

    result = shortcuts.apply({"desktop": False})   # start_menu'ye dokunulmamalı
    assert result["desktop"] is False
    assert result["start_menu"] is True
    assert len(list(programs.glob("*.lnk"))) == 1


def test_shortcut_unknown_location_rejected():
    with pytest.raises(shortcuts.ShortcutError):
        shortcuts.shortcut_path("telefon")


def test_shortcut_launch_target_is_runnable():
    target, _args, workdir, icon = shortcuts.launch_target()
    assert Path(target).is_file()
    assert Path(workdir).is_dir()
    assert Path(icon.split(",")[0]).is_file()

# ---------------- dosya adı / uzantı güvenliği ----------------
@pytest.mark.parametrize(("given", "suffix", "expected"), [
    ("Albumum", ".pdf", "Albumum"),
    ("Albumum.pdf", ".pdf", "Albumum"),            # çift uzantı üretilmez
    ("Albumum.PDF", ".pdf", "Albumum"),
    ("Rapor: 2024/Q1?", ".pdf", "Rapor 2024 Q1"),  # Windows'ta yasak karakterler
    ("CON", ".pdf", "_CON"),                       # ayrılmış aygıt adı
    ("Rapor. ", ".pdf", "Rapor"),                  # Windows sondaki nokta/boşluğu siler
    ("   ", ".pdf", "cikti"),
    (".pdf", ".pdf", "cikti"),
    ("..", ".pdf", "cikti"),
    ("rapor.v2", ".pdf", "rapor.v2"),              # uzantı olmayan nokta korunur
])
def test_safe_stem(given, suffix, expected):
    assert safe_stem(given, suffix) == expected


def test_safe_stem_truncates_long_names():
    assert len(safe_stem("A" * 400, ".pdf")) == 120


@pytest.mark.parametrize("evil", ["..\\..\\kacan", "C:/Windows/evil", "..",
                                  "....", "\\\\sunucu\\pay\\x"])
def test_output_never_escapes_directory(tmp_path, evil):
    """Kullanıcının yazdığı ad çıktıyı seçilen klasörün dışına taşıyamaz."""
    out = unique_output_path(tmp_path, evil, ".pdf")
    assert out.parent.resolve() == tmp_path.resolve()


def test_tool_output_name_with_forbidden_chars(tmp_path):
    """Yasak karakterli çıktı adı ham OSError yerine temizlenmiş dosya üretir."""
    srcs = [f(make_pdf(tmp_path / f"a{i}.pdf", pages=1)) for i in range(2)]
    res = organize.merge(Ctx(), {"files": srcs, "output_dir": str(tmp_path / "out"),
                                 "output_name": "Birlesik: 2024/rapor"})
    out = Path(res["outputs"][0])
    assert out.is_file() and out.name == "Birlesik 2024 rapor.pdf"


def test_tool_output_name_no_double_extension(tmp_path):
    srcs = [f(make_pdf(tmp_path / f"b{i}.pdf", pages=1)) for i in range(2)]
    res = organize.merge(Ctx(), {"files": srcs, "output_dir": str(tmp_path / "out"),
                                 "output_name": "Rapor.pdf"})
    assert Path(res["outputs"][0]).name == "Rapor.pdf"


# --- Farklı Kaydet: kullanıcı uzantıyı silerse dosya açılamaz hale gelirdi ---
def test_savecopy_restores_missing_extension(tmp_path):
    src = make_pdf(tmp_path / "kaynak.pdf", pages=1)
    dest = tmp_path / "benim dosyam"          # kullanıcı uzantıyı sildi
    result = server.save_copy(server.SaveCopyRequest(src=str(src), dest=str(dest)))
    final = Path(result["path"])
    assert final.name == "benim dosyam.pdf"
    assert final.is_file() and final.stat().st_size == src.stat().st_size
    assert not dest.exists()                   # uzantısız dosya bırakılmadı


def test_savecopy_keeps_explicit_extension(tmp_path):
    src = make_pdf(tmp_path / "kaynak2.pdf", pages=1)
    dest = tmp_path / "secilen ad.pdf"
    result = server.save_copy(server.SaveCopyRequest(src=str(src), dest=str(dest)))
    assert Path(result["path"]).name == "secilen ad.pdf"


def test_savecopy_does_not_overwrite_when_extension_added(tmp_path):
    """Uzantıyı biz eklediysek kaydetme penceresi 'üzerine yaz' onayı almamıştır."""
    src = make_pdf(tmp_path / "kaynak3.pdf", pages=1)
    victim = tmp_path / "onemli.pdf"
    victim.write_bytes(b"ONEMLI VERI")
    result = server.save_copy(server.SaveCopyRequest(src=str(src),
                                                     dest=str(tmp_path / "onemli")))
    assert victim.read_bytes() == b"ONEMLI VERI"
    assert Path(result["path"]).name != "onemli.pdf"
    assert Path(result["path"]).is_file()


def test_save_dialog_filter_is_parseable():
    """Kaydetme penceresine verilen süzgeci pywebview ayrıştırabilmeli;
    aksi halde diyalog 'Tüm dosyalar' ile açılır ve uzantı yeniden kaybolur."""
    from webview.util import parse_file_type

    for ext in ("pdf", "png", "docx", "xlsx", "zip", "epub"):
        _desc, pattern = parse_file_type(f"{ext.upper()} dosyası (*.{ext})")
        assert pattern == f"*.{ext}"


def test_savecopy_name_with_dot_keeps_real_extension(tmp_path):
    """'Tatil 14.11.36' gibi noktalı adlarda Windows noktadan sonrasını uzantı
    sanar ve .pdf eklemez; dosya açılamaz hale gelirdi."""
    src = make_pdf(tmp_path / "kaynak4.pdf", pages=1)
    result = server.save_copy(server.SaveCopyRequest(
        src=str(src), dest=str(tmp_path / "Tatil 14.11.36")))
    final = Path(result["path"])
    assert final.name == "Tatil 14.11.36.pdf"
    assert final.is_file()


def test_savecopy_accepts_equivalent_suffix(tmp_path):
    """.jpg çıktısı .jpeg olarak kaydedilmek istenirse ikinci uzantı eklenmez."""
    from PIL import Image

    src = tmp_path / "sayfa.jpg"
    Image.new("RGB", (60, 60), (10, 20, 30)).save(src)
    result = server.save_copy(server.SaveCopyRequest(
        src=str(src), dest=str(tmp_path / "resim.jpeg")))
    assert Path(result["path"]).name == "resim.jpeg"


def test_savecopy_fixes_wrong_extension(tmp_path):
    """PDF çıktısı yanlışlıkla .txt olarak kaydedilirse gerçek uzantı eklenir."""
    src = make_pdf(tmp_path / "kaynak5.pdf", pages=1)
    result = server.save_copy(server.SaveCopyRequest(
        src=str(src), dest=str(tmp_path / "rapor.txt")))
    assert Path(result["path"]).name == "rapor.txt.pdf"


# ---------------------------------------------------------------------------
# Sürükle-bırak: WebView2 bırakılan dosyanın disk yolunu JS'e vermez, arayüz de
# içeriği /api/upload'a aktarır. Bu uç bozulursa sürükle-bırak tümüyle çöker.
# ---------------------------------------------------------------------------
class _FakeUpload:
    """server.upload_dropped için gövdeyi parça parça veren minik Request."""

    def __init__(self, data: bytes, chunk: int = 4096):
        self._chunks = [data[i:i + chunk] for i in range(0, len(data), chunk)] or []

    async def stream(self):
        for c in self._chunks:
            yield c


def _upload(data: bytes, name: str):
    import asyncio

    return asyncio.run(server.upload_dropped(_FakeUpload(data), name=name))


def test_dropped_file_is_written_with_original_name(tmp_path):
    """Çıktı adları girdi adından türetiliyor: bırakılan dosyanın adı korunmalı."""
    data = b"PK\x03\x04" + b"docx icerigi" * 500
    result = _upload(data, "Rapor Taslagi.docx")
    written = Path(result["path"])
    try:
        assert written.name == "Rapor Taslagi.docx"
        assert result["size"] == len(data)
        assert written.read_bytes() == data
    finally:
        shutil.rmtree(written.parent, ignore_errors=True)


def test_dropped_file_path_cannot_escape_temp_dir():
    from app.backend.tempfiles import APP_TEMP_ROOT, dropped_file_path

    for evil in ["../../../hack.docx", r"..\..\hack.docx", "C:/Windows/System32/evil.dll"]:
        p = dropped_file_path(evil)
        try:
            assert p.parent.parent.resolve() == APP_TEMP_ROOT.resolve()
            assert ".." not in p.parts
        finally:
            shutil.rmtree(p.parent, ignore_errors=True)


def test_dropped_file_reserved_name_is_usable():
    """CON.docx gibi adlar Windows'ta açılamaz; ad kullanılabilir hale gelmeli."""
    from app.backend.tempfiles import dropped_file_path

    p = dropped_file_path("CON.docx")
    try:
        assert p.name == "_CON.docx"
        p.write_bytes(b"x")
        assert p.is_file()
    finally:
        shutil.rmtree(p.parent, ignore_errors=True)


def test_same_named_drops_do_not_overwrite_each_other():
    a = _upload(b"birinci", "ayni.pdf")
    b = _upload(b"ikinci", "ayni.pdf")
    try:
        assert a["path"] != b["path"]
        assert Path(a["path"]).read_bytes() == b"birinci"
        assert Path(b["path"]).read_bytes() == b"ikinci"
    finally:
        for r in (a, b):
            shutil.rmtree(Path(r["path"]).parent, ignore_errors=True)


def test_empty_drop_is_rejected_and_leaves_no_file():
    """Klasör bırakıldığında gövde boş gelir: 0 baytlık dosya bırakılmamalı."""
    from app.backend.tempfiles import APP_TEMP_ROOT

    before = set(APP_TEMP_ROOT.glob("drop-*"))
    with pytest.raises(HTTPException) as exc:
        _upload(b"", "Belgelerim")
    assert exc.value.detail["code"] == "empty_file"
    assert set(APP_TEMP_ROOT.glob("drop-*")) == before


def test_nameless_drop_is_rejected():
    with pytest.raises(HTTPException) as exc:
        _upload(b"veri", "   ")
    assert exc.value.detail["code"] == "invalid_name"


def test_oversized_drop_is_rejected_and_cleaned(monkeypatch):
    from app.backend.tempfiles import APP_TEMP_ROOT

    monkeypatch.setattr(server, "MAX_UPLOAD_BYTES", 1024)
    before = set(APP_TEMP_ROOT.glob("drop-*"))
    with pytest.raises(HTTPException) as exc:
        _upload(b"a" * 5000, "buyuk.pdf")
    assert exc.value.detail["code"] == "file_too_large"
    assert set(APP_TEMP_ROOT.glob("drop-*")) == before   # yarım dosya kalmadı


def test_dropped_file_is_accepted_by_job_endpoint(tmp_path):
    """Uçtan uca güvence: bırakılan dosyanın yolu iş oluşturmada geçerli olmalı."""
    src = make_pdf(tmp_path / "kaynak.pdf", pages=2)
    result = _upload(src.read_bytes(), "Bırakılan Belge.pdf")
    dropped = Path(result["path"])
    try:
        info = server.pdf_info(str(dropped), "")
        assert info["page_count"] == 2
        job = server.create_job(server.JobRequest(
            tool_id="split", files=[{"path": str(dropped), "password": ""}],
            params={"mode": "each", "output_dir": str(tmp_path / "cikti")}))
        assert job["tool_id"] == "split"
    finally:
        shutil.rmtree(dropped.parent, ignore_errors=True)


def test_sweep_dropped_removes_only_stale_copies():
    from app.backend import tempfiles as tf

    fresh = _upload(b"yeni", "yeni.pdf")
    stale = _upload(b"eski", "eski.pdf")
    stale_dir = Path(stale["path"]).parent
    os.utime(stale_dir, (0, 0))          # 1970 → kesinlikle bayat
    try:
        tf.sweep_dropped()
        assert not stale_dir.exists()
        assert Path(fresh["path"]).is_file()
    finally:
        shutil.rmtree(Path(fresh["path"]).parent, ignore_errors=True)
        shutil.rmtree(stale_dir, ignore_errors=True)
