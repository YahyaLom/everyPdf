"""Harici ikili bağımlılıkların tespiti (şartname §4.1 — bağımlılık izolasyonu).

Tesseract, Ghostscript ve LibreOffice pip ile kurulamayan sistem araçlarıdır.
Bu modül; PATH, bilinen kurulum dizinleri ve kullanıcı ayarlarındaki özel
yolları tarayarak araçları bulur. Bulunamayan araca bağlı özellikler çalışmaz
ama uygulama çökmez: kullanıcıya kurulum yönergesi gösterilir.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from . import settings

_WINGET_HINTS = {
    "tesseract": "Kurulum: winget install UB-Mannheim.TesseractOCR  (ardından Ayarlar'dan yolu seçin)",
    "ghostscript": "Kurulum: winget install ArtifexSoftware.GhostScript",
    "libreoffice": "Kurulum: winget install TheDocumentFoundation.LibreOffice",
}

_KNOWN_LOCATIONS = {
    "tesseract": [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Tesseract-OCR" / "tesseract.exe"),
    ],
    "ghostscript": [],  # sürüm dizinleri aşağıda glob ile taranır
    "libreoffice": [
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
    ],
}


def _glob_ghostscript() -> list[str]:
    hits: list[str] = []
    for root in (r"C:\Program Files\gs", r"C:\Program Files (x86)\gs"):
        rootp = Path(root)
        if rootp.is_dir():
            hits += [str(p) for p in rootp.glob("gs*/bin/gswin64c.exe")]
            hits += [str(p) for p in rootp.glob("gs*/bin/gswin32c.exe")]
    return sorted(hits, reverse=True)


def find_binary(name: str) -> str | None:
    """Ayarlar > PATH > bilinen dizinler sırasıyla ikiliyi arar."""
    cfg = settings.load()
    custom = cfg.get(f"{name}_path", "")
    if custom and Path(custom).is_file():
        return custom

    exe_names = {
        "tesseract": ["tesseract"],
        "ghostscript": ["gswin64c", "gswin32c", "gs"],
        "libreoffice": ["soffice"],
    }[name]
    for exe in exe_names:
        found = shutil.which(exe)
        if found:
            return found

    candidates = list(_KNOWN_LOCATIONS.get(name, []))
    if name == "ghostscript":
        candidates += _glob_ghostscript()
    for c in candidates:
        if c and Path(c).is_file():
            return c
    return None


def has_ms_word() -> bool:
    """MS Office COM otomasyonu kullanılabilir mi (docx -> pdf yedek motoru)?"""
    if os.name != "nt":
        return False
    try:
        import winreg

        winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "Word.Application")
        return True
    except OSError:
        return False


def dependency_report() -> dict:
    """Frontend'in Ayarlar/Hakkında ekranında gösterdiği bağımlılık matrisi."""
    report = {}
    for name in ("tesseract", "ghostscript", "libreoffice"):
        path = find_binary(name)
        report[name] = {
            "available": path is not None,
            "path": path or "",
            "hint": _WINGET_HINTS[name],
        }
    report["ms_office"] = {"available": has_ms_word(), "path": "COM", "hint": ""}
    return report


def run_binary(cmd: list[str], timeout: int = 600) -> subprocess.CompletedProcess:
    """Harici ikiliyi konsol penceresi açmadan çalıştırır."""
    kwargs: dict = dict(capture_output=True, timeout=timeout)
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    return subprocess.run(cmd, **kwargs)
