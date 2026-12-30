"""Stream VAR 2.2: OBS WebSocket 5 controller, no in-process OBS scripts."""
from pathlib import Path
import base64, hashlib, json, sys, time, threading, uuid
sys.path.insert(0,str(Path(__file__).resolve().parent/"vendor"))
from themes import get_theme, DEFAULT_THEME

ROOT=Path(__file__).resolve().parent
SCENE="Stream VAR 2 | Replay"
VIDEO="Stream VAR 2 | Video"
OVERLAY="Stream VAR 2 | Overlay"
INTRO="Stream VAR 2 | Intro"
ASSETS=ROOT/"assets"

class ObsError(RuntimeError): pass
class Cancelled(RuntimeError): pass
class Obs:
    def __init__(self, port, password):
        self.socket=None
        try:
            # Load the WebSocket client only when OBS is actually contacted.
            from websockets.sync.client import connect
            self.socket=connect(f"ws://127.0.0.1:{port}",open_timeout=4,close_timeout=1,
                                ping_interval=None,proxy=None,compression=None,
                                subprotocols=["obswebsocket.json"],max_size=8*1024*1024)
            h=self.receive(4)
            if h.get("op")!=0: raise ObsError("Сервер не поддерживает OBS WebSocket 5.")
            d=h["d"]; identity={"rpcVersion":1,"eventSubscriptions":0}
            if "authentication" in d:
                auth=d["authentication"]
                secret=base64.b64encode(hashlib.sha256((password+auth["salt"]).encode()).digest()).decode()
                identity["authentication"]=base64.b64encode(hashlib.sha256((secret+auth["challenge"]).encode()).digest()).decode()
            self.socket.send(json.dumps({"op":1,"d":identity}))
            if self.receive(4).get("op")!=2: raise ObsError("Не удалось авторизоваться в OBS.")
        except Exception:
            self.close()
            raise
    def receive(self,timeout): return json.loads(self.socket.recv(timeout=timeout))
    def call(self,request,**kwargs):
        rid=uuid.uuid4().hex
        d={"requestType":request,"requestId":rid,"requestData":kwargs}
        self.socket.send(json.dumps({"op":6,"d":d}))
        end=time.monotonic()+5
        while True:
            left=end-time.monotonic()
            if left<=0: raise TimeoutError(f"OBS не отвечает на {request}")
            pkt=self.receive(left)
            if pkt.get("op")==7 and pkt["d"].get("requestId")==rid:
                r=pkt["d"]; st=r["requestStatus"]
                if not st["result"]:
                    raise ObsError(f"{request}: {st.get('comment','Ошибка OBS')} ({st.get('code')})")
                return r.get("responseData") or {}
    def close(self):
        if self.socket:
            try: self.socket.close()
            except Exception: pass
            self.socket=None
    def __enter__(self): return self
    def __exit__(self,*_): self.close()

def current(o): return o.call("GetCurrentProgramScene")["currentProgramSceneName"]
def items(o):
    return {i["sourceName"]:i["sceneItemId"] for i in o.call("GetSceneItemList",sceneName=SCENE)["sceneItems"]}
def enable(o,i,b): o.call("SetSceneItemEnabled",sceneName=SCENE,sceneItemId=i,sceneItemEnabled=b)
def media(o,name,action): o.call("TriggerMediaInputAction",inputName=name,mediaAction="OBS_WEBSOCKET_MEDIA_INPUT_ACTION_"+action)
def settings(kind,path,hw_decode=False):
    if kind=="image_source": return {"file":str(path),"unload":True}
    return {"is_local_file":True,"local_file":str(path) if path else "",
            "looping":False,"restart_on_activate":True,"close_when_inactive":True,
            "clear_on_media_end":False,"hw_decode":bool(hw_decode),"speed_percent":100}

