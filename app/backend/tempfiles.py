"""Geçici dosya yönetimi.

Şartname §4.3: işlem sırasında oluşan ara dosyalar, işlem başarılı ya da
başarısız olsun her durumda try/finally ile silinir. Uygulama açılışında
önceki oturumlardan kalan artıklar süpürülür.
"""
from __future__ import annotations

import contextlib
import re
import shutil
import tempfile
import time
import uuid
from pathlib import Path

APP_TEMP_ROOT = Path(tempfile.gettempdir()) / "pdf-master-pro"
THUMB_CACHE_DIR = APP_TEMP_ROOT / "thumb-cache"
MAX_CACHE_AGE_SECONDS = 24 * 3600
MAX_CACHE_BYTES = 512 * 1024 * 1024  # 512 MB disk önbellek üst sınırı
DROP_PREFIX = "drop-"                # sürükle-bırak ile gelen dosyaların geçici kopyaları
MAX_DROP_AGE_SECONDS = 6 * 3600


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


def sweep_dropped(max_age: int = MAX_DROP_AGE_SECONDS) -> None:
    """Sürükle-bırak kopyalarından eskiyenleri siler.

    Uygulama günlerce açık kalabildiği için açılıştaki sweep_stale() tek başına
    yetmez; her yeni bırakmada ucuz bir temizlik yapılır.
    """
    ensure_dirs()
    now = time.time()
    for child in APP_TEMP_ROOT.glob(f"{DROP_PREFIX}*"):
        try:
            if now - child.stat().st_mtime > max_age:
                shutil.rmtree(child, ignore_errors=True)
        except OSError:
            continue


def dropped_file_path(filename: str) -> Path:
    """Sürükleyip bırakılan bir dosyanın yazılacağı geçici yolu üretir.

    WebView2 bırakılan dosyanın disk yolunu JS'e vermez; arayüz içeriği yerel
    sunucuya aktarır ve dosya buraya yazılır. Ad korunur (çıktı adları girdi
    adından türetiliyor), her dosya kendi klasörüne yazılır ki aynı adlı iki
    dosya birbirini ezmesin.
    """
    ensure_dirs()
    raw = Path(filename or "").name
    suffix = Path(raw).suffix
    # Uzantı da kullanıcı verisidir: yalnızca harf/rakam bırak, uzunluğu sınırla
    clean = re.sub(r"[^A-Za-z0-9]", "", suffix)[:12]
    suffix = f".{clean}" if clean else ""
    stem = safe_stem(Path(raw).stem, fallback="dosya")
    workdir = APP_TEMP_ROOT / f"{DROP_PREFIX}{uuid.uuid4().hex[:12]}"
    workdir.mkdir(parents=True, exist_ok=True)
    return workdir / f"{stem}{suffix}"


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


# Windows dosya adı kuralları: yasak karakterler + ayrılmış aygıt adları.
# Kullanıcının yazdığı çıktı adı buradan geçmezse dosya ya hiç oluşmaz
# (OSError) ya da beklenmedik bir yere/isimle yazılır.
_INVALID_NAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED_NAMES = frozenset(
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{i}" for i in range(1, 10)}
    | {f"LPT{i}" for i in range(1, 10)}
)
MAX_STEM_LENGTH = 120  # MAX_PATH (260) sınırına karşı güvenli pay


def safe_stem(name: str, suffix: str = "", fallback: str = "cikti") -> str:
    """Kullanıcıdan gelen çıktı adını Windows'ta güvenle yazılabilir hale getirir.

    - Yasak/kontrol karakterleri (klasör ayraçları dahil) boşluğa çevrilir:
      ad korunur, ayraç kalmadığı için çıktı seçilen klasörün dışına yazılamaz.
    - Sondaki nokta/boşluklar atılır — Windows bunları sessizce siler ve
      program dosyayı sonradan bulamaz.
    - Ayrılmış aygıt adları (CON, NUL, COM1…) kullanılabilir hale getirilir.
    - Hedef uzantı zaten yazılmışsa tekrarlanmaz: "Albüm.pdf" -> "Albüm.pdf".
    - Aşırı uzun adlar kısaltılır.
    """
    stem = _INVALID_NAME_CHARS.sub(" ", name or "")
    stem = re.sub(r"\s+", " ", stem).strip().rstrip(". ")
    if suffix and stem.lower().endswith(suffix.lower()):
        stem = stem[: -len(suffix)].rstrip(". ")
    if stem.split(".")[0].upper() in _RESERVED_NAMES:
        stem = f"_{stem}"
    if len(stem) > MAX_STEM_LENGTH:
        stem = stem[:MAX_STEM_LENGTH].rstrip(". ")
    return stem or fallback


def unique_output_path(directory: Path, stem: str, suffix: str) -> Path:
    """Güvenli adlı, var olan dosyanın üzerine yazmayan çıktı yolu üretir."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    stem = safe_stem(stem, suffix)
    candidate = directory / f"{stem}{suffix}"
    if candidate.parent.resolve() != directory.resolve():  # olmamalı; son güvence
        candidate = directory / f"cikti{suffix}"
    counter = 1
    while candidate.exists():
        candidate = directory / f"{stem} ({counter}){suffix}"
        counter += 1
    return candidate
