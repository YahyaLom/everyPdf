"""Masaüstü / Başlat menüsü kısayolları.

Uygulama bir kurulum sihirbazıyla değil, zip açılarak dağıtılıyor; bu yüzden
kısayolu uygulamanın kendisi oluşturur. İlk açılışta kullanıcıya bir kez
sorulur, sonrasında Ayarlar > Kısayollar bölümünden açılıp kapatılabilir.

Windows'ta .lnk üretimi için ek bağımlılık yoktur: shell32/ole32 üzerinden
IShellLinkW + IPersistFile arayüzleri ctypes ile doğrudan çağrılır.
"""
from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path

SHORTCUT_NAME = "PDF Master Pro"
APP_DESCRIPTION = "%100 yerel PDF araç seti"

IS_WINDOWS = os.name == "nt"

# --- COM sabitleri ---
_CLSID_SHELL_LINK = "{00021401-0000-0000-C000-000000000046}"
_IID_ISHELL_LINK_W = "{000214F9-0000-0000-C000-000000000046}"
_IID_IPERSIST_FILE = "{0000010B-0000-0000-C000-000000000046}"
_CLSCTX_INPROC_SERVER = 1
_COINIT_APARTMENTTHREADED = 0x2
_S_FALSE = 1

# IShellLinkW vtable indeksleri (IUnknown: 0-2)
_IDX_RELEASE = 2
_IDX_GET_PATH = 3
_IDX_SET_DESCRIPTION = 7
_IDX_SET_WORKING_DIR = 9
_IDX_SET_ARGUMENTS = 11
_IDX_SET_ICON_LOCATION = 17
_IDX_SET_PATH = 20
# IPersistFile vtable
_IDX_PERSIST_SAVE = 6
_IDX_PERSIST_LOAD = 5

# Bilinen klasör kimlikleri — OneDrive'a yönlendirilmiş Masaüstü'nü de doğru bulur
_FOLDERID_DESKTOP = "{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}"
_FOLDERID_PROGRAMS = "{A77F5D77-2E2B-44C3-A6A2-ABA601054A51}"

_MAX_PATH = 260


class ShortcutError(Exception):
    """Kısayol oluşturulamadı/silinemedi."""


# ----------------------------- hedef -----------------------------
def is_packaged() -> bool:
    """PyInstaller ile paketlenmiş exe olarak mı çalışıyoruz?"""
    return bool(getattr(sys, "frozen", False))


def launch_target() -> tuple[str, str, str, str]:
    """Kısayolun işaret edeceği (hedef, argüman, çalışma dizini, ikon)."""
    if is_packaged():
        exe = Path(sys.executable).resolve()
        return str(exe), "", str(exe.parent), str(exe)

    # Kaynaktan çalışırken: konsol penceresi açmayan pythonw + modül çağrısı
    interpreter = Path(sys.executable).resolve()
    windowless = interpreter.with_name("pythonw.exe")
    if windowless.is_file():
        interpreter = windowless
    project_root = Path(__file__).resolve().parent.parent.parent
    icon = project_root / "app" / "assets" / "app.ico"
    return (str(interpreter), "-m app.main", str(project_root),
            str(icon) if icon.is_file() else str(interpreter))


# ----------------------------- COM yardımcıları -----------------------------
def _guid(text: str) -> ctypes.Array:
    buf = (ctypes.c_byte * 16)()
    hr = ctypes.windll.ole32.CLSIDFromString(ctypes.c_wchar_p(text), ctypes.byref(buf))
    if hr != 0:
        raise ShortcutError(f"GUID çözümlenemedi: {text}")
    return buf


def _vcall(interface: ctypes.c_void_p, index: int, argtypes: tuple, *args):
    """COM arayüzünün vtable'ındaki index numaralı metodu çağırır."""
    vtable = ctypes.cast(interface, ctypes.POINTER(ctypes.c_void_p))[0]
    func_addr = ctypes.cast(vtable, ctypes.POINTER(ctypes.c_void_p))[index]
    proto = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *argtypes)
    return proto(func_addr)(interface, *args)


