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
            sha="a"*40; ref=json.dumps({"object":{"sha":sha}}).encode(); raw,_=self.manifest()
            with patch.object(u,"get",side_effect=[ref,raw]) as g:
                self.assertEqual(u.check(root),(sha,raw,"2.4"))
                self.assertIn(sha,g.call_args.args[0])
            raw,_=self.manifest("2.3")
            with patch.object(u,"get",side_effect=[ref,raw]): self.assertIsNone(u.check(root))
if __name__=="__main__": unittest.main()
