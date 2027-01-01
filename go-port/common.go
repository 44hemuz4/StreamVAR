package main

import (
	"context"
	"crypto/rand"
	"embed"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"runtime/debug"
	"strings"
	"time"
)

//go:embed web/*
var assets embed.FS

const version = "3.0.0"
const baseURL = "http://127.0.0.1:17842"

func newID() string {
	var b [16]byte
	if _, e := rand.Read(b[:]); e != nil {
		panic(e)
	}
	return hex.EncodeToString(b[:])
}
func jsonOut(w http.ResponseWriter, v any) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	json.NewEncoder(w).Encode(v)
}
func readJSON(w http.ResponseWriter, r *http.Request, v any) error {
	return json.NewDecoder(http.MaxBytesReader(w, r.Body, 32<<10)).Decode(v)
}
func clip(s string, n int) string {
	r := []rune(strings.TrimSpace(s))
	if len(r) > n {
		return string(r[:n])
	}
	return string(r)
}
func clamp(x, lo, hi int) int {
	if x < lo {
		return lo
	}
	if x > hi {
		return hi
	}
	return x
}
func saveJSON(root, name string, v any) error {
	b, e := json.MarshalIndent(v, "", "  ")
	if e != nil {
		return e
	}
	f, e := os.CreateTemp(root, "settings-*.tmp")
	if e != nil {
		return e
	}
	defer os.Remove(f.Name())
	_, e = f.Write(b)
	ce := f.Close()
	if e != nil {
		return e
	}
	if ce != nil {
		return ce
	}
	return os.Rename(f.Name(), filepath.Join(root, name))
}
func loadJSON(root, name string, v any) {
	if f, e := os.Open(filepath.Join(root, name)); e == nil {
		defer f.Close()
		json.NewDecoder(io.LimitReader(f, 64<<10)).Decode(v)
	}
}
func shortcut(root, title string) error {
	exe, e := os.Executable()
	if e != nil {
		return e
	}
	ctx, cancel := context.WithTimeout(context.Background(), 8*time.Second)
	defer cancel()
	c := exec.CommandContext(ctx, "powershell.exe", "-NoProfile", "-NonInteractive", "-Command", `$ErrorActionPreference='Stop'; $p=[Environment]::GetFolderPath('DesktopDirectory'); $s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $p ($env:APP_TITLE+'.lnk'))); $s.TargetPath=$env:APP_EXE; $s.WorkingDirectory=$env:APP_ROOT; $icon=Join-Path $env:APP_ROOT 'assets/streamvar.ico'; if(Test-Path -LiteralPath $icon){$s.IconLocation=$icon+',0'}else{$s.IconLocation=$env:APP_EXE+',0'}; $s.Save()`)
	c.Env = append(os.Environ(), "APP_EXE="+exe, "APP_TITLE="+title, "APP_ROOT="+root)
	configureCommand(c)
	b, e := c.CombinedOutput()
	if e != nil {
		return fmt.Errorf("%v: %s", e, clip(string(b), 250))
	}
	return nil
}
func latest(ctx context.Context, repo string) (map[string]string, error) {
	c := &http.Client{Timeout: 8 * time.Second}
	req, e := http.NewRequestWithContext(ctx, "GET", "https://api.github.com/repos/44hemuz4/"+repo+"/releases/latest", nil)
	if e != nil {
		return nil, e
	}
	req.Header.Set("Accept", "application/vnd.github+json")
	r, e := c.Do(req)
	if e != nil {
		return nil, e
	}
	defer r.Body.Close()
	if r.StatusCode != 200 {
		return nil, fmt.Errorf("GitHub: HTTP %d", r.StatusCode)
	}
	var v struct {
		Tag  string `json:"tag_name"`
		Body string `json:"body"`
	}
	if e = json.NewDecoder(io.LimitReader(r.Body, 1<<20)).Decode(&v); e != nil {
		return nil, e
	}
	return map[string]string{"version": v.Tag, "notes": clip(v.Body, 4000)}, nil
}
func dashboard(w http.ResponseWriter, token string) {
	b, _ := assets.ReadFile("web/control.html")
	w.Header().Set("Content-Type", "text/html; charset=utf-8")
	io.WriteString(w, strings.ReplaceAll(string(b), "__TOKEN__", token))
}
func secure(mux http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Host != strings.TrimPrefix(baseURL, "http://") {
			http.Error(w, "Forbidden host", 403)
			return
		}
		w.Header().Set("Cache-Control", "no-store")
		w.Header().Set("X-Content-Type-Options", "nosniff")
		w.Header().Set("Referrer-Policy", "no-referrer")
		w.Header().Set("X-Frame-Options", "SAMEORIGIN")
		mux.ServeHTTP(w, r)
	})
}
func main() {
	debug.SetMemoryLimit(48 << 20)
	exe, e := os.Executable()
	if e != nil {
		showError(e.Error())
		return
	}
	root := filepath.Dir(exe)
	a := newApp(root)
 if e:=ensureStockThemes(root);e!=nil{showError("Не удалось подготовить темы: "+e.Error());return}
	l, e := net.Listen("tcp", strings.TrimPrefix(baseURL, "http://"))
	if e != nil {
		showError("Порт занят: " + e.Error())
		return
	}
	srv := &http.Server{Handler: secure(a.handler()), ReadHeaderTimeout: 4 * time.Second, ReadTimeout: 8 * time.Second, WriteTimeout: 12 * time.Second, IdleTimeout: 30 * time.Second, MaxHeaderBytes: 16 << 10}
	go srv.Serve(l)
	platformUI(a)
 a.goUpdater.stop()
	a.stop()
	srv.Close()
	a.wait()
}

var errBusy = errors.New("Дождитесь завершения предыдущей задачи")
