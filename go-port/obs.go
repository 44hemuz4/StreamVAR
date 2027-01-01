package main

import (
	"context"
	"crypto/sha256"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"github.com/gorilla/websocket"
	"net"
	"strconv"
	"time"
)

type Obj = map[string]any
type packet struct {
	Op int             `json:"op"`
	D  json.RawMessage `json:"d"`
}
type OBS struct{ ws *websocket.Conn }

func str(v any) string { s, _ := v.(string); return s }
func number(v any) int { n, _ := v.(float64); return int(n) }
func obj(v any) Obj    { m, _ := v.(map[string]any); return m }
func list(v any) []any { a, _ := v.([]any); return a }
func hash(s string) string {
	b := sha256.Sum256([]byte(s))
	return base64.StdEncoding.EncodeToString(b[:])
}
func dial(ctx context.Context, port int, password string) (*OBS, error) {
	d := websocket.Dialer{HandshakeTimeout: 4 * time.Second, Subprotocols: []string{"obswebsocket.json"}, EnableCompression: false, NetDialContext: (&net.Dialer{Timeout: 4 * time.Second}).DialContext}
	w, _, e := d.DialContext(ctx, "ws://127.0.0.1:"+strconv.Itoa(port), nil)
	if e != nil {
		return nil, e
	}
	w.SetReadLimit(8 << 20)
	o := &OBS{w}
	ok := false
	defer func() {
		if !ok {
			w.Close()
		}
	}()
	p, e := o.recv(4 * time.Second)
	if e != nil {
		return nil, e
	}
	if p.Op != 0 {
		return nil, fmt.Errorf("Требуется OBS WebSocket 5")
	}
	var data Obj
	if e = json.Unmarshal(p.D, &data); e != nil {
		return nil, e
	}
	id := Obj{"rpcVersion": 1, "eventSubscriptions": 0}
	if a := obj(data["authentication"]); a != nil {
		id["authentication"] = hash(hash(password+str(a["salt"])) + str(a["challenge"]))
	}
	w.SetWriteDeadline(time.Now().Add(4 * time.Second))
	if e = w.WriteJSON(Obj{"op": 1, "d": id}); e != nil {
		return nil, e
	}
	p, e = o.recv(4 * time.Second)
	if e != nil {
		return nil, e
	}
	if p.Op != 2 {
		return nil, fmt.Errorf("Авторизация OBS не удалась")
	}
	ok = true
	return o, nil
}
func (o *OBS) close() { o.ws.Close() }
func (o *OBS) recv(t time.Duration) (packet, error) {
	var p packet
	o.ws.SetReadDeadline(time.Now().Add(t))
	e := o.ws.ReadJSON(&p)
	return p, e
}
func (o *OBS) call(req string, fields Obj) (Obj, error) {
	if fields == nil {
		fields = Obj{}
	}
	id := newID()
	o.ws.SetWriteDeadline(time.Now().Add(5 * time.Second))
	if e := o.ws.WriteJSON(Obj{"op": 6, "d": Obj{"requestType": req, "requestId": id, "requestData": fields}}); e != nil {
		return nil, e
	}
	end := time.Now().Add(5 * time.Second)
	for time.Now().Before(end) {
		p, e := o.recv(time.Until(end))
		if e != nil {
			return nil, e
		}
		if p.Op != 7 {
			continue
		}
		var d struct {
			ID     string `json:"requestId"`
			Status struct {
				Result  bool
				Code    int
				Comment string
			} `json:"requestStatus"`
			Data Obj `json:"responseData"`
		}
		if e = json.Unmarshal(p.D, &d); e != nil {
			return nil, e
		}
		if d.ID != id {
			continue
		}
		if !d.Status.Result {
			return nil, fmt.Errorf("%s: %s (%d)", req, d.Status.Comment, d.Status.Code)
		}
		return d.Data, nil
	}
	return nil, fmt.Errorf("OBS не отвечает на %s", req)
}

type RPC interface {
	call(string, Obj) (Obj, error)
}

func do(o RPC, n string, p Obj) error              { _, e := o.call(n, p); return e }
func getString(o RPC, n, k string) (string, error) { r, e := o.call(n, nil); return str(r[k]), e }
