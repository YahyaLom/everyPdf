"""PDF Master Pro — giriş noktası.

Copyright (C) 2026 Yahya Haliloğlu
Bu program özgür yazılımdır; GNU Affero Genel Kamu Lisansı sürüm 3 (veya daha
sonraki bir sürümü) koşulları altında dağıtılır ve HİÇBİR GARANTİ VERİLMEZ.
Ayrıntılar için depodaki LICENSE dosyasına bakınız.
Kaynak kod: https://github.com/YahyaLom/everyPdf

Uvicorn'u arka plan thread'inde 127.0.0.1'de başlatır, pywebview ile
native masaüstü penceresi açar. Native dosya diyalogları JS köprüsüyle
(window.pywebview.api) frontend'e sunulur.

Kullanım:
    python -m app.main            # masaüstü penceresi
    python -m app.main --browser  # yalnız server + varsayılan tarayıcı (geliştirme)
"""
from __future__ import annotations

import os
import socket
import sys
import threading
import time
import urllib.request

# 'python app/main.py' ile de çalışabilmesi için paket kökünü yola ekle
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.backend import tempfiles  # noqa: E402


def _ensure_std_streams() -> None:
    """PyInstaller --windowed modunda stdout/stderr None olur; uvicorn ve
    print kullanan kütüphaneler çöker. Boş akışları devnull ile doldur."""
    for name in ("stdout", "stderr"):
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))


_ensure_std_streams()

APP_TITLE = "PDF Master Pro"
ICON_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "app.ico")


def _apply_window_icon() -> None:
    """Pencere + görev çubuğu ikonunu Win32 üzerinden ayarlar (webview.start callback'i)."""
    if os.name != "nt" or not os.path.isfile(ICON_PATH):
        return
    import ctypes

    user32 = ctypes.windll.user32
    hwnd = 0
    for _ in range(60):  # pencerenin oluşmasını bekle (~6 sn üst sınır)
        hwnd = user32.FindWindowW(None, APP_TITLE)
        if hwnd:
            break
        time.sleep(0.1)
    if not hwnd:
        return
    IMAGE_ICON, LR_LOADFROMFILE, LR_DEFAULTSIZE, WM_SETICON = 1, 0x10, 0x40, 0x80
    hicon = user32.LoadImageW(None, ICON_PATH, IMAGE_ICON, 0, 0,
                              LR_LOADFROMFILE | LR_DEFAULTSIZE)
    if hicon:
        user32.SendMessageW(hwnd, WM_SETICON, 0, hicon)  # küçük (başlık çubuğu)
        user32.SendMessageW(hwnd, WM_SETICON, 1, hicon)  # büyük (Alt-Tab / görev çubuğu)


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _start_server(port: int) -> threading.Thread:
    import uvicorn

    from app.backend.server import app as fastapi_app

    # log_config=None: uvicorn'un dictConfig kurulumunu atla — penceresiz (--windowed)
    # exe'de TTY yokken formatter kurulumu ValueError ile çöker
    config = uvicorn.Config(fastapi_app, host="127.0.0.1", port=port,
                            log_level="warning", log_config=None)
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True, name="api-server")
    thread.start()
    return thread


def _wait_ready(port: int, timeout: float = 15.0) -> None:
    deadline = time.time() + timeout
    url = f"http://127.0.0.1:{port}/api/tools"
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1):
                return
        except OSError:
            time.sleep(0.15)
    raise RuntimeError("Yerel sunucu başlatılamadı.")


class NativeApi:
    """pywebview JS köprüsü: native dosya diyalogları ve kabuk entegrasyonu."""

    def __init__(self):
        self._window = None

    def attach(self, window):
        self._window = window

    def open_files(self, accept: list[str] | None = None, multiple: bool = True):
        import webview

        types = None
        if accept:
            exts = ";".join(f"*{e}" for e in accept)
            types = (f"Desteklenen dosyalar ({exts})",)
        result = self._window.create_file_dialog(
            webview.OPEN_DIALOG, allow_multiple=multiple, file_types=types or ()
        )
        return list(result) if result else []

    def pick_directory(self):
        import webview

        result = self._window.create_file_dialog(webview.FOLDER_DIALOG)
        return result[0] if result else ""

    def save_file(self, default_name: str = "cikti.pdf"):
        """Farklı Kaydet diyaloğu; seçilen tam yolu döndürür.

        Uzantıya göre süzgeç verilir. Süzgeç verilmezse pywebview diyaloğu
        "Tüm dosyalar (*.*)" ile açar; kullanıcı ad alanını yeniden yazdığında
        Windows uzantı eklemez ve dosya açılamaz hale gelir.
        """
        import webview

        ext = os.path.splitext(default_name)[1].lstrip(".").lower()
        file_types = ()
        if ext.isalnum():
            file_types = (f"{ext.upper()} dosyası (*.{ext})",)
        result = self._window.create_file_dialog(
            webview.SAVE_DIALOG, save_filename=default_name, file_types=file_types
        )
        if not result:
            return ""
        return result if isinstance(result, str) else result[0]

    def open_path(self, path: str):
        if os.path.isfile(path) or os.path.isdir(path):
            os.startfile(path)  # noqa: S606 — kullanıcının kendi çıktısını açar
            return True
        return False

    def show_in_folder(self, path: str):
        if os.path.exists(path):
            import subprocess

            subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
            return True
        return False


def main() -> None:
    if os.name == "nt":
        # görev çubuğunda python.exe yerine kendi kimliğimizle gruplan
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("PdfMasterPro.App")
    tempfiles.sweep_stale()  # önceki oturum artıklarını süpür
    port = _free_port()
    _start_server(port)
    _wait_ready(port)
    url = f"http://127.0.0.1:{port}/"

    if "--browser" in sys.argv:
        import webbrowser

        webbrowser.open(url)
        print(f"PDF Master Pro çalışıyor: {url}  (kapatmak için Ctrl+C)")
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            return

    import webview

    api = NativeApi()
    window = webview.create_window(
        APP_TITLE,
        url,
        js_api=api,
        width=1280,
        height=820,
        min_size=(720, 560),
        background_color="#F7F8FA",
    )
    api.attach(window)
    # ikon ayarı ayrı thread'de pencereyi bekler; start() pencere kapanınca döner
    webview.start(_apply_window_icon)


if __name__ == "__main__":
    main()
