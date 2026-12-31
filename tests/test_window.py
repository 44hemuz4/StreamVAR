"""Headless tests of app lifecycle. Native Windows tray needs a Windows desktop."""
import pathlib,sys,queue,threading,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from app import App,ACTIVE_POLL_MS,IDLE_TRAY_POLL_MS,IDLE_WINDOW_POLL_MS,MAX_EVENTS_PER_TICK
class Dummy:
    def __init__(self): self.calls=[]
    def __getattr__(self,n):
        return lambda *a,**kw:self.calls.append((n,a,kw))
class Lifecycle(unittest.TestCase):
    def make(self):
        a=App.__new__(App); a.root=Dummy(); a.tray=Dummy(); a.events=queue.Queue()
        a.tray_ready=True; a.hidden=False; a.close_pending=False; a.exiting=False
        a.worker=None; a.controller=None; a.stop=threading.Event(); a.action=Dummy()
        a.state=Dummy(); a.hotstatus=Dummy(); a.tray_hint=Dummy()
        a.connect_button=Dummy(); a.setup_button=Dummy(); a.test_button=Dummy(); a.play_button=Dummy()
        a.cooldown=0; a.theme_menu=Dummy()
        return a
    def test_close_button_requests_exit_not_hide(self):
        a=self.make();a.worker=object();a.close()
        self.assertTrue(a.close_pending);self.assertTrue(a.stop.is_set())
        self.assertFalse(a.hidden);self.assertFalse(a.exiting)
        a.events.put(("done",False));a.poll()
        self.assertTrue(a.exiting)
    def test_close_cancels_update(self):
        a=self.make();a.update_busy=True;a.update_stop=threading.Event()
        a.close();self.assertTrue(a.update_stop.is_set())
        a.events.put(("update_error","Отменено"));a.poll()
        self.assertTrue(a.exiting)
    def test_close_button_hides_without_cancel(self):
        a=self.make(); a.worker=object(); a.hide()
        self.assertTrue(a.hidden); self.assertFalse(a.stop.is_set())
        self.assertEqual(a.root.calls[0][0],"withdraw")
        self.assertFalse(a.close_pending)
    def test_tray_restore(self):
        a=self.make(); a.hide(); a.events.put(("trayopen",None)); a.poll()
        self.assertFalse(a.hidden); self.assertTrue(any(c[0]=="deiconify" for c in a.root.calls))
    def test_hotkey_works_while_hidden(self):
        a=self.make(); a.hide(); called=[]; a.launch=called.append
        a.events.put(("hotkey",1)); a.poll(); self.assertEqual(called,["play"])
    def test_no_tray_falls_back_to_minimize(self):
        a=self.make(); a.tray_ready=False; a.hide()
        self.assertFalse(a.hidden); self.assertEqual(a.root.calls[0][0],"iconify")
    def test_lost_tray_restores_window(self):
        a=self.make(); a.hide(); a.events.put(("trayready",False)); a.poll()
        self.assertFalse(a.hidden); self.assertTrue(any(c[0]=="deiconify" for c in a.root.calls))
    def test_tray_quit_waits_for_worker(self):
        a=self.make(); a.hide(); a.worker=object(); a.events.put(("trayexit",None)); a.poll()
        self.assertTrue(a.close_pending); self.assertTrue(a.stop.is_set()); self.assertFalse(a.exiting)
        a.events.put(("done",True)); a.poll(); self.assertTrue(a.exiting)
        self.assertEqual(a.tray.calls[0][0],"stop")
        self.assertEqual(a.root.calls[-1][0],"destroy")
    def test_hidden_idle_poll_is_slower(self):
        a=self.make(); a.hide(); a.poll()
        self.assertEqual(a.root.calls[-1][1][0],IDLE_TRAY_POLL_MS)
        a.worker=object(); a.poll()
        self.assertEqual(a.root.calls[-1][1][0],ACTIVE_POLL_MS)
        a.worker=None; a.show(); a.poll()
        self.assertEqual(a.root.calls[-1][1][0],IDLE_WINDOW_POLL_MS)
    def test_hidden_preview_is_released_and_reloaded(self):
        a=self.make(); a.preview=Dummy(); a.preview_image=object()
        a.hide()
        self.assertIsNone(a.preview_image)
        self.assertEqual(a.preview.calls[-1][2],{"image":""})
        loaded=[]; a.update_preview=lambda:loaded.append(True)
        a.active_page="live"; a.show()
        self.assertEqual(loaded,[])
        a.active_page="theme"; a.load_visible_preview()
        self.assertEqual(loaded,[True])
    def test_poll_budget_preserves_pending_events(self):
        a=self.make()
        for i in range(MAX_EVENTS_PER_TICK+4): a.events.put(("status",str(i)))
        a.poll()
        self.assertEqual(a.events.qsize(),4)
        self.assertEqual(a.root.calls[-1][1][0],10)
        a.poll()
        self.assertTrue(a.events.empty())

    def test_shutdown_cancels_native_callbacks(self):
        a=self.make();a.poll_job='poll';a.shutdown_job='shutdown';a.close()
        self.assertIn(('after_cancel',('poll',),{}),a.root.calls)
        self.assertIn(('after_cancel',('shutdown',),{}),a.root.calls)
        self.assertIsNone(a.poll_job)
        self.assertIsNone(a.shutdown_job)
    def test_quit_when_idle(self):
        a=self.make(); a.events.put(("trayexit",None)); a.poll()
        self.assertTrue(a.exiting); self.assertEqual(a.root.calls[-1][0],"destroy")
if __name__=="__main__": unittest.main(verbosity=2)