def setup(o,volume,theme=DEFAULT_THEME):
    style=get_theme(theme).validate()
    if current(o)==SCENE: raise ObsError("Выберите обычную сцену, затем повторите настройку.")
    scenes={s["sceneName"] for s in o.call("GetSceneList")["scenes"]}
    if SCENE not in scenes: o.call("CreateScene",sceneName=SCENE)
    existing={i["inputName"]:i for i in o.call("GetInputList")["inputs"]}
    ids=items(o)
    specs=((VIDEO,"ffmpeg_source",None),(OVERLAY,"image_source",style.overlay),
           (INTRO,"ffmpeg_source",style.intro))
    if set(ids)-{VIDEO,OVERLAY,INTRO}: raise ObsError("В служебной сцене есть чужие источники. Уберите их вручную.")
    vi=o.call("GetVideoSettings")
    for idx,(name,kind,path) in enumerate(specs):
        if name not in ids:
            if name in existing: raise ObsError(f"Имя {name} занято другой сценой. Переименуйте конфликтующий источник.")
            r=o.call("CreateInput",sceneName=SCENE,inputName=name,inputKind=kind,
                     inputSettings=settings(kind,path),sceneItemEnabled=False)
            ids[name]=r["sceneItemId"]
        else:
            actual=o.call("GetInputSettings",inputName=name)["inputKind"]
            if actual!=kind: raise ObsError(f"Неверный тип источника {name}: {actual}")
        enable(o,ids[name],False)
        if name!=VIDEO: o.call("SetInputSettings",inputName=name,inputSettings=settings(kind,path),overlay=True)
        o.call("SetSceneItemTransform",sceneName=SCENE,sceneItemId=ids[name],sceneItemTransform={
            "positionX":0.0,"positionY":0.0,"rotation":0.0,"scaleX":1.0,"scaleY":1.0,
            "alignment":5,"boundsAlignment":0,"boundsType":"OBS_BOUNDS_SCALE_INNER",
            "boundsWidth":vi["baseWidth"],"boundsHeight":vi["baseHeight"],
            "cropTop":0,"cropBottom":0,"cropLeft":0,"cropRight":0})
        o.call("SetSceneItemIndex",sceneName=SCENE,sceneItemId=ids[name],sceneItemIndex=idx)
    o.call("SetInputVolume",inputName=INTRO,inputVolumeMul=volume/100)
    return ids

def apply_theme(o,style):
    # The scene is not on air here. Preserve the existing sources and their transforms.
    for name,kind,path,field in ((OVERLAY,"image_source",style.overlay,"file"),
                                  (INTRO,"ffmpeg_source",style.intro,"local_file")):
        existing=o.call("GetInputSettings",inputName=name)
        if existing.get("inputKind")!=kind:
            raise ObsError("Неверный тип источника "+name+". Сначала нажмите «Настроить сцену».")
        actual=existing.get("inputSettings",{})
        desired=settings(kind,path)
        # Also migrate existing scenes using the old always-loaded overlay.
        if actual.get(field)!=str(path) or (kind=="image_source" and actual.get("unload") is not True):
            o.call("SetInputSettings",inputName=name,inputSettings=desired,overlay=True)