def _release(interface: ctypes.c_void_p) -> None:
    vtable = ctypes.cast(interface, ctypes.POINTER(ctypes.c_void_p))[0]
    func_addr = ctypes.cast(vtable, ctypes.POINTER(ctypes.c_void_p))[_IDX_RELEASE]
    ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(func_addr)(interface)


class _ComApartment:
    """Bu thread için COM'u başlatır; yalnızca kendi başlattıysa kapatır."""

    def __enter__(self):
        hr = ctypes.windll.ole32.CoInitializeEx(None, _COINIT_APARTMENTTHREADED)
        self._owned = hr in (0, _S_FALSE)
        return self

    def __exit__(self, *_exc):
        if self._owned:
            ctypes.windll.ole32.CoUninitialize()
        return False


def _shell_link() -> ctypes.c_void_p:
    ptr = ctypes.c_void_p()
    hr = ctypes.windll.ole32.CoCreateInstance(
        ctypes.byref(_guid(_CLSID_SHELL_LINK)), None, _CLSCTX_INPROC_SERVER,
        ctypes.byref(_guid(_IID_ISHELL_LINK_W)), ctypes.byref(ptr))
    if hr != 0 or not ptr:
        raise ShortcutError(f"ShellLink nesnesi oluşturulamadı (0x{hr & 0xFFFFFFFF:08X}).")
    return ptr


def _persist_file(link: ctypes.c_void_p) -> ctypes.c_void_p:
    ptr = ctypes.c_void_p()
    hr = _vcall(link, 0, (ctypes.c_void_p, ctypes.c_void_p),
                ctypes.byref(_guid(_IID_IPERSIST_FILE)), ctypes.byref(ptr))
    if hr != 0 or not ptr:
        raise ShortcutError("Kısayol dosya arayüzü alınamadı.")
    return ptr


# ----------------------------- klasörler -----------------------------
def _known_folder(folder_id: str) -> Path | None:
    out = ctypes.c_void_p()
    hr = ctypes.windll.shell32.SHGetKnownFolderPath(
        ctypes.byref(_guid(folder_id)), 0, None, ctypes.byref(out))
    if hr != 0 or not out:
        return None
    try:
        return Path(ctypes.wstring_at(out.value))
    finally:
        ctypes.windll.ole32.CoTaskMemFree(out)


def _desktop_dir() -> Path | None:
    with _ComApartment():
        folder = _known_folder(_FOLDERID_DESKTOP)
    if folder is None:
        fallback = Path.home() / "Desktop"
        folder = fallback if fallback.is_dir() else None
    return folder


def _programs_dir() -> Path | None:
    with _ComApartment():
        return _known_folder(_FOLDERID_PROGRAMS)


LOCATIONS = {"desktop": _desktop_dir, "start_menu": _programs_dir}


def shortcut_path(location: str) -> Path | None:
    resolver = LOCATIONS.get(location)
    if resolver is None:
        raise ShortcutError(f"Bilinmeyen kısayol konumu: {location}")
    folder = resolver()
    return folder / f"{SHORTCUT_NAME}.lnk" if folder else None


# ----------------------------- işlemler -----------------------------
def _write_link(path: Path, target: str, args: str, workdir: str, icon: str) -> None:
    with _ComApartment():
        link = _shell_link()
        try:
            _vcall(link, _IDX_SET_PATH, (ctypes.c_wchar_p,), target)
            if args:
                _vcall(link, _IDX_SET_ARGUMENTS, (ctypes.c_wchar_p,), args)
            _vcall(link, _IDX_SET_WORKING_DIR, (ctypes.c_wchar_p,), workdir)
            _vcall(link, _IDX_SET_DESCRIPTION, (ctypes.c_wchar_p,), APP_DESCRIPTION)
            _vcall(link, _IDX_SET_ICON_LOCATION, (ctypes.c_wchar_p, ctypes.c_int), icon, 0)
            persist = _persist_file(link)
            try:
                _vcall(persist, _IDX_PERSIST_SAVE, (ctypes.c_wchar_p, ctypes.c_int),
                       str(path), 1)
            finally:
                _release(persist)
        finally:
            _release(link)


