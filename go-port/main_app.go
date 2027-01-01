package main

import (
	"context"
	"fmt"
	"net/http"
	"sync"
)

type App struct {
 goUpdater GoUpdater
	mu                            sync.Mutex
	root, token, status, password string
	cfg                           Config
	cancel                        context.CancelFunc
	done                          chan struct{}
}

func newApp(root string) *App {
	c := defaults()
	loadJSON(root, "settings.json", &c)
	loadJSON(root, "settings-go.json", &c)
	return &App{root: root, token: newID(), cfg: validated(c), status: "Готов"}
}
func validated(c Config) Config {
	c.Port = clamp(c.Port, 1, 65535)
	c.Volume = clamp(c.Volume, 0, 100)
	if _, ok := themes[c.Theme]; !ok {
		c.Theme = "bundesliga"
	}
	return c
}
func (a *App) setStatus(s string) { a.mu.Lock(); a.status = s; a.mu.Unlock() }
func (a *App) stop() {
	a.mu.Lock()
	defer a.mu.Unlock()
	if a.cancel != nil {
		a.cancel()
	}
}
func (a *App) wait() {
	a.mu.Lock()
	d := a.done
	a.mu.Unlock()
	if d != nil {
		<-d
	}
}
func (a *App) demo() {
	a.mu.Lock()
	c, p := a.cfg, a.password
	a.mu.Unlock()
	if e := a.start("test", c, p); e != nil {
		a.setStatus(e.Error())
	}
}
func (a *App) start(action string, c Config, password string) error {
	a.mu.Lock()
	defer a.mu.Unlock()
	if a.done != nil || a.goUpdater.installing() {
		return errBusy
	}
	ctx, cancel := context.WithCancel(context.Background())
	a.cancel = cancel
	done := make(chan struct{})
	a.done = done
	a.cfg = c
	a.password = password
	a.status = "Подключение к OBS…"
	go func() {
		defer func() {
			cancel()
			a.mu.Lock()
			close(done)
			a.done = nil
			a.cancel = nil
			a.mu.Unlock()
		}()
		e := func() error {
			o, e := dial(ctx, c.Port, password)
			if e != nil {
				return e
			}
			defer o.close()
			if action == "connect" {
				s, e := getString(o, "GetVersion", "obsVersion")
				if e == nil {
					a.setStatus("OBS " + s + " · подключён")
				}
				return e
			}
			t, e := themeFiles(a.root, c.Theme)
			if e != nil {
				return e
			}
			if ctx.Err() != nil {
				return ctx.Err()
			}
			if action == "setup" {
				e = setup(o, t, c)
				if e == nil {
					a.setStatus("Сцена настроена")
				}
				return e
			}
			e = replay(ctx, o, t, c, action == "test", a.setStatus, func() (RPC, func(), error) {
				newO, e := dial(context.Background(), c.Port, password)
				if e != nil {
					return nil, nil, e
				}
				return newO, newO.close, nil
			})
			if e == nil {
				a.setStatus("Эфир восстановлен")
			}
			return e
		}()
		if e != nil {
			a.setStatus(e.Error())
		}
	}()
	return nil
}
func (a *App) handler() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/" {
			http.NotFound(w, r)
			return
		}
		dashboard(w, a.token)
	})
	mux.HandleFunc("/api/state", func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("X-Stream-Token") != a.token {
			http.Error(w, "Forbidden", 403)
			return
		}
		a.mu.Lock()
		cfg, status, busy := a.cfg, a.status, a.done != nil
		a.mu.Unlock()
		jsonOut(w, map[string]any{"config": cfg, "status": status, "busy": busy, "themes": themes,"update":a.goUpdater.snapshot(a.root),"updateResult":goUpdateResult(a.root)})
	})
	mux.HandleFunc("/api/action", func(w http.ResponseWriter, r *http.Request) {
		if r.Method != "POST" || r.Header.Get("X-Stream-Token") != a.token {
			http.Error(w, "Forbidden", 403)
			return
		}
		var v struct {
			Action, Password, Channel string
			Config           Config
		}
		if readJSON(w, r, &v) != nil {
			http.Error(w, "Invalid input", 400)
			return
		}
		c := validated(v.Config)
		var e error
		switch v.Action {
		case "connect", "setup", "test", "replay":
			e = a.start(v.Action, c, v.Password)
		case "stop":
			a.stop()
		case "save":
			a.mu.Lock()
			if a.done != nil {
				e = errBusy
			} else {
				e = saveJSON(a.root, "settings-go.json", c)
				if e == nil {
					a.cfg = c
				}
			}
			a.mu.Unlock()
		case "shortcut":
			e = shortcut(a.root, "StreamVAR Go")
  case "update","install-update":
 a.mu.Lock()
 install:=v.Action=="install-update"
 if install&&(a.done!=nil){e=fmt.Errorf("Остановите активную задачу перед обновлением")}else{
  e=a.goUpdater.begin(a.root,"StreamVAR","StreamVAR-Go.exe",v.Channel,install)
 }
 a.mu.Unlock()
 case "cancel-update":a.goUpdater.stop()

		default:
			e = fmt.Errorf("Неизвестная команда")
		}
		if e != nil {
			jsonOut(w, map[string]string{"error": e.Error()})
			return
		}
		jsonOut(w, map[string]bool{"ok": true})
	})
	return mux
}

func (a *App) play() {
	a.mu.Lock()
	c, p := a.cfg, a.password
	a.mu.Unlock()
	if e := a.start("replay", c, p); e != nil {
		a.setStatus(e.Error())
	}
}
