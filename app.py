"""Small Windows GUI for Stream VAR. All OBS RPC runs off the GUI thread."""
import queue, threading, time, sys, logging, traceback, shutil, os
import updater
from tools import windows_integration as win
from pathlib import Path
from tray import WindowsTray
import tkinter as tk
from tkinter import ttk, messagebox
from controller import Obs, Controller, Cancelled, setup
from themes import THEMES, get_theme, load_theme, save_theme, load_hw_decode, save_hw_decode, load_ui_theme, save_ui_theme
from tools.midnight import apply_style, style_volume, PALETTES
from tools.page_transition import PageTransition
APP="Stream VAR "+updater.local_version()
ROOT=Path(__file__).resolve().parent
ACTIVE_POLL_MS=100; IDLE_TRAY_POLL_MS=250; IDLE_WINDOW_POLL_MS=160
MAX_EVENTS_PER_TICK=64


class App:
    def __init__(self,root,instance=None,start_in_tray=False):
        self.root=root; self.instance=instance; self.events=queue.Queue(); self.worker=None
        self.stop=threading.Event(); self.controller=None; self.cooldown=0
        self.tray_ready=False; self.hidden=bool(start_in_tray and sys.platform=="win32")
        self.close_pending=False; self.exiting=False; self.update_busy=False; self.shortcut_pending=False
        self.update_stop=threading.Event(); self.shutdown_job=None;self.poll_job=None
        self.ui_theme=load_ui_theme()
        self.palette=PALETTES[self.ui_theme]
        BG,PANEL,FG,HOVER=(self.palette[k] for k in ("BG","PANEL","TEXT","HOVER"))
        root.title(APP); root.geometry("1060x790"); root.minsize(960,740); root.configure(bg=BG)
        root.protocol("WM_DELETE_WINDOW",self.close)
        root.report_callback_exception=self.callback_exception
        try: root.iconbitmap(str(ROOT/"assets"/"streamvar.ico"))
        except tk.TclError: pass
        apply_style(self,self.ui_theme)
        style_volume(self,self.ui_theme)
        self.port=tk.StringVar(value="4455"); self.password=tk.StringVar()
        self.volume=tk.IntVar(value=65); self.mute=tk.BooleanVar(value=True)
        self.hw_decode=tk.BooleanVar(value=load_hw_decode())
        self.state=tk.StringVar(value="Не подключён")
        self.action=tk.StringVar(value="Выбери оформление, подключись к OBS и запусти VAR.")
        self.theme_key=load_theme()
        self.theme_choice=tk.StringVar(value=get_theme(self.theme_key).label)
        self.theme_description=tk.StringVar()
        # Shared reference layout: text tabs, a single underline, brand and theme.
        outer=ttk.Frame(root,padding=(34,22,34,22));outer.pack(fill="both",expand=True)
        top=ttk.Frame(outer);top.pack(fill="x",pady=(0,19))
        nav=ttk.Frame(top);nav.pack(side="left")
        self.theme_button=ttk.Button(top,text="Светлая тема" if self.ui_theme=="dark" else "Тёмная тема",
                                     style="Theme.TButton",command=self.change_ui_theme)
        self.theme_button.pack(side="right")
        ttk.Label(top,text="StreamVAR",style="Brand.TLabel").pack(side="right",padx=18)
        self.pages={};self.nav={};self.active_page=None
        self.page_transition=PageTransition(root)
        main=ttk.Frame(outer);main.pack(fill="both",expand=True)
        self.page_title=tk.StringVar()
        ttk.Label(main,textvariable=self.page_title,style="PageTitle.TLabel").pack(anchor="w",pady=(0,14))
        container=ttk.Frame(main);container.pack(fill="both",expand=True)
        for i,(key,label) in enumerate((("live","Эфир"),("theme","Оформление"),("settings","Настройки"))):
            page=ttk.Frame(container);self.pages[key]=page
            button=ttk.Button(nav,text=label,style="Nav.TButton",command=lambda k=key:self.show_page(k))
            button.grid(row=0,column=i,sticky="ew",padx=(0,8));self.nav[key]=button
        def card(page,title):
            f=ttk.Frame(page,style="Card.TFrame",padding=(26,18));f.pack(fill="x",pady=(0,16))
            ttk.Label(f,text=title,style="Section.TLabel").pack(anchor="w",pady=(0,10));return f
        live=self.pages["live"]
        replay=card(live,"Повтор эфира")
        ttk.Label(replay,textvariable=self.state,style="PanelStatus.TLabel").pack(anchor="w",pady=(0,12))
        self.play_button=self.button(replay,"Показать повтор (F8)",lambda:self.launch("play"),red=True)
        self.play_button.pack(fill="x",pady=(0,8))
        row=ttk.Frame(replay,style="Panel.TFrame");row.pack(fill="x")
        self.test_button=self.button(row,"Тест заставки",lambda:self.launch("test"))
        self.test_button.pack(side="left",fill="x",expand=True,padx=(0,5))
        self.cancel_button=self.button(row,"Отмена (F9)",self.cancel)
        self.cancel_button.pack(side="left",fill="x",expand=True,padx=(5,0))
        conn=card(live,"Подключение OBS")
        fields=ttk.Frame(conn,style="Panel.TFrame");fields.pack(fill="x")
        self.label(fields,"Порт").grid(row=0,column=0,sticky="w");self.label(fields,"Пароль WebSocket").grid(row=0,column=1,sticky="w",padx=10)
        ttk.Entry(fields,textvariable=self.port,width=8).grid(row=1,column=0,sticky="ew",pady=8)
        ttk.Entry(fields,textvariable=self.password,show="•").grid(row=1,column=1,sticky="ew",padx=10,pady=8)
        fields.columnconfigure(1,weight=1)
        self.connect_button=self.button(fields,"Проверить связь",lambda:self.launch("connect"))
        self.connect_button.grid(row=1,column=2)
        self.setup_button=self.button(conn,"Настроить сцену VAR",lambda:self.launch("setup"))
        self.setup_button.pack(fill="x")
        theme_card=card(self.pages["theme"],"Тема повтора")
        theme_row=ttk.Frame(theme_card,style="Panel.TFrame");theme_row.pack(fill="x")
        self.preview=tk.Label(theme_row,bg=PANEL,bd=0,highlightthickness=0)
        self.preview.pack(side="left",anchor="n",padx=(0,14));self.preview_image=None
        theme_controls=ttk.Frame(theme_row,style="Panel.TFrame");theme_controls.pack(side="left",fill="both",expand=True)
        self.theme_menu=ttk.Combobox(theme_controls,textvariable=self.theme_choice,values=[t.label for t in THEMES.values()],state="readonly",width=22)
        self.theme_menu.pack(fill="x",pady=(0,10));self.theme_menu.bind("<<ComboboxSelected>>",self.select_theme)
        ttk.Label(theme_controls,textvariable=self.theme_description,style="PanelMuted.TLabel",wraplength=275,justify="left").pack(anchor="w",fill="x")
        self.theme_description.set(get_theme(self.theme_key).description)
        media=card(self.pages["theme"],"Звук и воспроизведение")
        self.label(media,"Громкость заставки").pack(anchor="w")
        volume_row=ttk.Frame(media,style="Panel.TFrame");volume_row.pack(fill="x",pady=(2,6))
        self.volume_label=tk.StringVar(value=f"{self.volume.get()} %")
        def update_volume(value):
            v=round(float(value));self.volume.set(v);self.volume_label.set(f"{v} %")
        ttk.Scale(volume_row,style="Horizontal.TScale",variable=self.volume,from_=0,to=100,orient="horizontal",command=update_volume).pack(side="left",fill="x",expand=True)
        ttk.Label(volume_row,textvariable=self.volume_label,style="Panel.TLabel",width=6,anchor="e").pack(side="right",padx=(10,0))
        ttk.Checkbutton(media,text="Приглушать глобальный микрофон и звук ПК",variable=self.mute,style="Panel.TCheckbutton").pack(anchor="w")
        ttk.Checkbutton(media,text="Декодирование на GPU",variable=self.hw_decode,command=self.toggle_hw_decode,style="Panel.TCheckbutton").pack(anchor="w")
        system=card(self.pages["settings"],"Windows")
        self.startup_button=self.button(system,"Автозапуск Windows",self.toggle_startup);self.startup_button.pack(fill="x",pady=(0,8))
        self.shortcut_button=self.button(system,"Создать ярлык на рабочем столе",self.create_shortcut);self.shortcut_button.pack(fill="x")
        self.refresh_startup()
        if sys.platform!="win32":
            self.startup_button.config(state="disabled");self.shortcut_button.config(state="disabled")
        updates=card(self.pages["settings"],"Обновления")
        self.update_channel=tk.StringVar(value="Стабильный")
        self.channel_box=ttk.Combobox(updates,textvariable=self.update_channel,values=("Стабильный","Beta (Go)"),state="readonly")
        self.channel_box.pack(fill="x",pady=(0,6))
        ttk.Label(updates,text="Beta: отдельная папка. Возврат — прежний START.bat.",style="PanelMuted.TLabel",wraplength=400).pack(anchor="w",pady=(0,6))
        self.update_button=self.button(updates,"Проверить обновления",self.check_update);self.update_button.pack(fill="x")
        self.hotstatus=tk.StringVar(value="")
        ttk.Label(system,textvariable=self.hotstatus,style="PanelMuted.TLabel",wraplength=530).pack(anchor="w",pady=(8,0))
        footer=ttk.Frame(main,style="Card.TFrame",padding=(26,16));footer.pack(side="bottom",fill="x",pady=(8,0),before=container)
        self.status_label=ttk.Label(footer,textvariable=self.action,style="Panel.TLabel",wraplength=560,justify="left")
        self.status_label.pack(fill="x")
        def adjust_status(event):
            wrap=max(200,event.width-52)
            if int(self.status_label.cget("wraplength"))!=wrap:
                self.status_label.configure(wraplength=wrap)
        footer.bind("<Configure>",adjust_status)
        self.tray_hint=tk.StringVar(value="Крестик полностью завершает работу.")
        ttk.Label(footer,textvariable=self.tray_hint,style="PanelMuted.TLabel",wraplength=520).pack(anchor="w",pady=(8,0))
        controls=ttk.Frame(footer,style="Panel.TFrame");controls.pack(fill="x",pady=(8,0))
        self.button(controls,"Выйти",self.close).pack(side="right")
        self.button(controls,"Свернуть в трей",self.hide).pack(side="left")
        self.show_page("live")
        self.tray=WindowsTray(self.events,ROOT/"assets"/"streamvar.ico")
        if self.hidden: root.withdraw()
        self.tray.start()
        self.poll_job=root.after(ACTIVE_POLL_MS,self.poll)
    def show_page(self,key):
        if self.active_page==key: return
        previous=self.active_page
        self.page_transition.finish()
        # Prepare the destination while it is still unmapped; the thumbnail
        # and all controls appear together in the first frame.
        if key=="theme" and not self.hidden and self.preview_image is None:
            self.update_preview()
        if previous:
            self.pages[previous].place_forget()
            if previous=="theme": self.release_preview()
            self._nav_style(self.nav[previous],"Nav.TButton")
        self.active_page=key;self._nav_style(self.nav[key],"Selected.Nav.TButton")
        self.page_title.set({"live":"Эфир","theme":"Оформление","settings":"Настройки"}[key])
        self.page_transition.show(self.pages[key],animate=previous is not None and not self.hidden)
    def _nav_style(self,button,style):
        button.configure(style=style)
    def change_ui_theme(self):
        if self.close_pending or self.exiting or self.update_busy:return
        target="light" if self.ui_theme=="dark" else "dark"
        if not messagebox.askyesno(APP,"Сохранить оформление и закрыть StreamVAR? После следующего запуска откроется новая тема. Активный повтор будет безопасно завершён.",parent=self.root):
            return
        if save_ui_theme(target):self.close()
        else:self.action.set("Не удалось сохранить оформление окна.")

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
            self.startup_button.config(text="Автозапуск: ВКЛ" if enabled else "Автозапуск: ВЫКЛ")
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
    def release_preview(self):
        if getattr(self,"preview_image",None) is not None:
            self.preview.config(image="")
            self.preview_image=None

    def load_visible_preview(self):
        if not self.exiting and not self.hidden and self.active_page=="theme" and self.preview_image is None:
            self.update_preview()

    def update_preview(self):
        theme=get_theme(self.theme_key)
        self.theme_description.set(theme.description)
        try:
            self.preview_image=tk.PhotoImage(file=str(theme.preview))
            self.preview.config(image=self.preview_image,text="")
        except (tk.TclError,OSError):
            self.preview_image=None
            self.preview.config(image="",text="Предпросмотр недоступен",fg=self.palette["MUTED"],width=30,pady=50)
    def label(self,parent,text):
        return ttk.Label(parent,text=text,style="PanelMuted.TLabel")
    def button(self,parent,text,command,red=False):
        return ttk.Button(parent,text=text,command=command,style="Accent.TButton" if red else "TButton")
    def poll(self):
        self.poll_job=None
        if self.exiting: return
        instance=getattr(self,"instance",None)
        if instance and instance.should_show(): self.show()
        # Keep a burst of worker/tray messages from monopolizing Tk.
        for _ in range(MAX_EVENTS_PER_TICK):
            try: kind,value=self.events.get_nowait()
            except queue.Empty: break
            if kind=="shortcut_done":
                self.shortcut_pending=False
                if self.close_pending and not self.worker and not self.update_busy: self.destroy(); return
                self.shortcut_button.config(state="normal")
                ok,detail=value
                self.action.set("Ярлык StreamVAR создан: "+detail if ok else "Не удалось создать ярлык: "+detail)
            elif kind=="update_checked":
                if self.close_pending: self.destroy(); return
                if value is not None and messagebox.askyesno(APP,f"Доступна версия {value[2]}. Скачать и установить? "+("Beta установится отдельно; вернуться можно через прежний START.bat." if value[0]=="beta" else "Stream VAR перезапустится."),parent=self.root):
                    self.download_update(value)
                else:
                    self.update_busy=False; self.set_controls(True)
                    self.action.set("Установлена последняя версия: "+updater.local_version() if value is None else "Обновление отложено.")
            elif kind=="update_downloaded":
                if self.close_pending: shutil.rmtree(value,ignore_errors=True); self.destroy(); return
                try:
                    updater.start_helper(ROOT,value)
                except Exception as e:
                    shutil.rmtree(value,ignore_errors=True); self.finish_update_error(str(e))
                else:
                    self.destroy(); return
            elif kind=="update_error":
                if self.close_pending: self.destroy(); return
                self.finish_update_error(value)
            elif kind=="hotkey":
                if value==1: self.launch("play")
                elif value==2: self.cancel()
            elif kind=="hotstatus": self.hotstatus.set(value)
            elif kind=="trayready":
                self.tray_ready=bool(value)
                self.tray_hint.set("Крестик — выход. Трей — только по отдельной кнопке." if self.tray_ready else "Крестик — выход. Трей недоступен.")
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
        self.poll_job=self.root.after(10 if not self.events.empty() else self.poll_interval(),self.poll)
    def poll_interval(self):
        busy=self.worker or self.close_pending or getattr(self,"update_busy",False) or getattr(self,"shortcut_pending",False)
        if busy: return ACTIVE_POLL_MS
        return IDLE_TRAY_POLL_MS if self.hidden else IDLE_WINDOW_POLL_MS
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
        self.channel_box.config(state="readonly" if enabled else "disabled")
    def check_update(self):
        if self.worker or self.close_pending or self.update_busy or self.shortcut_pending: return
        self.update_busy=True; self.set_controls(False)
        self.action.set("Проверяю обновления на GitHub…")
        channel="beta" if self.update_channel.get().startswith("Beta") else "stable"
        self.update_task(lambda:updater.check(stop=self.update_stop,channel=channel),"update_checked")
    def download_update(self,update):
        self.update_busy=True; self.set_controls(False)
        self.action.set("Скачиваю и проверяю файлы обновления…")
        self.update_task(lambda:updater.download(update,stop=self.update_stop),"update_downloaded")
    def update_task(self,func,event):
        def work():
            try:
                result=func()
                if self.update_stop.is_set() and event=="update_downloaded":
                    shutil.rmtree(result,ignore_errors=True); self.events.put(("update_error","Отменено"))
                else: self.events.put((event,result))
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
        # Explicit minimize-to-tray is distinct from closing the application.
        if self.close_pending: return
        if hasattr(self,"page_transition"): self.page_transition.finish()
        if self.tray_ready:
            self.hidden=True
            self.root.withdraw()
            # Release the decoded menu thumbnail while it cannot be seen.
            self.release_preview()
        else:
            self.root.iconify()
    def show(self):
        self.hidden=False
        self.root.deiconify()
        if getattr(self,"active_page",None)=="theme":
            self.root.after_idle(self.load_visible_preview)
        self.root.lift()
        try: self.root.focus_force()
        except tk.TclError: pass
    def close(self):
        # The window stays visible while OBS restores its original scene/audio.
        if self.close_pending or self.exiting: return
        if hasattr(self,"update_stop"): self.update_stop.set()
        if self.worker or getattr(self,"update_busy",False) or getattr(self,"shortcut_pending",False):
            self.close_pending=True
            self.show(); self.stop.set()
            self.action.set("Завершаю работу… Возвращаю сцену и звук OBS, если был активен повтор.")
            # OBS RPCs have their own timeouts. Avoid keeping a hidden copy
            # indefinitely if the server is unresponsive.
            self.shutdown_job=self.root.after(75000 if self.worker else 20000,self.destroy)
        else: self.destroy()

    def destroy(self):
        if self.exiting: return
        self.exiting=True
        if hasattr(self,"page_transition"): self.page_transition.finish()
        if hasattr(self,"update_stop"): self.update_stop.set()
        self.stop.set()
        for key in ("poll_job","shutdown_job"):
            job=getattr(self,key,None)
            if job is not None:
                try:self.root.after_cancel(job)
                except (tk.TclError,AttributeError):pass
                setattr(self,key,None)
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

