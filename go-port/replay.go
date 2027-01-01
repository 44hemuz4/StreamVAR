package main

import (
	"context"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"time"
)

const scene = "Stream VAR 2 | Replay"
const video = "Stream VAR 2 | Video"
const overlay = "Stream VAR 2 | Overlay"
const intro = "Stream VAR 2 | Intro"

var themes = map[string]string{"bundesliga": "Бундеслига", "premier": "АПЛ", "ligue1": "Лига 1", "laliga": "Ла Лига", "seriea": "Серия А", "rpl": "РПЛ", "cs2": "CS2 · Stream", "dota": "Dota 2", "blocks": "Minecraft"}

type Config struct {
	Port   int    `json:"port"`
	Volume int    `json:"volume"`
	Mute   bool   `json:"mute"`
	Theme  string `json:"theme"`
	HW     bool   `json:"hw_decode"`
	UI     string `json:"ui_theme"`
}

func defaults() Config { return Config{4455, 65, true, "bundesliga", false, "dark"} }

type Theme struct{ Intro, Overlay string }

func themeFiles(root, key string) (Theme, error) {
	if _, ok := themes[key]; !ok {
		return Theme{}, fmt.Errorf("Неизвестная тема")
	}
	dir := filepath.Join(root, "assets")
 if st,e:=os.Stat(filepath.Join(dir,"go-stock"));e==nil&&st.IsDir(){dir=filepath.Join(dir,"go-stock")}
	if key != "bundesliga" {
		dir = filepath.Join(dir, "themes", key)
	}
	t := Theme{filepath.Join(dir, "var_intro.mp4"), filepath.Join(dir, "replay_overlay.png")}
	for _, p := range []string{t.Intro, t.Overlay} {
		if st, e := os.Stat(p); e != nil || st.IsDir() {
			return t, fmt.Errorf("Файл темы отсутствует: %s", p)
		}
	}
	return t, nil
}
func current(o RPC) (string, error) {
	return getString(o, "GetCurrentProgramScene", "currentProgramSceneName")
}
func collection(o RPC) (string, error) {
	return getString(o, "GetSceneCollectionList", "currentSceneCollectionName")
}
func items(o RPC) (map[string]int, error) {
	d, e := o.call("GetSceneItemList", Obj{"sceneName": scene})
	if e != nil {
		return nil, e
	}
	m := map[string]int{}
	for _, v := range list(d["sceneItems"]) {
		i := obj(v)
		m[str(i["sourceName"])] = number(i["sceneItemId"])
	}
	return m, nil
}
func enable(o RPC, i int, on bool) error {
	return do(o, "SetSceneItemEnabled", Obj{"sceneName": scene, "sceneItemId": i, "sceneItemEnabled": on})
}
func media(o RPC, name, action string) error {
	return do(o, "TriggerMediaInputAction", Obj{"inputName": name, "mediaAction": "OBS_WEBSOCKET_MEDIA_INPUT_ACTION_" + action})
}
func settings(kind, path string, hw bool) Obj {
	if kind == "image_source" {
		return Obj{"file": path, "unload": true}
	}
	return Obj{"is_local_file": true, "local_file": path, "looping": false, "restart_on_activate": true, "close_when_inactive": true, "clear_on_media_end": false, "hw_decode": hw, "speed_percent": 100}
}

type Spec struct{ name, kind, path string }