class Controller:
    def __init__(self,port,password,status,stop_event,volume=65,mute=True,theme=DEFAULT_THEME,hw_decode=False):
        self.port=port; self.password=password; self.status=status
        self.stop_event=stop_event; self.volume=volume; self.mute=mute
        self.theme=theme; self.hw_decode=hw_decode
        self.previous=None; self.muted=[]; self.ids={}; self.collection=None; self.air=False
    def check(self):
        if self.stop_event.is_set(): raise Cancelled("VAR отменён.")
    def wait(self,s):
        if self.stop_event.wait(s): self.check()
    def scene_check(self,o):
        self.check()
        if current(o)!=SCENE: raise Cancelled("Сцена изменена вручную, VAR остановлен.")
    def saved_file(self,o):
        if not o.call("GetReplayBufferStatus")["outputActive"]:
            raise ObsError("Запустите буфер повторов в OBS и подождите 30 секунд.")
        def get():
            try: return o.call("GetLastReplayBufferReplay").get("savedReplayPath","")
            except ObsError: return ""
        old=get()
        self.status("Сохраняю повтор…")
        o.call("SaveReplayBuffer")
        deadline=time.monotonic()+12
        while time.monotonic()<deadline:
            self.wait(.20)
            p=get()
            if p and p!=old: return p
        raise ObsError("OBS не сообщил путь к новому повтору. Проверьте буфер и свободное место.")
    def mute_live(self,o):
        if not self.mute: return
        names=set(v for v in o.call("GetSpecialInputs").values() if isinstance(v,str) and v)
        for name in sorted(names):
            try:
                if not o.call("GetInputMute",inputName=name)["inputMuted"]:
                    self.muted.append(name)
                    o.call("SetInputMute",inputName=name,inputMuted=True)
            except ObsError as e: self.status(f"Не удалось приглушить {name}: {e}")
    def watch(self,o,name,max_seconds,trim=False):
        begin=time.monotonic(); deadline=begin+max_seconds+7
        seen=False; start=None; seeked=False; retried=False
        while time.monotonic()<deadline:
            self.scene_check(o)
            s=o.call("GetMediaInputStatus",inputName=name)
            state=s.get("mediaState","")
            if state=="OBS_MEDIA_STATE_ERROR": raise ObsError(f"Ошибка медиаплеера: {name}")
            if state=="OBS_MEDIA_STATE_PLAYING":
                if not seen: seen=True; start=time.monotonic()
                duration=s.get("mediaDuration") or 0
                if trim and not seeked and duration>0:
                    seeked=True
                    if duration>30000:
                        try: o.call("SetMediaInputCursor",inputName=name,mediaCursor=duration-30000)
                        except ObsError as e: self.status(f"Обрезка не поддерживается: {e}")
            elif state in ("OBS_MEDIA_STATE_ENDED","OBS_MEDIA_STATE_STOPPED") and seen: return
            # Explicit restart only if activation did not start the file.
            if not seen and not retried and time.monotonic()-begin>1:
                media(o,name,"RESTART"); retried=True
            if not seen and time.monotonic()-begin>6: raise ObsError("Видео не запустилось.")
            if seen and time.monotonic()-start>=max_seconds: return
            # Keep the short intro snappy; longer playback needs fewer status RPCs.
            self.wait(.25 if trim else .16)
        raise ObsError("Истекло время воспроизведения.")
    def restore(self,o):
        # Never switch collections or override a scene chosen manually.
        errors=[]
        try:
            col=o.call("GetSceneCollectionList").get("currentSceneCollectionName")
            if self.collection and col!=self.collection:
                return ["Коллекция сцен изменилась. Проверьте микшер вручную."]
        except Exception as e: return [str(e)]
        try:
            if self.previous and current(o)==SCENE:
                o.call("SetCurrentProgramScene",sceneName=self.previous)
        except Exception as e: errors.append(f"Возврат сцены: {e}")
        for n in list(self.muted):
            try:
                o.call("SetInputMute",inputName=n,inputMuted=False)
                self.muted.remove(n)
            except Exception as e: errors.append(f"Возврат звука {n}: {e}")
        for n in (INTRO,VIDEO,OVERLAY):
            try:
                if n in self.ids:
                    enable(o,self.ids[n],False)
            except Exception as e: errors.append(str(e))
        return errors
    def run(self,test=False):
        style=get_theme(self.theme).validate()
        with Obs(self.port,self.password) as o:
            version=o.call("GetVersion")
            self.status("OBS "+version["obsVersion"]+" · подключён")
            if o.call("GetStudioModeEnabled")["studioModeEnabled"]:
                raise ObsError("Отключите режим студии в OBS перед запуском VAR.")
            self.previous=current(o)
            if self.previous==SCENE: raise ObsError("Выберите обычную сцену OBS.")
            self.collection=o.call("GetSceneCollectionList").get("currentSceneCollectionName")
            self.ids=items(o)
            if not {VIDEO,OVERLAY,INTRO}<=set(self.ids): raise ObsError("Сначала нажмите «Настроить сцену».")
            p=None if test else self.saved_file(o)
            self.check()
            # Capture most recent program scene before going on air.
            self.previous=current(o)
            if self.previous==SCENE: raise ObsError("Выберите обычную сцену OBS.")
            if o.call("GetSceneCollectionList").get("currentSceneCollectionName")!=self.collection:
                raise ObsError("Коллекция сцен изменилась. Повторите запуск.")
            try:
                enable(o,self.ids[VIDEO],False)
                enable(o,self.ids[INTRO],False)
                enable(o,self.ids[OVERLAY],False)
                apply_theme(o,style)
                if p:
                    o.call("SetInputSettings",inputName=VIDEO,inputSettings=settings("ffmpeg_source",p,self.hw_decode),overlay=True)
                    # Preload the overlay during the intro, never in the idle scene.
                    enable(o,self.ids[OVERLAY],True)
                o.call("SetInputVolume",inputName=INTRO,inputVolumeMul=self.volume/100)
                self.check()
                self.mute_live(o)
                self.check()
                enable(o,self.ids[INTRO],True)
                self.air=True
                o.call("SetCurrentProgramScene",sceneName=SCENE)
                self.status("VAR · заставка")
                self.watch(o,INTRO,3.8)
                if not test:
                    self.scene_check(o)
                    enable(o,self.ids[VIDEO],True)
                    enable(o,self.ids[INTRO],False)
                    self.status("VAR · повтор до 30 секунд")
                    self.watch(o,VIDEO,30.5,trim=True)
            finally:
                self.status("Возвращаю эфир…")
                try: errors=self.restore(o)
                except Exception as e: errors=[str(e)]
                if errors:
                    # Connection might have timed out; make one independent recovery attempt.
                    try:
                        with Obs(self.port,self.password) as recovery: errors=self.restore(recovery)
                    except Exception as e: errors.append(str(e))
                if errors:
                    self.status("ВНИМАНИЕ: проверьте сцену и микшер OBS вручную. "+"; ".join(errors))
                    raise ObsError("Не удалось полностью восстановить OBS. Проверьте сцену и звук вручную.")
        self.status("Тест окончен." if test else "Проверка завершена. Эфир восстановлен.")
