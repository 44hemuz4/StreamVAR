"""Windows integration tests: no modifications to the real user's startup/desktop."""
import os,pathlib,subprocess,sys,unittest,uuid
from unittest.mock import patch,MagicMock
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from tools import windows_integration as w

class Integration(unittest.TestCase):
    def test_autorun_command_uses_hidden_launcher_and_tray(self):
        with patch.dict(os.environ,{"SystemRoot":r"C:\Windows"}):
            cmd=w.run_command(pathlib.Path("folder with spaces"))
        self.assertIn("wscript.exe",cmd)
        self.assertIn("START.vbs",cmd)
        self.assertIn("--tray",cmd)
        self.assertIn('"',cmd)
    def test_registry_enable_and_disable(self):
        reg=MagicMock()
        with patch.dict(sys.modules,{"winreg":reg}),patch.object(w,"require_windows"),patch.object(w,"startup_enabled",side_effect=[True,False]),patch.dict(os.environ,{"SystemRoot":r"C:\Windows"}):
            self.assertTrue(w.set_startup(True))
            key=reg.CreateKeyEx.return_value.__enter__.return_value
            reg.SetValueEx.assert_called_once_with(key,w.RUN_NAME,0,reg.REG_SZ,w.run_command())
            self.assertFalse(w.set_startup(False))
            reg.DeleteValue.assert_called_once_with(reg.OpenKey.return_value.__enter__.return_value,w.RUN_NAME)
    def test_shortcut_targets_launcher_and_icon(self):
        with patch.object(w,"require_windows"),patch.dict(os.environ,{"SystemRoot":r"C:\Windows"}),patch.object(w.subprocess,"run",return_value=subprocess.CompletedProcess([],0)) as run:
            w.create_desktop_shortcut()
        args=run.call_args.args[0]
        self.assertIn("cscript.exe",args[0])
        self.assertIn("create_shortcut.vbs",args[3])
        self.assertIn("wscript.exe",args[4])
        self.assertIn("START.vbs",args[5])
        self.assertNotIn("--tray",args[5])
        self.assertTrue(args[7].endswith("streamvar.ico"))
    @unittest.skipUnless(sys.platform=="win32","native Windows test")
    def test_native_single_instance_signal(self):
        suffix=uuid.uuid4().hex
        with patch.object(w,"MUTEX_NAME",w.MUTEX_NAME+"."+suffix),patch.object(w,"EVENT_NAME",w.EVENT_NAME+"."+suffix):
            a=w.SingleInstance()
            try:
                b=w.SingleInstance()
                try:
                    self.assertTrue(a.primary)
                    self.assertFalse(b.primary)
                    self.assertFalse(a.should_show())
                    b.request_show()
                    self.assertTrue(a.should_show())
                    self.assertFalse(a.should_show())
                finally: b.close()
            finally: a.close()
if __name__=="__main__": unittest.main()