func specs(t Theme) []Spec {
	return []Spec{{video, "ffmpeg_source", ""}, {overlay, "image_source", t.Overlay}, {intro, "ffmpeg_source", t.Intro}}
}
func setup(o RPC, t Theme, c Config) error {
	cur, e := current(o)
	if e != nil {
		return e
	}
	if cur == scene {
		return fmt.Errorf("Выберите обычную сцену")
	}
	ss, e := o.call("GetSceneList", nil)
	if e != nil {
		return e
	}
	exists := false
	for _, v := range list(ss["scenes"]) {
		if str(obj(v)["sceneName"]) == scene {
			exists = true
		}
	}
	if !exists {
		if e = do(o, "CreateScene", Obj{"sceneName": scene}); e != nil {
			return e
		}
	}
	d, e := o.call("GetInputList", nil)
	if e != nil {
		return e
	}
	inputs := map[string]bool{}
	for _, v := range list(d["inputs"]) {
		inputs[str(obj(v)["inputName"])] = true
	}
	ids, e := items(o)
	if e != nil {
		return e
	}
	for name := range ids {
		if name != video && name != overlay && name != intro {
			return fmt.Errorf("В служебной сцене есть чужие источники")
		}
	}
	vi, e := o.call("GetVideoSettings", nil)
	if e != nil {
		return e
	}
	for idx, s := range specs(t) {
		id, ok := ids[s.name]
		if !ok {
			if inputs[s.name] {
				return fmt.Errorf("Имя %s занято", s.name)
			}
			r, e := o.call("CreateInput", Obj{"sceneName": scene, "inputName": s.name, "inputKind": s.kind, "inputSettings": settings(s.kind, s.path, c.HW && s.name == video), "sceneItemEnabled": false})
			if e != nil {
				return e
			}
			id = number(r["sceneItemId"])
		} else {
			r, e := o.call("GetInputSettings", Obj{"inputName": s.name})
			if e != nil {
				return e
			}
			if r["inputKind"] != s.kind {
				return fmt.Errorf("Неверный тип %s", s.name)
			}
		}
		if e = enable(o, id, false); e != nil {
			return e
		}
		if s.name != video {
			if e = do(o, "SetInputSettings", Obj{"inputName": s.name, "inputSettings": settings(s.kind, s.path, false), "overlay": true}); e != nil {
				return e
			}
		}
		if e = do(o, "SetSceneItemTransform", Obj{"sceneName": scene, "sceneItemId": id, "sceneItemTransform": Obj{"positionX": 0, "positionY": 0, "rotation": 0, "scaleX": 1, "scaleY": 1, "alignment": 5, "boundsAlignment": 0, "boundsType": "OBS_BOUNDS_SCALE_INNER", "boundsWidth": vi["baseWidth"], "boundsHeight": vi["baseHeight"], "cropTop": 0, "cropBottom": 0, "cropLeft": 0, "cropRight": 0}}); e != nil {
			return e
		}
		if e = do(o, "SetSceneItemIndex", Obj{"sceneName": scene, "sceneItemId": id, "sceneItemIndex": idx}); e != nil {
			return e
		}
	}
	return volume(o, c.Volume)
}
func volume(o RPC, v int) error {
	return do(o, "SetInputVolume", Obj{"inputName": intro, "inputVolumeMul": float64(v) / 100})
}
func sleep(ctx context.Context, d time.Duration) error {
	t := time.NewTimer(d)
	defer t.Stop()
	select {
	case <-ctx.Done():
		return ctx.Err()
	case <-t.C:
		return nil
	}
}
func saved(ctx context.Context, o RPC, status func(string)) (string, error) {
	r, e := o.call("GetReplayBufferStatus", nil)
	if e != nil {
		return "", e
	}
	if r["outputActive"] != true {
		return "", fmt.Errorf("Запустите буфер повторов OBS и подождите 30 секунд")
	}
	old, _ := getString(o, "GetLastReplayBufferReplay", "savedReplayPath")
	status("Сохраняю повтор…")
	if e = do(o, "SaveReplayBuffer", nil); e != nil {
		return "", e
	}
	end := time.Now().Add(12 * time.Second)
	for time.Now().Before(end) {
		if e = sleep(ctx, 250*time.Millisecond); e != nil {
			return "", e
		}
		p, _ := getString(o, "GetLastReplayBufferReplay", "savedReplayPath")
		if p != "" && p != old {
			return p, nil
		}
	}
	return "", fmt.Errorf("OBS не сообщил путь к новому повтору")
}
func sceneCheck(ctx context.Context, o RPC) error {
	if e := ctx.Err(); e != nil {
		return e
	}
	c, e := current(o)
	if e != nil {
		return e
	}
	if c != scene {
		return fmt.Errorf("Сцена изменена вручную, VAR остановлен")
	}
	return nil
}
func watch(ctx context.Context, o RPC, name string, maxTime time.Duration, trim bool) error {
	begin := time.Now()
	var start time.Time
	seeked, retried := false, false
	for time.Since(begin) < maxTime+7*time.Second {
		if e := sceneCheck(ctx, o); e != nil {
			return e
		}
		d, e := o.call("GetMediaInputStatus", Obj{"inputName": name})
		if e != nil {
			return e
		}
		s := str(d["mediaState"])
		switch s {
		case "OBS_MEDIA_STATE_ERROR":
			return fmt.Errorf("Ошибка медиаплеера %s", name)
		case "OBS_MEDIA_STATE_PLAYING":
			if start.IsZero() {
				start = time.Now()
			}
			dur := number(d["mediaDuration"])
			if trim && !seeked && dur > 0 {
				seeked = true
				if dur > 30000 {
					if e = do(o, "SetMediaInputCursor", Obj{"inputName": name, "mediaCursor": dur - 30000}); e != nil {
						return e
					}
				}
			}
		case "OBS_MEDIA_STATE_ENDED", "OBS_MEDIA_STATE_STOPPED":
			if !start.IsZero() {
				return nil
			}
		}
		if start.IsZero() {
			if !retried && time.Since(begin) > time.Second {
				retried = true
				if e = media(o, name, "RESTART"); e != nil {
					return e
				}
			}
			if time.Since(begin) > 6*time.Second {
				return fmt.Errorf("Видео не запустилось")
			}
		} else if time.Since(start) >= maxTime {
			return nil
		}
		pause := 160 * time.Millisecond
		if trim {
			pause = 300 * time.Millisecond
		}
		if e = sleep(ctx, pause); e != nil {
			return e
		}
	}
	return fmt.Errorf("Истекло время воспроизведения")
}

