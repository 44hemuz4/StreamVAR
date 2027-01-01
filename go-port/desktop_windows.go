//go:build windows

package main

import (
	"os/exec"
	"path/filepath"
	"runtime"
 "sync/atomic"
	"syscall"
	"unsafe"
)

var updateWindow atomic.Uintptr
func requestExit(){if h:=updateWindow.Load();h!=0{user.NewProc("PostMessageW").Call(h,0x0010,0,0)}}
var user = syscall.NewLazyDLL("user32.dll")
var kernel = syscall.NewLazyDLL("kernel32.dll")
var shell = syscall.NewLazyDLL("shell32.dll")

func configureCommand(c *exec.Cmd) {
	c.SysProcAttr = &syscall.SysProcAttr{HideWindow: true, CreationFlags: 0x08000000 | 0x00004000}
}

var strings16 = map[string]*uint16{}

func wide(s string) uintptr {
	if strings16[s] == nil {
		strings16[s], _ = syscall.UTF16PtrFromString(s)
	}
	return uintptr(unsafe.Pointer(strings16[s]))
}
func showError(s string) {
	user.NewProc("MessageBoxW").Call(0, wide(s), wide("StreamVAR"), 0x10)
}
func openURL(url string) { shell.NewProc("ShellExecuteW").Call(0, wide("open"), wide(url), 0, 0, 1) }

// Native companion window controls the process lifecycle; the dashboard opens in the browser.
type wc struct {
	Size, Style                                                uint32
	Proc                                                       uintptr
	ClsExtra, WndExtra                                         int32
	Instance, Icon, Cursor, Background, Menu, Class, SmallIcon uintptr
}
type msg struct {
	Hwnd           uintptr
	Message        uint32
	WParam, LParam uintptr
	Time           uint32
	X, Y           int32
	Private        uint32
}

func platformUI(a *App) {
	runtime.LockOSThread()
	defer runtime.UnlockOSThread()
	inst, _, _ := kernel.NewProc("GetModuleHandleW").Call(0)
	class, _ := syscall.UTF16PtrFromString("StreamVARGoWindow")
	var h uintptr
	def := user.NewProc("DefWindowProcW")
	proc := syscall.NewCallback(func(hwnd uintptr, m uint32, w, l uintptr) uintptr {
		switch m {
		case 0x0312:
			if w == 1 {
				a.play()
			}
			if w == 2 {
				a.stop()
			}
			return 0
		case 0x0111:
			switch w & 0xffff {
			case 1:
				openURL(baseURL + "/")
			case 2:
				a.demo()
			case 3:
				a.stop()
			case 4:
				user.NewProc("DestroyWindow").Call(hwnd)
			}
			return 0
		case 0x0002:
			user.NewProc("PostQuitMessage").Call(0)
			return 0
		}
		r, _, _ := def.Call(hwnd, uintptr(m), w, l)
		return r
	})
	cursor, _, _ := user.NewProc("LoadCursorW").Call(0, 32512)
	ico := filepath.Join(a.root, "assets", "streamvar.ico")
	icon, _, _ := user.NewProc("LoadImageW").Call(0, wide(ico), 1, 32, 32, 0x10)
	small, _, _ := user.NewProc("LoadImageW").Call(0, wide(ico), 1, 16, 16, 0x10)
	w := wc{Size: uint32(unsafe.Sizeof(wc{})), Proc: proc, Instance: inst, Cursor: cursor, Icon: icon, SmallIcon: small, Background: 6, Class: uintptr(unsafe.Pointer(class))}
	atom, _, _ := user.NewProc("RegisterClassExW").Call(uintptr(unsafe.Pointer(&w)))
	if atom == 0 {
		showError("Не удалось создать окно приложения.")
		return
	}
	create := user.NewProc("CreateWindowExW")
	h, _, _ = create.Call(0, uintptr(unsafe.Pointer(class)), wide("StreamVAR • OBS"), 0x00CA0000, 0x80000000, 0x80000000, 500, 270, 0, 0, inst, 0)
	if h == 0 {
		showError("Не удалось открыть окно приложения.")
		return
	}
 updateWindow.Store(h);defer updateWindow.Store(0)

	add := func(kind, label string, x, y, ww, hh int, id uintptr) {
		ch, _, _ := create.Call(0, wide(kind), wide(label), 0x50000000, uintptr(x), uintptr(y), uintptr(ww), uintptr(hh), h, id, inst, 0)
		font, _, _ := syscall.NewLazyDLL("gdi32.dll").NewProc("GetStockObject").Call(17)
		user.NewProc("SendMessageW").Call(ch, 0x0030, font, 1)
	}
	add("STATIC", "StreamVAR  •  v"+version, 20, 18, 440, 24, 0)
	add("STATIC", "Панель управления открывается в браузере.", 20, 49, 440, 24, 0)
	add("STATIC", "Закрытие этого окна останавливает приложение.", 20, 75, 440, 24, 0)
	add("BUTTON", "Панель управления", 20, 110, 220, 36, 1)
	add("BUTTON", "Тест", 250, 110, 210, 36, 2)
	add("BUTTON", "На паузу", 20, 156, 220, 36, 3)
	add("BUTTON", "Выйти", 250, 156, 210, 36, 4)
	r1, _, _ := user.NewProc("RegisterHotKey").Call(h, 1, 0x4000, 0x77)
	r2, _, _ := user.NewProc("RegisterHotKey").Call(h, 2, 0x4000, 0x78)
	if r1 != 0 {
		defer user.NewProc("UnregisterHotKey").Call(h, 1)
	}
	if r2 != 0 {
		defer user.NewProc("UnregisterHotKey").Call(h, 2)
	}
	if r1 == 0 || r2 == 0 {
		a.setStatus("Одна из горячих клавиш F8/F9 занята")
	}
	user.NewProc("ShowWindow").Call(h, 5)
	user.NewProc("UpdateWindow").Call(h)
	openURL(baseURL + "/")
	var m msg
	for {
		r, _, _ := user.NewProc("GetMessageW").Call(uintptr(unsafe.Pointer(&m)), 0, 0, 0)
		if int32(r) <= 0 {
			break
		}
		user.NewProc("TranslateMessage").Call(uintptr(unsafe.Pointer(&m)))
		user.NewProc("DispatchMessageW").Call(uintptr(unsafe.Pointer(&m)))
	}
}
