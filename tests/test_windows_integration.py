"""Windows integration tests: no modifications to the real user's startup/desktop."""
import json,os,pathlib,subprocess,sys,tempfile,unittest,uuid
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
        with tempfile.TemporaryDirectory() as d:
            base=pathlib.Path(d)
            root=base/"Папка с пробелами"; root.mkdir(); root=root.resolve()
            (root/"assets").mkdir(); (root/"assets"/"streamvar.ico").touch(); (root/"START.vbs").touch()
            target=base/"wscript.exe"; target.touch()
            desktop=base/"Desktop"; desktop.mkdir()
            def save(path,*args): path.touch()
            with patch.object(w,"require_windows"),patch.object(w,"system_script",return_value=target),patch.object(w,"desktop_directory",return_value=desktop),patch.object(w,"save_shell_link",side_effect=save) as native:
                result=w.create_desktop_shortcut(root)
            path,exe,args,work,icon=native.call_args.args
            self.assertEqual(result,desktop/"StreamVAR.lnk")
            self.assertEqual(path,result)
            self.assertEqual(exe,target)
            self.assertIn('"'+str(root/"START.vbs")+'"',args)
            self.assertNotIn("--tray",args)
            self.assertEqual(work,root)
            self.assertEqual(icon,root/"assets"/"streamvar.ico")
    def test_hresult_reports_specific_stage(self):
        w.check_hresult(0,"ok"); w.check_hresult(1,"ok")
        with self.assertRaisesRegex(OSError,"Сохранение.*0x80070005"):
            w.check_hresult(-2147024891,"Сохранение")
    @unittest.skipUnless(sys.platform=="win32","native Windows test")
    def test_native_shortcut_with_unicode_and_spaces(self):
        # Never create files on the actual desktop in CI.
        with tempfile.TemporaryDirectory() as d:
            base=pathlib.Path(d)
            root=base/"Папка стримера"; root.mkdir(); root=root.resolve()
            (root/"assets").mkdir()
            (root/"assets"/"streamvar.ico").write_bytes((w.ROOT/"assets"/"streamvar.ico").read_bytes())
            (root/"START.vbs").write_text("WScript.Quit 0")
            desktop=base/"Рабочий стол"; desktop.mkdir()
            with patch.object(w,"desktop_directory",return_value=desktop):
                path=w.create_desktop_shortcut(root)
                # Re-creating an existing link must work too.
                self.assertEqual(w.create_desktop_shortcut(root),path)
            self.assertTrue(path.is_file())
            self.assertGreater(path.stat().st_size,76)
            # Verify properties via an independent Windows shell shortcut reader.
            env=dict(os.environ,SV_LINK=str(path),SV_TARGET=str(w.system_script("wscript.exe")),
                     SV_ARGS=subprocess.list2cmdline(w.start_arguments(root)),SV_ROOT=str(root),
                     SV_ICON=str(root/"assets"/"streamvar.ico"))
            script=r"""$ErrorActionPreference='Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$link=(New-Object -ComObject WScript.Shell).CreateShortcut($env:SV_LINK)
@{Target=$link.TargetPath; Arguments=$link.Arguments; WorkingDirectory=$link.WorkingDirectory; Icon=$link.IconLocation} | ConvertTo-Json -Compress
"""
            result=subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",script],
                                  env=env,capture_output=True,timeout=30)
            self.assertEqual(result.returncode,0,result.stderr.decode(errors="replace"))
            info=json.loads(result.stdout.decode("utf-8-sig"))
            # Shell links may use expanded environment variables and short DOS paths.
            target=os.path.expandvars(info["Target"])
            self.assertTrue(os.path.isfile(target),repr(info))
            self.assertTrue(os.path.samefile(target,env["SV_TARGET"]),repr(info))
            self.assertEqual(info["Arguments"],env["SV_ARGS"])
            self.assertTrue(os.path.samefile(os.path.expandvars(info["WorkingDirectory"]),str(root)),repr(info))
            icon,index=info["Icon"].rsplit(",",1)
            self.assertEqual(index.strip(),"0")
            self.assertTrue(os.path.samefile(os.path.expandvars(icon),env["SV_ICON"]),repr(info))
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
