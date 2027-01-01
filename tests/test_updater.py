import hashlib,json,pathlib,tempfile,unittest,zipfile,sys
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
import updater as u
class Updates(unittest.TestCase):
    def manifest(self,version="2.4",extra=None):
        data={name:("new:"+name).encode() for name in u.ROOT_FILES}
        data["assets/new.png"]=b"picture"
        if extra: data.update(extra)
        raw=json.dumps({"version":version,"files":{n:hashlib.sha256(b).hexdigest() for n,b in data.items()}}).encode()
        return raw,data
    def archive(self,folder,raw,data):
        z=folder/"archive.zip"
        with zipfile.ZipFile(z,"w") as a:
            for n,b in data.items(): a.writestr("StreamVAR-test/"+n,b)
            a.writestr("StreamVAR-test/version.json",raw)
        return z
    def test_numeric_version(self):
        self.assertGreater(u.version_tuple("2.10"),u.version_tuple("2.9"))
        self.assertEqual(u.version_tuple("2.3.0"),u.version_tuple("2.3"))
    def test_malicious_paths(self):
        for name in ("../app.py","assets/../../settings.json","settings.json","assets/CON.txt","assets/evil.","assets/.env"):
            raw,_=self.manifest(extra={name:b"x"})
            with self.assertRaises(ValueError): u.parse_manifest(raw)
    def test_stage_and_install_preserves_settings(self):
        with tempfile.TemporaryDirectory() as d:
            base=pathlib.Path(d); root=base/"root"; root.mkdir(); stage=base/"stage"; stage.mkdir()
            (root/"version.json").write_text('{"version":"2.3"}')
            (root/"settings.json").write_text("private"); (root/"streamvar.log").write_text("log")
            (root/"app.py").write_text("old")
            raw,data=self.manifest()
            u.stage_archive(self.archive(base,raw,data),raw,stage)
            u.install(root,stage,base/"backup")
            self.assertEqual(u.local_version(root),"2.4")
            self.assertEqual((root/"settings.json").read_text(),"private")
            self.assertEqual((root/"streamvar.log").read_text(),"log")
            self.assertEqual((root/"app.py").read_bytes(),data["app.py"])
            self.assertEqual((base/"backup"/"app.py").read_text(),"old")
    def test_bad_hash(self):
        with tempfile.TemporaryDirectory() as d:
            base=pathlib.Path(d); stage=base/"stage"; stage.mkdir()
            raw,data=self.manifest(); data["app.py"]=b"tamper"
            with self.assertRaises(ValueError): u.stage_archive(self.archive(base,raw,data),raw,stage)
    def test_rollback(self):
        with tempfile.TemporaryDirectory() as d:
            base=pathlib.Path(d); root=base/"root"; root.mkdir(); stage=base/"stage"; stage.mkdir()
            (root/"version.json").write_text('{"version":"2.3"}')
            for n in u.ROOT_FILES: (root/n).write_text("old")
            raw,data=self.manifest(); u.stage_archive(self.archive(base,raw,data),raw,stage)
            real=u.os.replace
            def fail(src,dst):
                if pathlib.Path(dst).name=="version.json": raise OSError("test failure")
                real(src,dst)
            with patch.object(u.os,"replace",side_effect=fail):
                with self.assertRaises(OSError): u.install(root,stage,base/"backup")
            self.assertEqual(u.local_version(root),"2.3")
            self.assertTrue(all((root/n).read_text()=="old" for n in u.ROOT_FILES))
            self.assertFalse((root/"assets/new.png").exists())
    def test_check_pins_commit_and_skips_current(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d); (root/"version.json").write_text('{"version":"2.3"}')
            sha="a"*40; ref=json.dumps({"object":{"sha":sha,"type":"commit"}}).encode(); raw,_=self.manifest(); release=json.dumps({"tag_name":"v2.4"}).encode()
            with patch.object(u,"get",side_effect=[release,ref,raw]) as g:
                self.assertEqual(u.check(root),(sha,raw,"2.4"))
                self.assertIn(sha,g.call_args.args[0])
            raw,_=self.manifest("2.3"); release=json.dumps({"tag_name":"v2.3"}).encode()
            with patch.object(u,"get",side_effect=[release,ref,raw]): self.assertIsNone(u.check(root))

class PreviewUpdates(unittest.TestCase):
    def test_select_latest_preview(self):
        def release(n, pre=True):
            tag=f"go-preview-{n}"; name=f"{u.PREVIEW_DIR}-preview{n}-windows-x64.zip"
            base=f"https://github.com/{u.REPO}/releases/download/{tag}/"
            return {"tag_name":tag,"prerelease":pre,"draft":False,"assets":[{"name":name,"browser_download_url":base+name,"size":123},{"name":name+".sha256","browser_download_url":base+name+".sha256","size":100}]}
        with patch.object(u,"get",return_value=json.dumps([release(1),release(2),release(3,False)]).encode()):
            result=u.check(channel="beta")
        self.assertEqual(result[2],"go-preview-2")
    def test_preview_install_separate(self):
        with tempfile.TemporaryDirectory() as d:
            base=__import__('pathlib').Path(d); root=base/"root"; root.mkdir(); work=base/"work"; work.mkdir();stage=work/"stage";stage.mkdir()
            (root/"app.py").write_text("stable");(root/"settings.json").write_text('{"theme":"dark","token":"private"}')
            z=base/"preview.zip"
            with zipfile.ZipFile(z,"w") as a: a.writestr(u.PREVIEW_DIR+"/"+u.PREVIEW,b"MZ"+b"x"*2048)
            u.unpack_preview(z,stage); (work/"beta.json").write_text('{"tag":"go-preview-1"}')
            exe=u.install_preview(root,work)
            self.assertEqual(exe.parent.parent.name,"beta"); self.assertEqual((root/"app.py").read_text(),"stable")
            self.assertNotIn("token",json.loads((exe.parent/"settings-go.json").read_text()))
            self.assertEqual(u.install_preview(root,work),exe)
    def test_preview_traversal(self):
        with tempfile.TemporaryDirectory() as d:
            base=__import__('pathlib').Path(d); z=base/"preview.zip"; stage=base/"stage";stage.mkdir()
            with zipfile.ZipFile(z,"w") as a: a.writestr(u.PREVIEW_DIR+"/assets/../../evil",b"bad")
            with self.assertRaises(ValueError):u.unpack_preview(z,stage)
if __name__=="__main__": unittest.main()
