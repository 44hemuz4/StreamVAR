package main

import (
	"context"
	"errors"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

type fake struct {
	calls    []string
	col, cur string
	muted    map[string]bool
}

func (f *fake) call(n string, p Obj) (Obj, error) {
	f.calls = append(f.calls, n)
	switch n {
	case "GetSceneCollectionList":
		return Obj{"currentSceneCollectionName": f.col}, nil
	case "GetCurrentProgramScene":
		return Obj{"currentProgramSceneName": f.cur}, nil
	case "SetCurrentProgramScene":
		f.cur = str(p["sceneName"])
	case "SetInputMute":
		f.muted[str(p["inputName"])] = p["inputMuted"] == true
	}
	return Obj{}, nil
}
func TestRestore(t *testing.T) {
	f := &fake{col: "A", cur: scene, muted: map[string]bool{"Mic": true, "Other": true}}
	r := recovery{previous: "Live", col: "A", ids: map[string]int{intro: 1, video: 2, overlay: 3}, muted: []string{"Mic"}}
	if e := r.restore(f); e != nil {
		t.Fatal(e)
	}
	if f.cur != "Live" || f.muted["Mic"] || !f.muted["Other"] {
		t.Fatal("restore incorrect")
	}
}
func TestManualScene(t *testing.T) {
	f := &fake{col: "A", cur: "Manual", muted: map[string]bool{}}
	r := recovery{previous: "Live", col: "A", ids: map[string]int{intro: 1, video: 2, overlay: 3}}
	if e := r.restore(f); e != nil || f.cur != "Manual" {
		t.Fatal("overrode user scene", e)
	}
	f.col = "B"
	if r.restore(f) == nil {
		t.Fatal("collection not validated")
	}
}
func TestSettings(t *testing.T) {
	s := settings("ffmpeg_source", "x", true)
	if s["close_when_inactive"] != true || s["hw_decode"] != true || s["looping"] != false {
		t.Fatal(s)
	}
	if settings("image_source", "x", false)["unload"] != true {
		t.Fatal("image retained")
	}
}
func TestCancel(t *testing.T) {
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	if !errors.Is(sleep(ctx, time.Hour), context.Canceled) {
		t.Fatal("sleep not cancelled")
	}
}
func TestHTTP(t *testing.T) {
	a := newApp(t.TempDir())
	h := secure(a.handler())
	r := httptest.NewRequest(http.MethodPost, baseURL+"/api/action", strings.NewReader(`{"action":"replay"}`))
	w := httptest.NewRecorder()
	h.ServeHTTP(w, r)
	if w.Code != 403 {
		t.Fatal("unauthenticated action")
	}
}
