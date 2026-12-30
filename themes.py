"""Theme catalog and non-sensitive local preferences."""
from pathlib import Path
from dataclasses import dataclass
import json, logging, os
ROOT=Path(__file__).resolve().parent
ASSETS=ROOT/"assets"
DEFAULT_THEME="bundesliga"
PREFERENCES=ROOT/"settings.json"
@dataclass(frozen=True)
class Theme:
    key:str
    label:str
    description:str
    directory:Path
    accent:str
    @property
    def intro(self): return self.directory/"var_intro.mp4"
    @property
    def overlay(self): return self.directory/"replay_overlay.png"
    @property
    def preview(self): return self.directory/"menu_preview.png"
    def validate(self):
        for path in (self.intro,self.overlay):
            if not path.is_file(): raise FileNotFoundError(f"Файл темы отсутствует: {path.name}. Распакуйте архив полностью.")
        return self
def make(key,label,description,accent):
    return Theme(key,label,description,ASSETS if key==DEFAULT_THEME else ASSETS/"themes"/key,accent)
THEMES={t.key:t for t in (
    make("bundesliga","Бундеслига · Германия","DE · Красный, белый, чёрный · динамичная диагональная графика.","#e11d3b"),
    make("premier","АПЛ · Англия","EN · Фиолетовый и мятный · современная графика с округлыми панелями.","#44efbf"),
    make("ligue1","Лига 1 · Франция","FR · Глубокий синий и лайм · контрастная геометрия.","#dcff3e"),
    make("laliga","Ла Лига · Испания","ES · Коралловый и золото · энергичная графика с кругами.","#ffdb69"),
    make("seriea","Серия А · Италия","IT · Насыщенный синий, бирюза и итальянский триколор · геометрические панели.","#40dfff"),
    make("rpl","РПЛ · Россия","RU · Холодный синий и голубой · угловатые спортивные панели.","#81d2f3"),
    make("cs2","CS2 · BLAST Pro Series","EN · Энергичная арена: графит, лайм и бирюзовые импульсы.","#d9ff37"),
    make("dota","Dota 2 · The International","EN · Тёмно-коричневая ткань, золотая вышивка и чемпионская нашивка.","#dfb75e"),
    make("blocks","Minecraft · Блочный мир","EN · Пиксельные блоки, зелёные холмы и древесные панели.","#a8e066"),
)}
def get_theme(key):
    if key not in THEMES: raise ValueError(f"Неизвестная тема: {key}")
    return THEMES[key]
def load_theme(path=PREFERENCES):
    try:
        data=json.loads(Path(path).read_text(encoding="utf-8"))
        key=data.get("theme") if isinstance(data,dict) else None
        return key if isinstance(key,str) and key in THEMES else DEFAULT_THEME
    except (OSError,ValueError,TypeError): return DEFAULT_THEME
def save_theme(key,path=PREFERENCES):
    get_theme(key)
    path=Path(path); tmp=path.with_name(path.name+".tmp")
    try:
        # Store only a theme identifier; never persist OBS credentials.
        tmp.write_text(json.dumps({"theme":key},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        os.replace(tmp,path)
        return True
    except OSError:
        logging.exception("Could not save theme choice")
        try: tmp.unlink(missing_ok=True)
        except OSError: pass
        return False
