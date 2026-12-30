"""Original embroidered championship styling for StreamVAR's Dota theme."""
import math
from functools import lru_cache
from pathlib import Path
import os
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT=Path(__file__).resolve().parents[1]
FONT_DIR=Path(os.environ.get("STREAMVAR_FONT_DIR","/usr/share/fonts/truetype/dejavu"))
BG=ROOT/"assets/themes/dota/embroidered_backdrop.jpg"
GOLD="#dfb75e"; LIGHT="#f9e3a9"; SHADOW="#201408"
SERIF="DejaVuSerif.ttf"; ITALIC="DejaVuSerif-Italic.ttf"; BOLD="DejaVuSerif-Bold.ttf"
W,H=1280,720

def font(size,kind=SERIF):
    return ImageFont.truetype(str(FONT_DIR/kind),size)

@lru_cache(maxsize=1)
def base():
    with Image.open(BG) as im:
        return ImageOps.fit(im.convert("RGB"),(W,H),Image.Resampling.LANCZOS)

def gold_text(im,xy,value,size,kind=SERIF,anchor="mm",thread=True):
    """Gold satin lettering, rendered in the same family as the stitched patch."""
    f=font(size,kind)
    l,t,r,b=f.getbbox(value)
    mask=Image.new("L",(r-l+8,b-t+8))
    ImageDraw.Draw(mask).text((4-l,4-t),value,font=f,fill=255)
    w,h=mask.size
    x,y=map(int,xy)
    if anchor=="mm": x-=w//2; y-=h//2
    elif anchor=="lm": y-=h//2
    shadow=Image.new("RGBA",(w,h),"#100b04")
    im.paste(shadow,(x+2,y+3),mask)
    grad=Image.new("RGB",(w,h)); d=ImageDraw.Draw(grad)
    stops=((250,231,173),(194,142,52),(245,216,141))
    for j in range(h):
        p=j/max(1,h-1)*2; idx=min(1,int(p)); u=p-idx
        color=tuple(round(a+(b-a)*u) for a,b in zip(stops[idx],stops[idx+1]))
        d.line((0,j,w,j),fill=color)
    if thread and size>=26:
        for xx in range(-h,w,5):
            d.line((xx,0,xx+h,h),fill=(191,145,67),width=1)
    im.paste(grad,(x,y),mask)

def leaf(d,x,y,s,c):
    d.polygon([(x,y-s),(x+s,y),(x,y+s),(x-s,y)],fill=c)

def frame(t):
    im=base().copy()
    # Restrained motion: drifting flecks, subtly appearing typography and gold thread.
    d=ImageDraw.Draw(im)
    for i in range(25):
        x=(i*167+90+int(t*(6+i%4)))%W
        y=(i*113+40-int(t*(9+i%3)))%H
        if 110<y<650 and 95<x<560: continue
        r=1+(i%3==0)
        level=(math.sin(t*2.7+i*2.13)+1)/2
        if level>.35:
            d.ellipse((x-r,y-r,x+r,y+r),fill=(int(100+110*level),int(70+93*level),int(26+55*level)))
    text=im.copy()
    d=ImageDraw.Draw(text)
    cx=915
    gold_text(text,(cx,218),"The International",52,ITALIC)
    d.line((cx-222,259,cx+222,259),fill="#8d6830",width=1)
    for i in (-1,0,1): leaf(d,cx+i*16,259,3,GOLD)
    gold_text(text,(cx,336),"BATTLE REPLAY",56,BOLD)
    gold_text(text,(cx,397),"LAST 30 SECONDS",24,SERIF,thread=False)
    # Embroidered rule is drawn progressively, not a generic solid progress bar.
    left,right=685,1145
    d.line((left,464,right,464),fill="#5d4520",width=1)
    finish=int(left+(right-left)*min(1,max(0,t/1.94)))
    for x in range(left,finish,7): d.line((x,463,x+4,466),fill=GOLD,width=2)
    if finish>left: leaf(d,finish,464,4,LIGHT)
    gold_text(text,(cx,509),"DOTA 2  ·  MOMENT OF THE MATCH",17,SERIF,thread=False)
    # Fade-in over the first fraction of a second; background always remains visible.
    return Image.blend(im,text,min(1,max(.0,t/.38)))

def patch(im,bounds):
    """Textile-backed legible overlay, with double rows of sewn gold edging."""
    x,y,w,h=bounds
    texture=base().crop((625,110,1215,600)).resize((w,h),Image.Resampling.LANCZOS)
    texture=Image.blend(texture,Image.new("RGB",(w,h),"#22170c"),.7)
    alpha=Image.new("L",(w,h)); a=ImageDraw.Draw(alpha)
    a.rounded_rectangle((0,0,w-1,h-1),radius=11,fill=255)
    im.paste(texture,(x,y),alpha)
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((x+1,y+1,x+w-2,y+h-2),radius=10,outline="#8c6228",width=3)
    d.rounded_rectangle((x+5,y+5,x+w-6,y+h-6),radius=7,outline="#d4ab58",width=1)
    for xx in range(x+12,x+w-10,6):
        d.line((xx,y+4,xx+3,y+7),fill="#e1bd70",width=1)
        d.line((xx,y+h-8,xx+3,y+h-5),fill="#e1bd70",width=1)
    for yy in range(y+13,y+h-10,6):
        d.line((x+4,yy,x+7,yy+3),fill="#ba914b",width=1)
        d.line((x+w-8,yy,x+w-5,yy+3),fill="#ba914b",width=1)

def overlay():
    im=Image.new("RGBA",(1920,1080))
    patch(im,(54,55,595,102))
    patch(im,(1641,55,224,56))
    patch(im,(54,965,300,59))
    d=ImageDraw.Draw(im)
    # Mini embroidered medallion derived from the new original background, not official artwork.
    icon=base().crop((35,45,620,630)).resize((87,87),Image.Resampling.LANCZOS)
    mask=Image.new("L",(87,87))
    ImageDraw.Draw(mask).ellipse((1,1,85,85),fill=255)
    im.paste(icon,(65,62),mask)
    d.ellipse((65,62,151,148),outline="#d4ab58",width=2)
    gold_text(im,(171,85),"The International",25,ITALIC,"lm",False)
    gold_text(im,(171,121),"BATTLE REPLAY",30,BOLD,"lm")
    leaf(d,1661,82,5,GOLD)
    gold_text(im,(1679,82),"NOT LIVE",21,BOLD,"lm",False)
    gold_text(im,(204,994),"REPLAY · 30 SEC",23,BOLD,"mm",False)
    return im
