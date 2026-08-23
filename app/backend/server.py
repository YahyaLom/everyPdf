"""Yerel API sunucusu — yalnızca 127.0.0.1'e bağlanır, dışarıya hiçbir veri çıkmaz.

Frontend (pywebview penceresi) bu API ile konuşur:
  GET  /api/tools            araç kataloğu + kategoriler
  GET  /api/settings         ayarlar        POST /api/settings  günceller
  GET  /api/deps             bağımlılık raporu
  POST /api/jobs             iş başlat      GET /api/jobs?ids=  durum (polling)
  POST /api/jobs/{id}/cancel|pause|resume
  GET  /api/pdf/info         sayfa sayısı   GET /api/thumb      thumbnail PNG
                                           (PDF ilk sayfa kapağı + görsel önizleme)
  POST /api/pdf/metadata     meta veri oku
  POST /api/upload           surukle-birak ile gelen dosyayi gecici klasore yazar
  POST /api/recent           son kullanılanlara ekle
  GET  /api/shortcuts        masaüstü/başlat menüsü kısayol durumu
  POST /api/shortcuts        kısayol oluştur/kaldır
"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import deps, settings, shortcuts
from .errors import PdfToolError
from .jobs import manager
from . import tempfiles
from .tempfiles import unique_output_path
from .tools import preview, smart
from .tools.registry import CATEGORIES, TOOLS, get_tool

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

app = FastAPI(title="PDF Master Pro", docs_url=None, redoc_url=None, openapi_url=None)


# ----------------------------- modeller -----------------------------
class JobRequest(BaseModel):
    tool_id: str
    files: list[dict] = []
    params: dict = {}


class SettingsUpdate(BaseModel):
    updates: dict


class MetadataRequest(BaseModel):
    path: str
    password: str = ""


class ShortcutRequest(BaseModel):
    desktop: bool | None = None
    start_menu: bool | None = None


class RecentEntry(BaseModel):
    name: str
    path: str
    tool: str
    size: int = 0
    ts: float = 0


# ----------------------------- yardımcılar -----------------------------
def _http_error(exc: PdfToolError, status: int = 400) -> HTTPException:
    return HTTPException(status_code=status, detail=exc.to_dict())


# ----------------------------- API -----------------------------
@app.get("/api/tools")
def list_tools():
    # preview_exts: arayüz, kuyrukta hangi dosyaların gerçek görselle
    # gösterilebileceğine bu listeye bakarak karar verir.
    return {
        "tools": [t.to_dict() for t in TOOLS],
        "categories": CATEGORIES,
        "preview_exts": preview.PREVIEW_EXTS,
    }


@app.get("/api/settings")
def get_settings():
    return settings.load()


@app.post("/api/settings")
def update_settings(body: SettingsUpdate):
    allowed = set(settings.DEFAULTS.keys())
    filtered = {k: v for k, v in body.updates.items() if k in allowed}
    return settings.save(filtered)


@app.get("/api/deps")
def dependency_report():
    return deps.dependency_report()


@app.post("/api/jobs")
def create_job(body: JobRequest):
    tool = get_tool(body.tool_id)
    if tool is None:
        raise HTTPException(404, detail={"code": "unknown_tool", "message": "Araç bulunamadı."})
    files = body.files or []
    if len(files) < tool.min_files:
        raise HTTPException(400, detail={
            "code": "not_enough_files",
            "message": f"Bu araç için en az {tool.min_files} dosya gerekli.",
        })
    for f in files:
        if not Path(f.get("path", "")).is_file():
            raise HTTPException(400, detail={
                "code": "file_not_found",
                "message": f"Dosya bulunamadı: {f.get('path', '?')}",
            })
    params = dict(body.params or {})
    params["files"] = files
    job = manager.submit(tool.id, tool.handler, params)
    return job.to_dict()


@app.get("/api/jobs")
def job_status(ids: str = Query(default="")):
    id_list = [i for i in ids.split(",") if i] or None
    return {"jobs": manager.snapshot(id_list)}


@app.post("/api/jobs/{job_id}/cancel")
def cancel_job(job_id: str):
    return {"ok": manager.cancel(job_id)}


@app.post("/api/jobs/{job_id}/pause")
def pause_job(job_id: str):
    return {"ok": manager.pause(job_id)}


@app.post("/api/jobs/{job_id}/resume")
def resume_job(job_id: str):
    return {"ok": manager.resume(job_id)}


@app.get("/api/pdf/info")
def pdf_info(path: str, password: str = ""):
    try:
        return preview.page_count(path, password)
    except PdfToolError as exc:
        if exc.code == "encrypted_pdf":
            return {"page_count": 0, "needs_password": True}
        raise _http_error(exc) from exc


@app.get("/api/thumb")
def thumbnail(path: str, page: int = 0, width: int = 160, password: str = ""):
    """PDF sayfası veya görsel için PNG önizleme (dosya türüne göre yönlendirilir)."""
    try:
        data = preview.render_thumbnail(path, page, width, password)
    except PdfToolError as exc:
        raise _http_error(exc) from exc
    return Response(content=data, media_type="image/png",
                    headers={"Cache-Control": "max-age=3600"})


@app.get("/api/pdf/thumb")
def pdf_thumbnail(path: str, page: int = 0, width: int = 160, password: str = ""):
    """Geriye dönük uyumluluk için /api/thumb takma adı."""
    return thumbnail(path, page, width, password)


@app.post("/api/pdf/metadata")
def pdf_metadata(body: MetadataRequest):
    try:
        class _NoopCtx:
            def progress(self, *a, **k): ...
            def checkpoint(self): ...

        return smart.read_metadata(_NoopCtx(), {"files": [{"path": body.path, "password": body.password}]})
    except PdfToolError as exc:
        raise _http_error(exc) from exc


# Sürükle-bırak ile gelen dosya için üst sınır: bunun üstü zaten RAM/disk
# darboğazına girer, kullanıcı "Dosya Seç" ile aynı dosyayı kopyalamadan verebilir.
MAX_UPLOAD_BYTES = 2 * 1024 ** 3


@app.post("/api/upload")
async def upload_dropped(request: Request, name: str = Query(default="")):
    """Sürükleyip bırakılan dosyayı geçici klasöre yazar, gerçek yolunu döndürür.

    WebView2 (pywebview 6) bırakılan dosyanın disk yolunu JS tarafına vermez;
    arayüz de bu yüzden dosyanın içeriğini buraya aktarır. Veri yereldedir:
    istek 127.0.0.1'e gider, dosya kullanıcının kendi geçici klasörüne yazılır
    ve tempfiles.sweep_dropped() ile süpürülür — dışarıya hiçbir şey çıkmaz.
    """
    import shutil

    if not name.strip():
        raise HTTPException(400, detail={"code": "invalid_name",
                                         "message": "Dosya adı alınamadı."})
    tempfiles.sweep_dropped()
    dest = tempfiles.dropped_file_path(name)
    written = 0
    try:
        with dest.open("wb") as fh:
            async for chunk in request.stream():
                written += len(chunk)
                if written > MAX_UPLOAD_BYTES:
                    raise ValueError("too_large")
                fh.write(chunk)
    except ValueError:
        shutil.rmtree(dest.parent, ignore_errors=True)
        raise HTTPException(400, detail={
            "code": "file_too_large",
            "message": "Dosya sürükleyerek almak için çok büyük "
                       f"({MAX_UPLOAD_BYTES // 1024 ** 3} GB üstü). "
                       "\"Dosya Seç\" ile ekleyin.",
        }) from None
    except OSError as exc:
        shutil.rmtree(dest.parent, ignore_errors=True)
        raise HTTPException(400, detail={
            "code": "upload_failed",
            "message": "Dosya geçici klasöre yazılamadı. Disk alanınızı kontrol edin.",
            "detail": str(exc),
        }) from exc
    if written == 0:
        # Klasör bırakıldığında ya da dosya okunamadığında gövde boş gelir
        shutil.rmtree(dest.parent, ignore_errors=True)
        raise HTTPException(400, detail={
            "code": "empty_file",
            "message": f"{name}: içerik okunamadı. Klasör yerine dosya bırakın.",
        })
    return {"path": str(dest), "name": dest.name, "size": written}


@app.post("/api/recent")
def add_recent(body: RecentEntry):
    settings.add_recent(body.model_dump())
    return {"ok": True}


@app.get("/api/shortcuts")
def shortcut_status():
    return shortcuts.status()


@app.post("/api/shortcuts")
def shortcut_apply(body: ShortcutRequest):
    """Yalnızca gövdede belirtilen konumlar değiştirilir; diğerlerine dokunulmaz."""
    desired = {k: v for k, v in body.model_dump().items() if v is not None}
    if not desired:
        return shortcuts.status()
    result = shortcuts.apply(desired)
    if not result.get("supported"):
        raise HTTPException(400, detail={
            "code": "shortcut_unsupported",
            "message": result.get("reason", "Kısayol bu sistemde oluşturulamıyor."),
        })
    return result


@app.get("/api/fileinfo")
def file_info(path: str):
    p = Path(path)
    if not p.exists():
        return {"exists": False, "name": p.name, "size": 0, "mtime": 0, "previewable": False}
    stat = p.stat() if p.is_file() else None
    return {
        "exists": True,
        "name": p.name,
        "size": stat.st_size if stat else 0,
        "mtime": stat.st_mtime if stat else 0,   # kuyrukta "tarihe göre sırala" için
        "previewable": preview.is_previewable(p),
    }


class SaveCopyRequest(BaseModel):
    src: str
    dest: str


# Aynı biçimin yaygın iki yazımı — biri diğerinin yerine kabul edilir
_EQUIVALENT_SUFFIXES = [
    {".jpg", ".jpeg"}, {".tif", ".tiff"}, {".htm", ".html"}, {".md", ".markdown"},
]


def _same_kind(dest_suffix: str, src_suffix: str) -> bool:
    """Hedef uzantısı kaynağınkiyle aynı dosya türünü mü gösteriyor?"""
    a, b = dest_suffix.lower(), src_suffix.lower()
    if a == b:
        return True
    return any(a in group and b in group for group in _EQUIVALENT_SUFFIXES)


@app.post("/api/savecopy")
def save_copy(body: SaveCopyRequest):
    """Farklı Kaydet: üretilen çıktıyı kullanıcının seçtiği konuma kopyalar.

    Kullanıcı kaydetme penceresinde adı yeniden yazıp uzantıyı silerse dosya
    Windows'ta açılamaz hale gelir; bu yüzden kaynağın uzantısı geri eklenir.
    """
    import shutil

    src, dest = Path(body.src), Path(body.dest)
    if not src.is_file():
        raise HTTPException(400, detail={"code": "file_not_found",
                                         "message": "Kaynak dosya bulunamadı."})
    if src.suffix and not _same_kind(dest.suffix, src.suffix):
        # Uzantı yok ("albumum") ya da adın içindeki nokta uzantı sanılmış
        # ("tatil.albumu"): her iki durumda da dosya Windows'ta açılamaz.
        dest = dest.with_name(dest.name + src.suffix)
        # Adı biz değiştirdiysek kaydetme penceresi "üzerine yaz" onayı almadı:
        # var olan bir dosyayı sessizce ezmemek için benzersiz ad seç.
        if dest.exists():
            dest = unique_output_path(dest.parent, dest.stem, dest.suffix)
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
    except OSError as exc:
        raise HTTPException(400, detail={
            "code": "copy_failed",
            "message": "Dosya bu konuma kaydedilemedi. Yazma izninizi kontrol edin.",
            "detail": str(exc),
        }) from exc
    return {"ok": True, "path": str(dest)}


@app.exception_handler(PdfToolError)
def pdf_error_handler(_, exc: PdfToolError):
    return JSONResponse(status_code=400, content={"detail": exc.to_dict()})


# ----------------------------- statik frontend -----------------------------
@app.get("/")
def index():
    return FileResponse(FRONTEND_DIR / "index.html")


app.mount("/", StaticFiles(directory=str(FRONTEND_DIR)), name="static")