def read_link_target(path: Path) -> str:
    """Var olan bir .lnk'nin hedefini okur; okunamazsa boş döner."""
    if not path.is_file():
        return ""
    try:
        with _ComApartment():
            link = _shell_link()
            try:
                persist = _persist_file(link)
                try:
                    _vcall(persist, _IDX_PERSIST_LOAD, (ctypes.c_wchar_p, ctypes.c_int),
                           str(path), 0)
                finally:
                    _release(persist)
                buf = ctypes.create_unicode_buffer(_MAX_PATH)
                _vcall(link, _IDX_GET_PATH,
                       (ctypes.c_wchar_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint),
                       buf, _MAX_PATH, None, 0)
                return buf.value
            finally:
                _release(link)
    except (OSError, ShortcutError):
        return ""


def exists(location: str) -> bool:
    path = shortcut_path(location)
    return bool(path and path.is_file())


def create(location: str) -> Path:
    """Kısayolu oluşturur (varsa üzerine yazar) ve yolunu döndürür."""
    if not IS_WINDOWS:
        raise ShortcutError("Kısayol oluşturma yalnızca Windows'ta desteklenir.")
    path = shortcut_path(location)
    if path is None:
        raise ShortcutError("Kısayol klasörü bulunamadı.")
    target, args, workdir, icon = launch_target()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        _write_link(path, target, args, workdir, icon)
    except OSError as exc:
        raise ShortcutError(f"Kısayol yazılamadı: {exc}") from exc
    if not path.is_file():
        raise ShortcutError("Kısayol oluşturuldu ancak dosya bulunamadı.")
    return path


def remove(location: str) -> bool:
    """Yalnızca bu uygulamaya işaret eden kısayolu siler (yabancı dosyaya dokunmaz)."""
    if not IS_WINDOWS:
        return False
    path = shortcut_path(location)
    if path is None or not path.is_file():
        return False
    target = launch_target()[0]
    linked = read_link_target(path)
    if linked and os.path.normcase(linked) != os.path.normcase(target):
        raise ShortcutError(
            "Bu isimde başka bir uygulamaya ait kısayol var; güvenlik için silinmedi.")
    try:
        path.unlink()
    except OSError as exc:
        raise ShortcutError(f"Kısayol silinemedi: {exc}") from exc
    return True


def status() -> dict:
    """Arayüzün kısayol panelini çizmek için kullandığı durum raporu."""
    if not IS_WINDOWS:
        return {"supported": False, "desktop": False, "start_menu": False,
                "target": "", "packaged": False,
                "reason": "Kısayol oluşturma yalnızca Windows'ta desteklenir."}
    try:
        target = launch_target()[0]
        return {
            "supported": True,
            "desktop": exists("desktop"),
            "start_menu": exists("start_menu"),
            "target": target,
            "packaged": is_packaged(),
        }
    except (OSError, ShortcutError) as exc:
        return {"supported": False, "desktop": False, "start_menu": False,
                "target": "", "packaged": is_packaged(), "reason": str(exc)}


def apply(desired: dict) -> dict:
    """{'desktop': True, 'start_menu': False} gibi bir isteği uygular.

    Belirtilmeyen konumlara dokunulmaz. Kısmi başarıda bile durum döner;
    başarısız konumlar 'errors' altında raporlanır.
    """
    if not IS_WINDOWS:
        return status()   # supported: False — uç bunu 400 olarak bildirir
    errors: dict[str, str] = {}
    for location in LOCATIONS:
        if location not in desired:
            continue
        try:
            if desired[location]:
                create(location)
            else:
                remove(location)
        except (OSError, ShortcutError) as exc:
            errors[location] = str(exc)
    result = status()
    if errors:
        result["errors"] = errors
    return result
