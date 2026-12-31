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
    make("cs2","CS2 · Stream","EN · Красный, тёмно-синий, бирюза · городской киберспортивный стиль.","#8bf6ec"),
    make("dota","Dota 2 · Золотая вышивка","EN · Тёмно-коричневая ткань, золотая вышивка и чемпионская нашивка.","#dfb75e"),
    make("blocks","Minecraft · Блочный мир","EN · Пиксельные блоки, зелёные холмы и древесные панели.","#a8e066"),
)}
def get_theme(key):
    if key not in THEMES: raise ValueError(f"Неизвестная тема: {key}")
    return THEMES[key]
def read_preferences(path=PREFERENCES):
    """Only allow known, non-sensitive preference keys."""
    try:
        data=json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(data,dict): return {}
        result={}
        key=data.get("theme")
        if isinstance(key,str) and key in THEMES: result["theme"]=key
        if isinstance(data.get("hw_decode"),bool): result["hw_decode"]=data["hw_decode"]
        ui=data.get("ui_theme")
        if ui in ("dark","light"): result["ui_theme"]=ui
        return result
    except (OSError,ValueError,TypeError): return {}
def load_theme(path=PREFERENCES):
    return read_preferences(path).get("theme",DEFAULT_THEME)
def load_hw_decode(path=PREFERENCES):
    return read_preferences(path).get("hw_decode",False)
def save_preference(name,value,path):
    path=Path(path); tmp=path.with_name(path.name+".tmp")
    try:
        data=read_preferences(path); data[name]=value
        tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        os.replace(tmp,path)
        return True
    except OSError:
        logging.exception("Could not save preference")
        try: tmp.unlink(missing_ok=True)
        except OSError: pass
        return False
def save_theme(key,path=PREFERENCES):
    get_theme(key)
    return save_preference("theme",key,path)
def save_hw_decode(enabled,path=PREFERENCES):
    return save_preference("hw_decode",bool(enabled),path)

def load_ui_theme(path=PREFERENCES):
    return read_preferences(path).get("ui_theme","dark")
def save_ui_theme(theme,path=PREFERENCES):
    if theme not in ("dark","light"): raise ValueError("Неизвестная тема окна")
    return save_preference("ui_theme",theme,path)
