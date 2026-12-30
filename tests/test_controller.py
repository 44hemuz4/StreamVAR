"""Integration simulation: real WebSocket handshake, authentication and RPC over localhost;
mock OBS native state, never starts a real recording. Run from StreamVAR2 directory."""
import sys, pathlib, threading, time, unittest, json, base64, hashlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
import controller as c
from websockets.sync.server import serve
class Fake:
    def __init__(self):
        self.current="Game"; self.scenes={"Game":{},"BRB":{}}
        self.inputs={}; self.input_settings={}; self.mutes={"Mic":False,"Desktop":True}
        self.media={}; self.enabled={}; self.last=""; self.i=0; self.return_count=0; self.fail_save=False
        self.change_scene=False; self.fail_media=False; self.requests=[]; self.seek=None
    def handler(self,ws):
        auth={"salt":"salt", "challenge":"challenge"}
        ws.send(json.dumps({"op":0,"d":{"rpcVersion":1,"authentication":auth}}))
        identify=json.loads(ws.recv())
        sec=base64.b64encode(hashlib.sha256(b"testsalt").digest()).decode()
        expected=base64.b64encode(hashlib.sha256((sec+"challenge").encode()).digest()).decode()
        if identify["d"].get("authentication")!=expected: ws.close(4009,"authentication"); return
        ws.send(json.dumps({"op":2,"d":{"negotiatedRpcVersion":1}}))
        for raw in ws:
            d=json.loads(raw)["d"]; r=d["requestType"]; a=d.get("requestData",{})
            try:
                result=self.rpc(r,a)
                status={"result":True,"code":100}
            except Exception as e:
                result={};status={"result":False,"code":500,"comment":str(e)}
            ws.send(json.dumps({"op":7,"d":{"requestType":r,"requestId":d["requestId"],"requestStatus":status,"responseData":result}}))
    def rpc(self,r,a):
        self.requests.append((r,a))
        if r=="GetVersion": return {"obsVersion":"32.fake","obsWebSocketVersion":"5.fake"}
        if r=="GetCurrentProgramScene": return {"currentProgramSceneName":self.current}
        if r=="GetSceneCollectionList": return {"currentSceneCollectionName":"Default"}
        if r=="GetStudioModeEnabled": return {"studioModeEnabled":False}
        if r=="GetSceneList": return {"scenes":[{"sceneName":n} for n in self.scenes]}
        if r=="CreateScene": self.scenes[a["sceneName"]]={}
        elif r=="GetInputList": return {"inputs":[{"inputName":n} for n in self.inputs]}
        elif r=="GetInputSettings": return {"inputKind":self.inputs[a["inputName"]],"inputSettings":self.input_settings[a["inputName"]]}
        elif r=="GetSceneItemList": return {"sceneItems":[{"sourceName":n,"sceneItemId":v} for n,v in self.scenes[a["sceneName"]].items()]}
        elif r=="GetVideoSettings": return {"baseWidth":1920,"baseHeight":1080}
        elif r=="CreateInput":
            n=a["inputName"]; self.inputs[n]=a["inputKind"]; self.input_settings[n]=dict(a["inputSettings"]); self.i+=1; self.scenes[a["sceneName"]][n]=self.i
            self.enabled[n]=a["sceneItemEnabled"]
            return {"sceneItemId":self.i}
        elif r=="SetSceneItemTransform":
            assert a["sceneItemTransform"]["alignment"]==5
            assert a["sceneItemTransform"]["boundsType"]=="OBS_BOUNDS_SCALE_INNER"
        elif r=="SetSceneItemIndex":
            assert a["sceneItemIndex"]<len(self.scenes[a["sceneName"]])
        elif r=="SetInputSettings": self.input_settings[a["inputName"]].update(a["inputSettings"])
        elif r=="SetInputVolume": pass
        elif r=="SetSceneItemEnabled":
            for n,i in self.scenes[a["sceneName"]].items():
                if i==a["sceneItemId"]:
                    self.enabled[n]=a["sceneItemEnabled"]
                    if a["sceneItemEnabled"]: self.media[n]=0
        elif r=="GetReplayBufferStatus": return {"outputActive":True}
        elif r=="GetLastReplayBufferReplay": return {"savedReplayPath":self.last}
        elif r=="SaveReplayBuffer":
            if self.fail_save: raise RuntimeError("save failure")
            self.last+="r"; self.last+=".mkv"
        elif r=="GetSpecialInputs": return {"mic1":"Mic","desktop1":"Desktop","mic2":None}
        elif r=="GetInputMute": return {"inputMuted":self.mutes[a["inputName"]]}
        elif r=="SetInputMute": self.mutes[a["inputName"]]=a["inputMuted"]
        elif r=="SetCurrentProgramScene":
            self.current=a["sceneName"]
            if self.current=="Game": self.return_count+=1
        elif r=="TriggerMediaInputAction": self.media[a["inputName"]]=0
        elif r=="GetMediaInputStatus":
            n=a["inputName"]; self.media[n]+=1
            if self.change_scene: self.current="BRB"
            if self.fail_media: return {"mediaState":"OBS_MEDIA_STATE_ERROR"}
            return {"mediaState":"OBS_MEDIA_STATE_PLAYING" if self.media[n]<3 else "OBS_MEDIA_STATE_ENDED",
                    "mediaDuration":32000 if n==c.VIDEO else 2200}
        elif r=="SetMediaInputCursor": self.seek=a["mediaCursor"]
        else: raise RuntimeError("unexpected "+r)
        return {}
