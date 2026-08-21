"""Uygulama ayarları — kullanıcı profilinde JSON olarak saklanır."""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path

CONFIG_DIR = Path(os.environ.get("APPDATA", Path.home())) / "PdfMasterPro"
CONFIG_FILE = CONFIG_DIR / "settings.json"

DEFAULTS: dict = {
    "theme": "system",              # light | dark | system
    "language": "tr",
    "output_dir": str(Path.home() / "Documents" / "PDF Master Pro"),
    "default_dpi": 150,
    "image_quality": 85,
    "ocr_language": "tur+eng",
    "worker_count": max(2, (os.cpu_count() or 4) - 1),
    "clean_metadata_on_save": False,
    # Kısayol sorusu ilk açılışta bir kez sorulur; cevap ne olursa olsun işaretlenir
    "shortcut_prompted": False,
    "tesseract_path": "",           # boş = otomatik tespit
    "ghostscript_path": "",
    "libreoffice_path": "",
    "recent_files": [],             # [{name, path, tool, size, ts}]
    "favorites": ["merge", "pdf-to-word", "ocr", "compress"],
    # Ana sayfa "Hızlı Araçlar" ızgarası — kullanıcı Ayarlar'dan düzenler
    "quick_tools": ["merge", "split", "pdf-to-word", "pdf-to-excel",
                    "pdf-to-image", "office-to-pdf", "compress", "ocr"],
}

_lock = threading.Lock()


def load() -> dict:
    with _lock:
        data = dict(DEFAULTS)
        if CONFIG_FILE.exists():
            try:
                data.update(json.loads(CONFIG_FILE.read_text(encoding="utf-8")))
            except (json.JSONDecodeError, OSError):
                pass
        return data


def save(updates: dict) -> dict:
    with _lock:
        data = dict(DEFAULTS)
        if CONFIG_FILE.exists():
            try:
                data.update(json.loads(CONFIG_FILE.read_text(encoding="utf-8")))
            except (json.JSONDecodeError, OSError):
                pass
        data.update(updates)
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_FILE.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return data


def add_recent(entry: dict, limit: int = 30) -> None:
    data = load()
    recents = [r for r in data.get("recent_files", []) if r.get("path") != entry.get("path")]
    recents.insert(0, entry)
    save({"recent_files": recents[:limit]})


def output_dir() -> Path:
    d = Path(load()["output_dir"])
    d.mkdir(parents=True, exist_ok=True)
    return d
