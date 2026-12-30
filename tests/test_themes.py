"""Catalog, assets and local preference tests (no OBS needed)."""
import sys,pathlib,tempfile,unittest,json
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from themes import THEMES,DEFAULT_THEME,get_theme,load_theme,save_theme
class Themes(unittest.TestCase):
    def test_all_assets(self):
        self.assertEqual(set(THEMES),{"bundesliga","premier","ligue1","laliga","seriea","rpl","cs2","dota","blocks"})
        for key,theme in THEMES.items():
            with self.subTest(key=key):
                self.assertEqual(theme.validate(),theme)
                self.assertTrue(theme.preview.is_file())
                self.assertGreater(theme.intro.stat().st_size,10000)
                self.assertGreater(theme.overlay.stat().st_size,1000)
    def test_game_cues_are_separate(self):
        sounds=pathlib.Path(__file__).resolve().parents[1]/"assets"/"sounds"
        clips=[(sounds/(key+".m4a")).read_bytes() for key in ("cs2","dota","blocks")]
        self.assertTrue(all(len(c)>1000 for c in clips))
        self.assertEqual(len(set(clips)),3)
    def test_preference_roundtrip_and_no_credentials(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"settings.json"
            self.assertEqual(load_theme(p),DEFAULT_THEME)
            for key in THEMES:
                self.assertTrue(save_theme(key,p))
                self.assertEqual(load_theme(p),key)
                self.assertEqual(json.loads(p.read_text()),{"theme":key})
    def test_corrupted_preference(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"settings.json"
            for bad in ("not json", "[]", '{"theme":[]}', '{"theme":"unknown"}'):
                p.write_text(bad)
                self.assertEqual(load_theme(p),DEFAULT_THEME)
    def test_invalid_theme(self):
        with self.assertRaises(ValueError): get_theme("../wrong")
if __name__=="__main__": unittest.main(verbosity=2)
