"""Small Windows GUI for Stream VAR. All OBS RPC runs off the GUI thread."""
import queue, threading, time, sys, logging, traceback, shutil
import updater
from tools import windows_integration as win
from pathlib import Path
from tray import WindowsTray
import tkinter as tk
from tkinter import ttk, messagebox
from controller import Obs, Controller, Cancelled, setup
from themes import THEMES, get_theme, load_theme, save_theme, load_hw_decode, save_hw_decode
APP="Stream VAR "+updater.local_version()
ROOT=Path(__file__).resolve().parent
ACTIVE_POLL_MS=100; IDLE_TRAY_POLL_MS=250
BG="#15171c"; PANEL="#202329"; RED="#d9142a"; FG="#f3f4f6"; MUTED="#a2aab8"

class App:
    def __init__(self,root,instance=None,start_in_tray=False):
        self.root=root; self.instance=instance; self.events=queue.Queue(); self.worker=None
        self.stop=threading.Event(); self.controller=None; self.cooldown=0
        self.tray_ready=False; self.hidden=bool(start_in_tray and sys.platform=="win32")
        self.close_pending=False; self.exiting=False; self.update_busy=False; self.shortcut_pending=False
        root.title(APP); root.geometry("790x820"); root.minsize(750,745); root.configure(bg=BG)
        root.protocol("WM_DELETE_WINDOW",self.hide)
        root.report_callback_exception=self.callback_exception
        try: root.iconbitmap(str(ROOT/"assets"/"streamvar.ico"))
        except tk.TclError: pass
        style=ttk.Style(root); style.theme_use("clam")
        style.configure("TEntry",fieldbackground=PANEL,foreground=FG,insertcolor=FG,padding=7)
        style.configure("TCombobox",fieldbackground=PANEL,foreground=FG,background=PANEL,
                        arrowcolor=FG,padding=7)
        style.map("TCombobox",fieldbackground=[("readonly",PANEL)],foreground=[("readonly",FG)])
        root.option_add("*TCombobox*Listbox.background",PANEL)
        root.option_add("*TCombobox*Listbox.foreground",FG)
        root.option_add("*TCombobox*Listbox.selectBackground","#493445")
        root.option_add("*TCombobox*Listbox.selectForeground",FG)
        style.configure("TCheckbutton",background=BG,foreground=FG)
        style.configure("Horizontal.TScale",background=BG,troughcolor=PANEL)
        self.port=tk.StringVar(value="4455"); self.password=tk.StringVar()
        self.volume=tk.IntVar(value=65); self.mute=tk.BooleanVar(value=True)
        self.hw_decode=tk.BooleanVar(value=load_hw_decode())
        self.state=tk.StringVar(value="Не подключён")
        self.action=tk.StringVar(value="Выбери оформление, подключись к OBS и запусти VAR.")
        self.theme_key=load_theme()
        self.theme_choice=tk.StringVar(value=get_theme(self.theme_key).label)
        self.theme_description=tk.StringVar()
        pad=tk.Frame(root,bg=BG); pad.pack(fill="both",expand=True,padx=22,pady=14)
        top=tk.Frame(pad,bg=BG); top.pack(fill="x")
        try:
            self.brand_image=tk.PhotoImage(file=str(ROOT/"assets"/"streamvar_logo.png"))
            tk.Label(top,image=self.brand_image,bg=BG,bd=0).pack(side="left")
        except tk.TclError:
            tk.Label(top,text="VAR",font=("Segoe UI",30,"bold italic"),bg=RED,fg=FG,padx=12).pack(side="left")
        tk.Label(top,text="  "+APP.upper(),font=("Segoe UI",18,"bold"),bg=BG,fg=FG).pack(side="left")
        tk.Label(pad,text="OBS WebSocket • локальное управление",bg=BG,fg=MUTED,font=("Segoe UI",10)).pack(anchor="w",pady=(6,10))
        theme_card=tk.Frame(pad,bg=PANEL,padx=12,pady=10); theme_card.pack(fill="x",pady=(0,8))
        theme_left=tk.Frame(theme_card,bg=PANEL); theme_left.pack(side="left",expand=True,fill="both",padx=(0,12))
        tk.Label(theme_left,text="ОФОРМЛЕНИЕ VAR",bg=PANEL,fg=MUTED,font=("Segoe UI",10,"bold")).pack(anchor="w",pady=(2,7))
        self.theme_menu=ttk.Combobox(theme_left,textvariable=self.theme_choice,
                                     values=[t.label for t in THEMES.values()],state="readonly",font=("Segoe UI",11))
        self.theme_menu.pack(fill="x",anchor="w")
        self.theme_menu.bind("<<ComboboxSelected>>",self.select_theme)
        tk.Label(theme_left,textvariable=self.theme_description,bg=PANEL,fg=MUTED,font=("Segoe UI",10),
                 wraplength=325,justify="left").pack(anchor="w",fill="x",pady=(12,0))
        self.preview=tk.Label(theme_card,bg="#111217",bd=0,highlightthickness=0)
        self.preview.pack(side="right",anchor="center")
        self.preview_image=None
        if not self.hidden: self.update_preview()
        else: self.theme_description.set(get_theme(self.theme_key).description)
        conn=tk.Frame(pad,bg=BG); conn.pack(fill="x")
        self.label(conn,"Порт").grid(row=0,column=0,sticky="w"); self.label(conn,"Пароль WebSocket").grid(row=0,column=1,sticky="w",padx=12)
        ttk.Entry(conn,textvariable=self.port,width=9).grid(row=1,column=0,sticky="ew",pady=4)
        ttk.Entry(conn,textvariable=self.password,show="•").grid(row=1,column=1,sticky="ew",padx=12,pady=4)
        conn.columnconfigure(1,weight=1)
        self.connect_button=self.button(conn,"Проверить связь",lambda:self.launch("connect"))
        self.connect_button.grid(row=1,column=2)
        tk.Label(pad,textvariable=self.state,bg=BG,fg="#75d9a1",font=("Segoe UI",10)).pack(anchor="w",pady=(4,8))
        row=tk.Frame(pad,bg=BG); row.pack(fill="x")
        self.setup_button=self.button(row,"1. Настроить сцену",lambda:self.launch("setup"))
        self.setup_button.pack(side="left",expand=True,fill="x",padx=(0,5))
        self.test_button=self.button(row,"2. Тест заставки",lambda:self.launch("test"))
        self.test_button.pack(side="left",expand=True,fill="x",padx=(5,0))
        volrow=tk.Frame(pad,bg=BG); volrow.pack(fill="x",pady=(12,0))
        self.label(volrow,"Звук заставки").pack(side="left")
        tk.Scale(volrow,variable=self.volume,from_=0,to=100,orient="horizontal",bg=BG,fg=FG,
                 highlightthickness=0,troughcolor=PANEL,activebackground=RED,length=220).pack(side="left",fill="x",expand=True,padx=12)
        options=tk.Frame(pad,bg=BG); options.pack(fill="x",pady=(0,8))
        ttk.Checkbutton(options,text="Приглушать глобальный микрофон и звук ПК",variable=self.mute).pack(side="left")
        ttk.Checkbutton(options,text="Декодирование на GPU",variable=self.hw_decode,
                        command=self.toggle_hw_decode).pack(side="right")
        row2=tk.Frame(pad,bg=BG); row2.pack(fill="x")
        self.play_button=self.button(row2,"ПОВТОР 30 СЕК.  ·  F8",lambda:self.launch("play"),red=True)
        self.play_button.pack(side="left",fill="x",expand=True,padx=(0,5))
        self.cancel_button=self.button(row2,"ОТМЕНА  ·  F9",self.cancel)
        self.cancel_button.pack(side="left",fill="x",expand=True,padx=(5,0))
        tk.Label(pad,textvariable=self.action,bg=PANEL,fg=FG,anchor="w",justify="left",
                 wraplength=670,font=("Segoe UI",11),padx=12,pady=13).pack(fill="x",pady=12)
        self.hotstatus=tk.StringVar(value="")
        tk.Label(pad,textvariable=self.hotstatus,bg=BG,fg=MUTED,font=("Segoe UI",9),wraplength=680).pack(anchor="w")
        windows_row=tk.Frame(pad,bg=BG); windows_row.pack(fill="x",pady=(8,0))
        self.startup_button=self.button(windows_row,"Автозапуск Windows",self.toggle_startup)
        self.startup_button.pack(side="left",expand=True,fill="x",padx=(0,5))
        self.shortcut_button=self.button(windows_row,"Создать ярлык на рабочем столе",self.create_shortcut)
        self.shortcut_button.pack(side="left",expand=True,fill="x",padx=(5,0))
        self.refresh_startup()
        if sys.platform!="win32":
            self.startup_button.config(state="disabled"); self.shortcut_button.config(state="disabled")
        footer=tk.Frame(pad,bg=BG); footer.pack(fill="x",pady=(5,0))
        self.tray_hint=tk.StringVar(value="Подключаю системный трей…")
        tk.Label(footer,textvariable=self.tray_hint,bg=BG,fg=MUTED,font=("Segoe UI",9),wraplength=320,justify="left").pack(side="left",anchor="w")
        self.button(footer,"Выход",self.close).pack(side="right")
        self.update_button=self.button(footer,"Обновления",self.check_update)
        self.update_button.pack(side="right",padx=(8,8))
        self.tray=WindowsTray(self.events,ROOT/"assets"/"streamvar.ico")
        if self.hidden: root.withdraw()
        self.tray.start()
        root.after(ACTIVE_POLL_MS,self.poll)
    def toggle_hw_decode(self):
        enabled=self.hw_decode.get()
        saved=save_hw_decode(enabled)
        self.action.set(("GPU-декодирование: включено для следующего повтора. При проблемах отключи." if enabled else
                         "GPU-декодирование отключено: используется процессор.")+
                        ("" if saved else " Не удалось сохранить настройку."))
    def refresh_startup(self):
        if sys.platform!="win32": return
        try:
            enabled=win.startup_enabled()
            self.startup_button.config(text="Автозапуск: ВКЛ" if enabled else "Автозапуск: ВЫКЛ",
                                       bg="#244638" if enabled else PANEL)
        except OSError:
            self.startup_button.config(text="Автозапуск Windows")
    def toggle_startup(self):
        if self.update_busy or self.close_pending: return
        try:
            enabled=win.set_startup(not win.startup_enabled(),ROOT)
            self.action.set("Автозапуск включён: StreamVAR будет запускаться в трее после входа в Windows." if enabled else
                            "Автозапуск отключён.")
        except Exception as e:
            logging.exception("Startup toggle failed")
            self.action.set("Не удалось изменить автозапуск: "+str(e))
        self.refresh_startup()
    def create_shortcut(self):
        if self.update_busy or self.close_pending or self.shortcut_pending: return
        self.shortcut_pending=True
        self.shortcut_button.config(state="disabled")
        self.action.set("Создаю ярлык StreamVAR…")
        def work():
            try:
                path=win.create_desktop_shortcut(ROOT)
                self.events.put(("shortcut_done",(True,str(path))))
            except Exception as e:
                logging.exception("Desktop shortcut failed")
                self.events.put(("shortcut_done",(False,str(e))))
        threading.Thread(target=work,daemon=True).start()
    def select_theme(self,_event=None):
        if self.worker or self.close_pending or getattr(self,"update_busy",False):
            self.theme_choice.set(get_theme(self.theme_key).label); return
        selected=next((t for t in THEMES.values() if t.label==self.theme_choice.get()),None)
        if selected is None: return
        self.theme_key=selected.key
        self.update_preview()
        saved=save_theme(self.theme_key)
        self.action.set("Оформление изменено. Следующий тест или повтор использует новую тему." if saved else
                        "Тема выбрана, но не удалось сохранить её для следующего запуска.")
    def update_preview(self):
        theme=get_theme(self.theme_key)
        self.theme_description.set(theme.description)
        try:
            self.preview_image=tk.PhotoImage(file=str(theme.preview))
            self.preview.config(image=self.preview_image,text="")
        except (tk.TclError,OSError):
            self.preview_image=None
            self.preview.config(image="",text="Предпросмотр недоступен",fg=MUTED,width=30,pady=50)
    def label(self,parent,text):
        return tk.Label(parent,text=text,bg=BG,fg=MUTED,font=("Segoe UI",10))
    def button(self,parent,text,command,red=False):
        return tk.Button(parent,text=text,command=command,font=("Segoe UI",10,"bold"),bg=RED if red else PANEL,
                         fg=FG,activebackground="#a70e20" if red else "#353941",activeforeground=FG,
                         relief="flat",bd=0,padx=14,pady=11,cursor="hand2",disabledforeground="#737b87")
    def poll(self):
        if self.exiting: return
        instance=getattr(self,"instance",None)
        if instance and instance.should_show(): self.show()
        while True:
            try: kind,value=self.events.get_nowait()
            except queue.Empty: break
            if kind=="shortcut_done":
                self.shortcut_pending=False
                self.shortcut_button.config(state="normal")
                ok,detail=value
                self.action.set("Ярлык StreamVAR создан: "+detail if ok else "Не удалось создать ярлык: "+detail)
            elif kind=="update_checked":
                if value is not None and messagebox.askyesno(APP,f"Доступна версия {value[2]}. Скачать и установить? Stream VAR перезапустится.",parent=self.root):
                    self.download_update(value)
                else:
                    self.update_busy=False; self.set_controls(True)
                    self.action.set("Установлена последняя версия: "+updater.local_version() if value is None else "Обновление отложено.")
            elif kind=="update_downloaded":
                try:
                    updater.start_helper(ROOT,value)
                except Exception as e:
                    shutil.rmtree(value,ignore_errors=True); self.finish_update_error(str(e))
                else:
                    self.destroy(); return
            elif kind=="update_error": self.finish_update_error(value)
            elif kind=="hotkey":
                if value==1: self.launch("play")
                elif value==2: self.cancel()
            elif kind=="hotstatus": self.hotstatus.set(value)
            elif kind=="trayready":
                self.tray_ready=bool(value)
                self.tray_hint.set("Крестик — свернуть в трей." if self.tray_ready else "Трей недоступен. Крестик — свернуть на панель задач.")
                if not self.tray_ready and self.hidden: self.show()
            elif kind=="trayopen": self.show()
            elif kind=="trayexit":
                self.close()
                if self.exiting: return

            elif kind=="status": self.action.set(value)
            elif kind=="connected": self.state.set(value)
            elif kind=="error": self.action.set("Ошибка: "+value)
            elif kind=="done":
                if value: self.cooldown=time.monotonic()+30
                self.worker=None; self.controller=None
                for b in (self.connect_button,self.setup_button,self.test_button,self.play_button): b.config(state="normal")
                self.theme_menu.config(state="readonly")
                if hasattr(self,"update_button"): self.update_button.config(state="normal")
                if self.close_pending: self.destroy(); return
        self.root.after(self.poll_interval(),self.poll)
    def poll_interval(self):
        busy=self.worker or self.close_pending or getattr(self,"update_busy",False) or getattr(self,"shortcut_pending",False)
        return IDLE_TRAY_POLL_MS if self.hidden and not busy else ACTIVE_POLL_MS
    def launch(self,mode):
        if self.worker or self.close_pending or getattr(self,"update_busy",False): return
        if mode=="play" and time.monotonic()<self.cooldown:
            self.action.set(f"Подожди ещё {int(self.cooldown-time.monotonic())+1} сек., чтобы VAR не попал в новый повтор.")
            return
        try:
            port=int(self.port.get()); assert 1<=port<=65535
        except (ValueError,AssertionError): self.action.set("Укажи правильный порт OBS (обычно 4455)."); return
        password=self.password.get(); volume=self.volume.get(); mute=self.mute.get(); theme=self.theme_key; hw_decode=self.hw_decode.get()
        self.stop.clear()
        for b in (self.connect_button,self.setup_button,self.test_button,self.play_button): b.config(state="disabled")
        self.theme_menu.config(state="disabled")
        self.update_button.config(state="disabled")
        self.action.set("Подключаюсь к OBS…")
        def status(t): self.events.put(("status",t))
        def work():
            ctrl=None
            try:
                if mode in ("connect","setup"):
                    with Obs(port,password) as o:
                        v=o.call("GetVersion")
                        self.events.put(("connected","OBS "+v["obsVersion"]+" · WebSocket "+v["obsWebSocketVersion"]))
                        if mode=="setup": setup(o,volume,theme); status("Сцена создана. Вернись на игровую сцену и проверь заставку.")
                        else: status("Соединение установлено.")
                else:
                    ctrl=Controller(port,password,status,self.stop,volume,mute,theme,hw_decode=hw_decode)
                    ctrl.run(test=mode=="test")
            except Cancelled as e: status(str(e))
            except Exception as e:
                logging.exception("OBS operation %s failed",mode)
                self.events.put(("error",str(e) or type(e).__name__))
            finally: self.events.put(("done",bool(ctrl and ctrl.air)))
        self.worker=threading.Thread(target=work,daemon=True); self.worker.start()
    def set_controls(self,enabled):
        for b in (self.connect_button,self.setup_button,self.test_button,self.play_button,self.update_button):
            b.config(state="normal" if enabled else "disabled")
        self.theme_menu.config(state="readonly" if enabled else "disabled")
    def check_update(self):
        if self.worker or self.close_pending or self.update_busy or self.shortcut_pending: return
        self.update_busy=True; self.set_controls(False)
        self.action.set("Проверяю обновления на GitHub…")
        self.update_task(updater.check,"update_checked")
    def download_update(self,update):
        self.update_busy=True; self.set_controls(False)
        self.action.set("Скачиваю и проверяю файлы обновления…")
        self.update_task(lambda:updater.download(update),"update_downloaded")
    def update_task(self,func,event):
        def work():
            try: self.events.put((event,func()))
            except Exception as e:
                logging.exception("Update failed")
                self.events.put(("update_error",str(e) or type(e).__name__))
        threading.Thread(target=work,daemon=True).start()
    def finish_update_error(self,error):
        self.update_busy=False; self.set_controls(True)
        self.action.set("Не удалось обновиться: "+error)
    def cancel(self):
        if self.worker: self.stop.set(); self.action.set("Отменяю…")
        else: self.action.set("Сейчас VAR не запущен.")
    def hide(self):
        # The close button must NOT cancel playback or stop the hotkey thread.
        if self.close_pending: return
        if self.tray_ready:
            self.hidden=True
            self.root.withdraw()
            # Release the decoded menu thumbnail while it cannot be seen.
            if getattr(self,"preview_image",None) is not None:
                self.preview.config(image="")
                self.preview_image=None
        else:
            self.root.iconify()
    def show(self):
        self.hidden=False
        if hasattr(self,"preview") and getattr(self,"preview_image",None) is None:
            self.update_preview()
        self.root.deiconify()
        self.root.lift()
        try: self.root.focus_force()
        except tk.TclError: pass
    def close(self):
        # Explicit Exit waits for Controller.finally to restore the OBS scene/audio.
        if self.close_pending: return
        if getattr(self,"update_busy",False):
            self.show(); self.action.set("Дождись завершения проверки или загрузки обновления."); return
        if self.worker:
            self.close_pending=True
            self.show()
            self.cancel()
        else: self.destroy()
    def destroy(self):
        if self.exiting: return
        self.exiting=True
        self.tray.stop()
        self.root.destroy()
    def callback_exception(self,exc,value,tb):
        logging.error("GUI callback failed",exc_info=(exc,value,tb))
        self.action.set("Ошибка интерфейса. Подробности в streamvar.log.")


if __name__=="__main__":
    try:
        logging.basicConfig(filename=ROOT/"streamvar.log",level=logging.INFO,
                            format="%(asctime)s %(levelname)s %(message)s",encoding="utf-8")
    except OSError:
        logging.basicConfig(level=logging.INFO)
    instance=None
    try:
        instance=win.SingleInstance()
        start_in_tray="--tray" in sys.argv
        if not instance.primary:
            if not start_in_tray: instance.request_show()
            raise SystemExit(0)
        win.set_app_id()
        root=tk.Tk()
        if start_in_tray and sys.platform=="win32": root.withdraw()
        App(root,instance,start_in_tray); root.mainloop()
    except Exception as e:
        logging.exception("Startup failed")
        try:
            if "root" not in globals():
                root=tk.Tk()
                root.withdraw()
            messagebox.showerror(APP,"Не удалось запустить Stream VAR.\n"+str(e)+"\nПодробности: streamvar.log")
        except Exception: pass
        raise SystemExit(1)
    finally:
        if instance: instance.close()

