"""Windows integration tests: no modifications to the real user's startup/desktop."""
import os,pathlib,subprocess,sys,tempfile,unittest,uuid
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
            # Reload the on-disk Unicode link into a fresh native COM object.
            # WScript.Shell's legacy shortcut reader returned blank properties on
            # Unicode link paths in CI, so verify using the Unicode shell interface.
            C=w.C; W=w.W
            ole=C.WinDLL("ole32",use_last_error=True)
            init=w.win_function(ole,"CoInitializeEx",C.c_long,C.c_void_p,W.DWORD)
            uninit=w.win_function(ole,"CoUninitialize",None)
            create=w.win_function(ole,"CoCreateInstance",C.c_long,C.POINTER(w.GUID),C.c_void_p,W.DWORD,C.POINTER(w.GUID),C.POINTER(C.c_void_p))
            clsid=w.guid("00021401-0000-0000-C000-000000000046")
            iid=w.guid("000214F9-0000-0000-C000-000000000046")
            iid_file=w.guid("0000010B-0000-0000-C000-000000000046")
            link=C.c_void_p(); persist=C.c_void_p()
            w.check_hresult(init(None,2),"test init")
            try:
                w.check_hresult(create(C.byref(clsid),None,1,C.byref(iid),C.byref(link)),"test create")
                w.check_hresult(w.com_method(link,0,C.c_long,C.POINTER(w.GUID),C.POINTER(C.c_void_p))(link,C.byref(iid_file),C.byref(persist)),"test query")
                w.check_hresult(w.com_method(persist,5,C.c_long,W.LPCWSTR,W.DWORD)(persist,str(path),0),"test load")
                buf=C.create_unicode_buffer(32768)
                w.check_hresult(w.com_method(link,3,C.c_long,W.LPWSTR,C.c_int,C.c_void_p,W.DWORD)(link,buf,len(buf),None,0),"test target")
                self.assertTrue(os.path.samefile(os.path.expandvars(buf.value),str(w.system_script("wscript.exe"))),buf.value)
                def read_text(index):
                    buf.value=""
                    w.check_hresult(w.com_method(link,index,C.c_long,W.LPWSTR,C.c_int)(link,buf,len(buf)),"test text")
                    return buf.value
                self.assertEqual(read_text(10),subprocess.list2cmdline(w.start_arguments(root)))
                self.assertTrue(os.path.samefile(read_text(8),str(root)))
                icon_index=C.c_int()
                w.check_hresult(w.com_method(link,16,C.c_long,W.LPWSTR,C.c_int,C.POINTER(C.c_int))(link,buf,len(buf),C.byref(icon_index)),"test icon")
                self.assertEqual(icon_index.value,0)
                self.assertTrue(os.path.samefile(os.path.expandvars(buf.value),str(root/"assets"/"streamvar.ico")))
            finally:
                if persist.value: w.com_method(persist,2,W.ULONG)(persist)
                if link.value: w.com_method(link,2,W.ULONG)(link)
                uninit()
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