class Tests(unittest.TestCase):
    def setUp(self):
        self.f=Fake()
        self.server=serve(self.f.handler,"127.0.0.1",0,subprotocols=["obswebsocket.json"])
        self.port=self.server.socket.getsockname()[1]
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True); self.thread.start()
        self.logs=[]; self.stop=threading.Event()
        with c.Obs(self.port,"test") as o: c.setup(o,65); c.setup(o,65)
    def tearDown(self):
        self.server.shutdown(); self.thread.join(2)
    def ctrl(self): return c.Controller(self.port,"test",self.logs.append,self.stop)
    def assert_restored(self):
        self.assertEqual(self.f.current,"Game"); self.assertEqual(self.f.mutes,{"Mic":False,"Desktop":True})
        self.assertFalse(any(self.f.enabled.values()))
    def test_test(self):
        self.ctrl().run(test=True); self.assert_restored()
        self.assertFalse(any(r=="SaveReplayBuffer" for r,a in self.f.requests))
    def test_replay(self):
        self.ctrl().run(); self.assert_restored(); self.assertEqual(self.f.seek,2000)
    def test_media_error(self):
        self.f.fail_media=True
        with self.assertRaises(c.ObsError): self.ctrl().run(test=True)
        self.assert_restored()
    def test_save_error(self):
        self.f.fail_save=True
        with self.assertRaises(c.ObsError): self.ctrl().run()
        self.assert_restored()
    def test_user_change(self):
        self.f.change_scene=True
        with self.assertRaises(c.Cancelled): self.ctrl().run(test=True)
        self.assertEqual(self.f.current,"BRB"); self.assertFalse(self.f.mutes["Mic"])
    def test_cancel(self):
        original=self.logs.append
        def status(t):
            original(t)
            if t=="VAR · заставка": self.stop.set()
        ctrl=c.Controller(self.port,"test",status,self.stop)
        with self.assertRaises(c.Cancelled): ctrl.run(test=True)
        self.assert_restored()
    def test_switch_all_themes_without_new_scene(self):
        from themes import THEMES
        before=dict(self.f.scenes[c.SCENE])
        for key,style in THEMES.items():
            c.Controller(self.port,"test",self.logs.append,self.stop,theme=key).run(test=True)
            self.assertEqual(self.f.input_settings[c.INTRO]["local_file"],str(style.intro))
            self.assertEqual(self.f.input_settings[c.OVERLAY]["file"],str(style.overlay))
            self.assertEqual(self.f.scenes[c.SCENE],before)
            self.assert_restored()
    def test_switch_theme_on_full_replay(self):
        from themes import get_theme
        c.Controller(self.port,"test",self.logs.append,self.stop,theme="laliga").run()
        self.assertEqual(self.f.input_settings[c.INTRO]["local_file"],str(get_theme("laliga").intro))
        self.assertEqual(self.f.input_settings[c.OVERLAY]["file"],str(get_theme("laliga").overlay))
        self.assertEqual(self.f.input_settings[c.VIDEO]["local_file"],self.f.last)
        self.assert_restored()
    def test_same_theme_does_not_reload_sources(self):
        start=len(self.f.requests); self.ctrl().run(test=True)
        changed=[a["inputName"] for r,a in self.f.requests[start:] if r=="SetInputSettings"]
        self.assertNotIn(c.INTRO,changed); self.assertNotIn(c.OVERLAY,changed)
    def test_old_overlay_is_migrated_and_unloaded(self):
        self.f.input_settings[c.OVERLAY]["unload"]=False
        self.f.enabled[c.OVERLAY]=True
        self.ctrl().run(test=True)
        self.assertIs(self.f.input_settings[c.OVERLAY]["unload"],True)
        self.assert_restored()
    def test_hardware_decode_is_opt_in_and_only_on_replay(self):
        c.Controller(self.port,"test",self.logs.append,self.stop,hw_decode=True).run()
        self.assertIs(self.f.input_settings[c.VIDEO]["hw_decode"],True)
        self.assertIs(self.f.input_settings[c.INTRO]["hw_decode"],False)
        self.assertIs(self.f.input_settings[c.VIDEO]["close_when_inactive"],True)
        self.ctrl().run()
        self.assertIs(self.f.input_settings[c.VIDEO]["hw_decode"],False)
        self.assert_restored()
    def test_intro_only_never_enables_overlay(self):
        start=len(self.f.requests); self.ctrl().run(test=True)
        overlay_id=self.f.scenes[c.SCENE][c.OVERLAY]
        self.assertFalse(any(r=="SetSceneItemEnabled" and a["sceneItemId"]==overlay_id and a["sceneItemEnabled"]
                             for r,a in self.f.requests[start:]))
        self.assert_restored()
    def test_invalid_theme_fails_before_obs(self):
        start=len(self.f.requests)
        with self.assertRaises(ValueError): c.Controller(self.port,"test",self.logs.append,self.stop,theme="../bad").run(test=True)
        self.assertEqual(len(self.f.requests),start); self.assert_restored()
    def test_wrong_password(self):
        with self.assertRaises(Exception): c.Obs(self.port,"wrong")

if __name__=="__main__": unittest.main(verbosity=2)
