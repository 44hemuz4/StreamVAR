"""Original urban red/blue esports styling for StreamVAR's CS2 replay."""
from functools import lru_cache
from pathlib import Path
import math, os
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT=Path(__file__).resolve().parents[1]
FONT_DIR=Path(os.environ.get("STREAMVAR_FONT_DIR","/usr/share/fonts/truetype/dejavu"))
BG=ROOT/"assets/themes/cs2/arena_backdrop.jpg"
FONT="DejaVuSansCondensed-Bold.ttf"
NAVY="#11112f"; BLUE="#211254"; RED="#ef1646"; CYAN="#8bf6ec"; WHITE="#fdfcfb"
W,H=1280,720

def font(size):
    return ImageFont.truetype(str(FONT_DIR/FONT),size)

@lru_cache(maxsize=1)
def base():
    with Image.open(BG) as im:
        return ImageOps.fit(im.convert("RGB"),(W,H),Image.Resampling.LANCZOS)

def stamp(im, pos, value, size, color, squeeze=1.0, anchor="mm", shadow=False):
    f=font(size)
    l,t,r,b=f.getbbox(value)
    mask=Image.new("L",(r-l+6,b-t+6))
    ImageDraw.Draw(mask).text((3-l,3-t),value,font=f,fill=255)
    if squeeze!=1: mask=mask.resize((max(1,round(mask.width*squeeze)),mask.height),Image.Resampling.LANCZOS)
    x,y=map(int,pos)
    if anchor=="mm": x-=mask.width//2; y-=mask.height//2
    elif anchor=="lm": y-=mask.height//2
    if shadow: im.paste("#08091d",(x+4,y+5,x+4+mask.width,y+5+mask.height),mask)
    im.paste(color,(x,y,x+mask.width,y+mask.height),mask)

def corner(d,x,y,sx,sy,length,color=WHITE,width=3):
    d.line((x,y,x+sx*length,y),fill=color,width=width)
    d.line((x,y,x,y+sy*length),fill=color,width=width)

def frame(t):
    # Background is an original commissioned graphic with no branding.
    p=1-(1-min(1,max(0,t/.38)))**3
    shift=int((1-p)*95)
    zoom=1+.025*min(1,t/2.2)
    src=base()
    if zoom>1:
        zw,zh=round(W*zoom),round(H*zoom)
        src=src.resize((zw,zh),Image.Resampling.BICUBIC).crop(((zw-W)//2,(zh-H)//2,(zw-W)//2+W,(zh-H)//2+H))
    im=src.copy(); d=ImageDraw.Draw(im)
    # Strong editorial framing and masked racing bars, unlike the old lime arena card.
    d.rectangle((39,37,42,683),fill=WHITE)
    corner(d,42,37,1,1,49)
    corner(d,1236,37,-1,1,45)
    corner(d,1236,683,-1,-1,45)
    corner(d,42,683,1,-1,49)
    d.rectangle((67,65,257,115),fill=RED)
    stamp(im,(162,89),"STREAM",35,WHITE,.76)
    d.rectangle((258,65,337,115),fill=CYAN)
    stamp(im,(297,89),"CS2",29,NAVY,.78)
    # Subtle edge graphic movement, not a fictional scoreboard.
    x=int(1010+38*math.sin(t*2.7))
    d.polygon([(x,0),(x+40,0),(x-28,114),(x-68,114)],fill=RED)
    d.polygon([(x+45,0),(x+52,0),(x-16,114),(x-23,114)],fill=CYAN)
    # A two-line, tall bold editorial headline. Red and cobalt accents only frame it.
    stamp(im,(640+shift,215),"INSTANT",71,WHITE,.76,shadow=True)
    stamp(im,(640-shift,340),"REPLAY",179,WHITE,.87,shadow=True)
    d.rectangle((373,450,907,509),fill=CYAN)
    stamp(im,(640,479),"LAST 30 SECONDS",41,NAVY,.76)
    # Moving thin replay progress rule.
    left,right=374,906
    d.line((left,546,right,546),fill="#412c69",width=4)
    d.line((left,546,left+round((right-left)*min(1,t/1.94)),546),fill=RED,width=4)
    d.rectangle((69,627,119,633),fill=CYAN)
    stamp(im,(131,632),"ROUND HIGHLIGHT",22,WHITE,.84,"lm")
    return im

def overlay():
    im=Image.new("RGBA",(1920,1080)); d=ImageDraw.Draw(im)
    # Compact saturated panels with a cyan strip; central gameplay is transparent.
    d.rectangle((54,55,619,147),fill=NAVY)
    d.rectangle((54,55,192,147),fill=RED)
    stamp(im,(123,101),"STREAM",32,WHITE,.75)
    d.rectangle((192,55,619,60),fill=CYAN)
    stamp(im,(212,80),"CS2",18,CYAN,.88,"lm")
    stamp(im,(212,114),"INSTANT REPLAY",41,WHITE,.79,"lm")
    corner(d,619,147,-1,-1,13,CYAN,3)
    d.rectangle((1646,55,1865,107),fill=CYAN)
    d.rectangle((1660,74,1675,88),fill=RED)
    stamp(im,(1688,81),"NOT LIVE",31,NAVY,.78,"lm")
    d.rectangle((54,965,362,1024),fill=NAVY)
    d.rectangle((54,965,62,1024),fill=RED)
    stamp(im,(77,994),"REPLAY · 30 SEC",30,WHITE,.78,"lm")
    d.rectangle((62,1019,362,1024),fill=CYAN)
    return im
