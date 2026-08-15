"""Motor testleri — gerçek PDF'ler üretilir, araçlar uçtan uca doğrulanır.

Kapsam (şartname Aşama 5):
- mutlu yol: merge, split, rotate, crop, extract, organize, images, text,
  compress, protect/unlock, watermark, page numbers, redact, metadata,
  repair, linearize, compare, excel, word, pptx, epub, html, img2pdf
- hata yolları: bozuk PDF, yanlış parola, geçersiz aralık, eksik bağımlılık
"""
from __future__ import annotations

import sys
import zipfile
from pathlib import Path

import fitz
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.backend import settings
from app.backend.errors import (
    CorruptPdfError,
    EncryptedPdfError,
    InvalidRangeError,
    MissingDependencyError,
    PdfToolError,
    WrongPasswordError,
)
from app.backend.pdfio import open_pdf, parse_page_range
from app.backend.tools import convert_from, convert_to, optimize, organize, security, smart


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
