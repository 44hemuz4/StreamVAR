"""Opt-in per-user Windows integration. No admin rights or external dependencies."""
import ctypes as C
from ctypes import wintypes as W
from pathlib import Path
import os
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
RUN_KEY=r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME="StreamVAR"
APP_ID="StreamVAR.OBS.Replay"
MUTEX_NAME=r"Local\StreamVAR.OBS.Replay.SingleInstance"
EVENT_NAME=r"Local\StreamVAR.OBS.Replay.ShowWindow"


def require_windows():
    if sys.platform!="win32":
        raise OSError("Эта функция доступна только в Windows.")


def system_script(name):
    return Path(os.environ["SystemRoot"])/"System32"/name


def start_arguments(root, tray=False):
    return ["//nologo",str(Path(root).resolve()/"START.vbs")]+(["--tray"] if tray else [])


def run_command(root=ROOT):
    return subprocess.list2cmdline([str(system_script("wscript.exe")),*start_arguments(root,True)])


def startup_enabled():
    require_windows()
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,RUN_KEY) as key:
            _,kind=winreg.QueryValueEx(key,RUN_NAME)
            return kind in (winreg.REG_SZ,winreg.REG_EXPAND_SZ)
    except FileNotFoundError:
        return False


def set_startup(enabled, root=ROOT):
    require_windows()
    import winreg
    if enabled:
        if not (Path(root)/"START.vbs").is_file(): raise FileNotFoundError("Не найден START.vbs.")
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER,RUN_KEY,0,winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key,RUN_NAME,0,winreg.REG_SZ,run_command(root))
    else:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,RUN_KEY,0,winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key,RUN_NAME)
        except FileNotFoundError:
            pass
    return startup_enabled()


def create_desktop_shortcut(root=ROOT):
    """Use WScript.Shell's actual Desktop folder (including OneDrive redirection)."""
    require_windows()
    root=Path(root).resolve()
    for path in (root/"START.vbs",root/"assets"/"streamvar.ico",root/"tools"/"create_shortcut.vbs"):
        if not path.is_file(): raise FileNotFoundError(str(path))
    args=[str(system_script("cscript.exe")),"//nologo","//B",str(root/"tools"/"create_shortcut.vbs"),
          str(system_script("wscript.exe")),subprocess.list2cmdline(start_arguments(root)),str(root),
          str(root/"assets"/"streamvar.ico")]
    result=subprocess.run(args,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),timeout=15,
                          stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    if result.returncode:
        raise OSError(f"Не удалось создать ярлык (код {result.returncode}).")


def set_app_id():
    if sys.platform=="win32":
        try:
            f=C.windll.shell32.SetCurrentProcessExplicitAppUserModelID
            f.argtypes=[W.LPCWSTR]; f.restype=C.c_long
            f(APP_ID)
        except OSError:
            pass


class SingleInstance:
    """Keep the Windows named mutex alive; signal the running UI when reopened."""
    def __init__(self):
        self.event=None; self.mutex=None; self.primary=True
        if sys.platform!="win32": return
        self.k=C.WinDLL("kernel32",use_last_error=True)
        self.k.CreateEventW.argtypes=[C.c_void_p,W.BOOL,W.BOOL,W.LPCWSTR]
        self.k.CreateEventW.restype=W.HANDLE
        self.k.CreateMutexW.argtypes=[C.c_void_p,W.BOOL,W.LPCWSTR]
        self.k.CreateMutexW.restype=W.HANDLE
        self.k.SetEvent.argtypes=[W.HANDLE]; self.k.SetEvent.restype=W.BOOL
        self.k.WaitForSingleObject.argtypes=[W.HANDLE,W.DWORD]; self.k.WaitForSingleObject.restype=W.DWORD
        self.k.CloseHandle.argtypes=[W.HANDLE]; self.k.CloseHandle.restype=W.BOOL
        self.event=self.k.CreateEventW(None,False,False,EVENT_NAME)
        if not self.event: raise C.WinError(C.get_last_error())
        C.set_last_error(0)
        self.mutex=self.k.CreateMutexW(None,False,MUTEX_NAME)
        error=C.get_last_error()
        if not self.mutex:
            self.close()
            raise C.WinError(error)
        self.primary=error!=183

    def request_show(self):
        if self.event: self.k.SetEvent(self.event)

    def should_show(self):
        return bool(self.event and self.k.WaitForSingleObject(self.event,0)==0)

    def close(self):
        for name in ("mutex","event"):
            handle=getattr(self,name)
            if handle:
                self.k.CloseHandle(handle)
                setattr(self,name,None)
