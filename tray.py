"""Native Windows notification-area icon and hotkeys, without extra packages."""
import ctypes as C
from ctypes import wintypes as W
import sys
import threading
import logging
from pathlib import Path

class WindowsTray:
    """Owns its HWND and all Windows resources on a dedicated message-loop thread."""
    def __init__(self, events, icon_path):
        self.events=events
        self.icon_path=Path(icon_path)
        self.hwnd=None
        self.thread_id=None
        self.stop_requested=threading.Event()
        self.thread=None

    def start(self):
        if sys.platform!="win32":
            self.events.put(("trayready",False))
            self.events.put(("hotstatus","Системный трей и глобальные клавиши доступны только в Windows."))
            return
        self.thread=threading.Thread(target=self._run,daemon=True,name="StreamVAR tray")
        self.thread.start()

    def stop(self):
        self.stop_requested.set()
        if sys.platform=="win32":
            u=C.windll.user32
            if self.hwnd:
                u.PostMessageW.argtypes=[W.HWND,W.UINT,W.WPARAM,W.LPARAM]
                u.PostMessageW(self.hwnd,0x0010,0,0)
            elif self.thread_id:
                u.PostThreadMessageW(self.thread_id,0x0012,0,0)
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=1.5)

    def _run(self):
        try: self._windows_loop()
        except Exception:
            logging.exception("Windows tray failed")
            self.events.put(("trayready",False))
            self.events.put(("hotstatus","Трей или горячие клавиши недоступны. Используй кнопки окна."))

    def _windows_loop(self):
        u=C.WinDLL("user32",use_last_error=True)
        k=C.WinDLL("kernel32",use_last_error=True)
        shell=C.WinDLL("shell32",use_last_error=True)
        HANDLE=W.HANDLE
        LRESULT=C.c_ssize_t
        WNDPROC=C.WINFUNCTYPE(LRESULT,W.HWND,W.UINT,W.WPARAM,W.LPARAM)
        class WC(C.Structure):
            _fields_=[("style",W.UINT),("lpfnWndProc",WNDPROC),("cbClsExtra",C.c_int),
                      ("cbWndExtra",C.c_int),("hInstance",HANDLE),("hIcon",HANDLE),
                      ("hCursor",HANDLE),("hbrBackground",HANDLE),("lpszMenuName",W.LPCWSTR),
                      ("lpszClassName",W.LPCWSTR)]
        class NID(C.Structure):
            _fields_=[("cbSize",W.DWORD),("hWnd",W.HWND),("uID",W.UINT),
                      ("uFlags",W.UINT),("uCallbackMessage",W.UINT),("hIcon",HANDLE),
                      ("szTip",W.WCHAR*128),("dwState",W.DWORD),("dwStateMask",W.DWORD),
                      ("szInfo",W.WCHAR*256),("uTimeoutOrVersion",W.UINT),("szInfoTitle",W.WCHAR*64),
                      ("dwInfoFlags",W.DWORD),("guidItem",C.c_ubyte*16),("hBalloonIcon",HANDLE)]
        def proto(dll,name,restype,*argtypes):
            fn=getattr(dll,name); fn.restype=restype; fn.argtypes=list(argtypes); return fn
        def wincheck(ok):
            if not ok: raise C.WinError(C.get_last_error())
            return ok
        module=proto(k,"GetModuleHandleW",HANDLE,W.LPCWSTR)(None)
        self.thread_id=proto(k,"GetCurrentThreadId",W.DWORD)()
        DefWindow=proto(u,"DefWindowProcW",LRESULT,W.HWND,W.UINT,W.WPARAM,W.LPARAM)
        Register=proto(u,"RegisterClassW",W.ATOM,C.POINTER(WC))
        Unregister=proto(u,"UnregisterClassW",W.BOOL,W.LPCWSTR,HANDLE)
        Create=proto(u,"CreateWindowExW",W.HWND,W.DWORD,W.LPCWSTR,W.LPCWSTR,W.DWORD,
                     C.c_int,C.c_int,C.c_int,C.c_int,W.HWND,HANDLE,HANDLE,C.c_void_p)
        Destroy=proto(u,"DestroyWindow",W.BOOL,W.HWND)
        Notify=proto(shell,"Shell_NotifyIconW",W.BOOL,W.DWORD,C.POINTER(NID))
        LoadImage=proto(u,"LoadImageW",HANDLE,HANDLE,W.LPCWSTR,W.UINT,C.c_int,C.c_int,W.UINT)
        LoadIcon=proto(u,"LoadIconW",HANDLE,HANDLE,C.c_void_p)
        DestroyIcon=proto(u,"DestroyIcon",W.BOOL,HANDLE)
        RegisterHotkey=proto(u,"RegisterHotKey",W.BOOL,W.HWND,C.c_int,W.UINT,W.UINT)
        UnregisterHotkey=proto(u,"UnregisterHotKey",W.BOOL,W.HWND,C.c_int)
        GetMessage=proto(u,"GetMessageW",C.c_int,C.POINTER(W.MSG),W.HWND,W.UINT,W.UINT)
        Translate=proto(u,"TranslateMessage",W.BOOL,C.POINTER(W.MSG))
        Dispatch=proto(u,"DispatchMessageW",LRESULT,C.POINTER(W.MSG))
        Quit=proto(u,"PostQuitMessage",None,C.c_int)
        RegisterMessage=proto(u,"RegisterWindowMessageW",W.UINT,W.LPCWSTR)
        Popup=proto(u,"CreatePopupMenu",HANDLE)
        Append=proto(u,"AppendMenuW",W.BOOL,HANDLE,W.UINT,C.c_size_t,W.LPCWSTR)
        Track=proto(u,"TrackPopupMenu",W.UINT,HANDLE,W.UINT,C.c_int,C.c_int,C.c_int,W.HWND,C.c_void_p)
        DestroyMenu=proto(u,"DestroyMenu",W.BOOL,HANDLE)
        Foreground=proto(u,"SetForegroundWindow",W.BOOL,W.HWND)
        Cursor=proto(u,"GetCursorPos",W.BOOL,C.POINTER(W.POINT))
        Post=proto(u,"PostMessageW",W.BOOL,W.HWND,W.UINT,W.WPARAM,W.LPARAM)
        TRAY_MSG=0x8001
        TASKBAR_CREATED=RegisterMessage("TaskbarCreated")
        name="StreamVAR2TrayWindow"
        nid=NID()
        icon=None; owned_icon=False; added=False; keys=[]
        def add_icon(hwnd):
            nonlocal added
            nid.cbSize=C.sizeof(NID); nid.hWnd=hwnd; nid.uID=1
            nid.uFlags=0x1|0x2|0x4
            nid.uCallbackMessage=TRAY_MSG; nid.hIcon=icon
            nid.szTip="StreamVAR • OBS Replay"
            added=bool(Notify(0,C.byref(nid)))
            if added:
                # Explicit legacy callback format: lParam contains the mouse message.
                nid.uTimeoutOrVersion=0
                Notify(4,C.byref(nid))
            self.events.put(("trayready",added))
        def remove_icon():
            nonlocal added
            if added:
                Notify(2,C.byref(nid))
                added=False
        def menu(hwnd):
            m=Popup()
            if not m: return
            try:
                Append(m,0,1,"Открыть Stream VAR")
                Append(m,0x800,0,None)
                Append(m,0,2,"Выход")
                pos=W.POINT()
                if not Cursor(C.byref(pos)): return
                Foreground(hwnd)
                cmd=Track(m,0x100|0x80|0x2,pos.x,pos.y,0,hwnd,None)
                Post(hwnd,0,0,0)
                if cmd==1: self.events.put(("trayopen",None))
                elif cmd==2: self.events.put(("trayexit",None))
            finally: DestroyMenu(m)
        @WNDPROC
        def wndproc(hwnd,msg,wp,lp):
            try:
                if msg==TRAY_MSG:
                    if lp in (0x0202,0x0203): self.events.put(("trayopen",None))
                    elif lp in (0x0205,0x007B): menu(hwnd)
                    return 0
                if TASKBAR_CREATED and msg==TASKBAR_CREATED:
                    add_icon(hwnd); return 0
                if msg==0x0312:
                    self.events.put(("hotkey",int(wp))); return 0
                if msg==0x0010: # WM_CLOSE, explicit exit only
                    remove_icon()
                    for ident in keys: UnregisterHotkey(hwnd,ident)
                    keys.clear()
                    Destroy(hwnd); return 0
                if msg==0x0002:
                    Quit(0); return 0
            except Exception:
                logging.exception("Tray callback failed")
            return DefWindow(hwnd,msg,wp,lp)
        wc=WC(); wc.lpfnWndProc=wndproc; wc.hInstance=module; wc.lpszClassName=name
        wincheck(Register(C.byref(wc)))
        hwnd=None
        try:
            hwnd=wincheck(Create(0,name,"Stream VAR tray",0,0,0,0,0,None,None,module,None))
            self.hwnd=hwnd
            icon=LoadImage(None,str(self.icon_path),1,0,0,0x0010|0x0040)
            owned_icon=bool(icon)
            if not icon: icon=LoadIcon(None,C.c_void_p(32512))
            if icon: add_icon(hwnd)
            else: self.events.put(("trayready",False))
            for ident,vk in ((1,0x77),(2,0x78)):
                if RegisterHotkey(hwnd,ident,0x4000,vk): keys.append(ident)
            self.events.put(("hotstatus","Горячие клавиши активны: F8 — повтор, F9 — отмена." if len(keys)==2
                             else "Не все горячие клавиши свободны. Используй кнопки окна."))
            if self.stop_requested.is_set(): Post(hwnd,0x0010,0,0)
            msg=W.MSG()
            while True:
                result=GetMessage(C.byref(msg),None,0,0)
                if result<=0: break
                Translate(C.byref(msg)); Dispatch(C.byref(msg))
        finally:
            remove_icon()
            if hwnd:
                for ident in keys: UnregisterHotkey(hwnd,ident)
                # If the message loop ended by WM_QUIT directly, HWND may still exist.
                Destroy(hwnd)
            if owned_icon and icon: DestroyIcon(icon)
            Unregister(name,module)
            self.hwnd=None
            self.thread_id=None