type recovery struct {
	previous, col string
	ids           map[string]int
	muted         []string
}

func (r *recovery) restore(o RPC) error {
	col, e := collection(o)
	if e != nil {
		return e
	}
	if col != r.col {
		return fmt.Errorf("Коллекция сцен изменилась: проверьте микшер вручную")
	}
	var errs []error
	cur, e := current(o)
	if e != nil {
		errs = append(errs, e)
	} else if cur == scene {
		if e = do(o, "SetCurrentProgramScene", Obj{"sceneName": r.previous}); e != nil {
			errs = append(errs, e)
		}
	}
	remain := r.muted[:0]
	for _, n := range r.muted {
		if e = do(o, "SetInputMute", Obj{"inputName": n, "inputMuted": false}); e != nil {
			remain = append(remain, n)
			errs = append(errs, e)
		}
	}
	r.muted = remain
	for _, n := range []string{intro, video, overlay} {
		if e = enable(o, r.ids[n], false); e != nil {
			errs = append(errs, e)
		}
	}
	return errors.Join(errs...)
}
func replay(ctx context.Context, o RPC, t Theme, c Config, test bool, status func(string), reconnect func() (RPC, func(), error)) (err error) {
	d, e := o.call("GetStudioModeEnabled", nil)
	if e != nil {
		return e
	}
	if d["studioModeEnabled"] == true {
		return fmt.Errorf("Отключите режим студии")
	}
	prev, e := current(o)
	if e != nil {
		return e
	}
	if prev == scene {
		return fmt.Errorf("Выберите обычную сцену")
	}
	col, e := collection(o)
	if e != nil {
		return e
	}
	ids, e := items(o)
	if e != nil {
		return e
	}
	for _, name := range []string{video, overlay, intro} {
		if _, ok := ids[name]; !ok {
			return fmt.Errorf("Сначала настройте сцену")
		}
	}
	if len(ids) != 3 {
		return fmt.Errorf("Служебная сцена содержит чужие источники")
	}
	p := ""
	if !test {
		p, e = saved(ctx, o, status)
		if e != nil {
			return e
		}
	}
	if e = ctx.Err(); e != nil {
		return e
	}
	prev, e = current(o)
	if e != nil {
		return e
	}
	if prev == scene {
		return fmt.Errorf("Выберите обычную сцену")
	}
	nowCol, e := collection(o)
	if e != nil {
		return e
	}
	if nowCol != col {
		return fmt.Errorf("Коллекция сцен изменилась")
	}
	r := &recovery{previous: prev, col: col, ids: ids}
	defer func() {
		status("Возвращаю эфир…")
		e := r.restore(o)
		if e != nil && reconnect != nil {
			newO, closeFn, re := reconnect()
			if re == nil {
				defer closeFn()
				e = r.restore(newO)
			} else {
				e = errors.Join(e, re)
			}
		}
		if e != nil {
			err = errors.Join(err, fmt.Errorf("Проверьте сцену и звук вручную: %w", e))
		}
	}()
	for _, s := range specs(t) {
		if e = enable(o, ids[s.name], false); e != nil {
			return e
		}
		d, e := o.call("GetInputSettings", Obj{"inputName": s.name})
		if e != nil {
			return e
		}
		if d["inputKind"] != s.kind {
			return fmt.Errorf("Неверный тип источника")
		}
		if s.name != video {
			if e = do(o, "SetInputSettings", Obj{"inputName": s.name, "inputSettings": settings(s.kind, s.path, false), "overlay": true}); e != nil {
				return e
			}
		}
	}
	if p != "" {
		if e = do(o, "SetInputSettings", Obj{"inputName": video, "inputSettings": settings("ffmpeg_source", p, c.HW), "overlay": true}); e != nil {
			return e
		}
		if e = enable(o, ids[overlay], true); e != nil {
			return e
		}
	}
	if e = volume(o, c.Volume); e != nil {
		return e
	}
	if e = ctx.Err(); e != nil {
		return e
	}
	if c.Mute {
		d, e := o.call("GetSpecialInputs", nil)
		if e != nil {
			return e
		}
		names := map[string]bool{}
		for _, v := range d {
			if n := str(v); n != "" {
				names[n] = true
			}
		}
		sorted := []string{}
		for n := range names {
			sorted = append(sorted, n)
		}
		sort.Strings(sorted)
		for _, n := range sorted {
			if e = ctx.Err(); e != nil {
				return e
			}
			v, e := o.call("GetInputMute", Obj{"inputName": n})
			if e != nil {
				return e
			}
			if v["inputMuted"] != true {
				r.muted = append(r.muted, n)
				if e = do(o, "SetInputMute", Obj{"inputName": n, "inputMuted": true}); e != nil {
					return e
				}
			}
		}
	}
	if e = ctx.Err(); e != nil {
		return e
	}
	if e = enable(o, ids[intro], true); e != nil {
		return e
	}
	if e = do(o, "SetCurrentProgramScene", Obj{"sceneName": scene}); e != nil {
		return e
	}
	status("VAR · заставка")
	if e = watch(ctx, o, intro, 3800*time.Millisecond, false); e != nil {
		return e
	}
	if test {
		return nil
	}
	if e = sceneCheck(ctx, o); e != nil {
		return e
	}
	if e = enable(o, ids[video], true); e != nil {
		return e
	}
	if e = enable(o, ids[intro], false); e != nil {
		return e
	}
	status("VAR · повтор до 30 секунд")
	return watch(ctx, o, video, 30500*time.Millisecond, true)
}
