"""Geçici dosya yönetimi.

Şartname §4.3: işlem sırasında oluşan ara dosyalar, işlem başarılı ya da
başarısız olsun her durumda try/finally ile silinir. Uygulama açılışında
önceki oturumlardan kalan artıklar süpürülür.
"""
from __future__ import annotations

import contextlib
import shutil
import tempfile
import time
import uuid
from pathlib import Path

APP_TEMP_ROOT = Path(tempfile.gettempdir()) / "pdf-master-pro"
THUMB_CACHE_DIR = APP_TEMP_ROOT / "thumb-cache"
MAX_CACHE_AGE_SECONDS = 24 * 3600
MAX_CACHE_BYTES = 512 * 1024 * 1024  # 512 MB disk önbellek üst sınırı


def ensure_dirs() -> None:
    APP_TEMP_ROOT.mkdir(parents=True, exist_ok=True)
    THUMB_CACHE_DIR.mkdir(parents=True, exist_ok=True)


def sweep_stale(max_age: int = MAX_CACHE_AGE_SECONDS) -> None:
    """Önceki oturumlardan kalan eski geçici dosyaları temizler."""
    ensure_dirs()
    now = time.time()
    for child in APP_TEMP_ROOT.iterdir():
        try:
            if child == THUMB_CACHE_DIR:
                continue
            if now - child.stat().st_mtime > max_age:
                if child.is_dir():
                    shutil.rmtree(child, ignore_errors=True)
                else:
                    child.unlink(missing_ok=True)
        except OSError:
            continue
    _trim_thumb_cache()


def _trim_thumb_cache() -> None:
    """Thumbnail önbelleğini boyut sınırında tutar (LRU: en eski erişim silinir)."""
    try:
        files = sorted(
            (f for f in THUMB_CACHE_DIR.iterdir() if f.is_file()),
            key=lambda f: f.stat().st_atime,
        )
        total = sum(f.stat().st_size for f in files)
        while files and total > MAX_CACHE_BYTES:
            f = files.pop(0)
            total -= f.stat().st_size
            f.unlink(missing_ok=True)
    except OSError:
        pass


@contextlib.contextmanager
def job_workspace(prefix: str = "job"):
    """Her iş için izole geçici dizin; blok bitince koşulsuz temizlenir."""
    ensure_dirs()
    workdir = APP_TEMP_ROOT / f"{prefix}-{uuid.uuid4().hex[:12]}"
    workdir.mkdir(parents=True, exist_ok=True)
    try:
        yield workdir
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def unique_output_path(directory: Path, stem: str, suffix: str) -> Path:
    """Var olan dosyanın üzerine yazmayan benzersiz çıktı yolu üretir."""
    directory.mkdir(parents=True, exist_ok=True)
    candidate = directory / f"{stem}{suffix}"
    counter = 1
    while candidate.exists():
        candidate = directory / f"{stem} ({counter}){suffix}"
        counter += 1
    return candidate
