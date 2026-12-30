"""Build original sports, esports and voxel-inspired media. Pillow + FFmpeg.
Football themes reuse the original whistle; game themes use their own cues.
No official logos, photographs, broadcast assets or third-party graphics.
"""
from pathlib import Path
import argparse, math, os, subprocess
from PIL import Image, ImageDraw, ImageFont
ROOT=Path(__file__).resolve().parents[1]
ASSETS=ROOT/"assets"
FONT_DIR=Path(os.environ.get("STREAMVAR_FONT_DIR","/usr/share/fonts/truetype/dejavu"))
BOLD="DejaVuSansCondensed-Bold.ttf"; ITALIC="DejaVuSansCondensed-BoldOblique.ttf"; REG="DejaVuSans.ttf"
W,H=1280,720
PALETTES={
    "bundesliga":("#14161a","#b9102a","#ed203c","#fafafa","BUNDESLIGA"),
    "premier":("#210b3c","#532583","#44efbf","#fafbff","PREMIER LEAGUE"),
    "ligue1":("#101a27","#283e50","#dcff3e","#f4f7ed","LIGUE 1"),
    "laliga":("#e64e43","#922d4c","#ffdb69","#fffbec","LALIGA"),
    "seriea":("#071333","#123ea8","#40dfff","#f5f9ff","SERIE A"),
    "rpl":("#101f42","#224875","#81d2f3","#f1f7fc","РПЛ"),
    "cs2":("#0d1218","#222a31","#d9ff37","#f3f6f7","CS2 · BLAST PRO SERIES"),
    "dota":("#1c101e","#482237","#f6cf84","#fff1d2","DOTA 2 · THE INTERNATIONAL"),
    "blocks":("#243b26","#63442e","#a8e066","#fff4d5","MINECRAFT · BLOCK WORLD"),
}
COPY={
    "bundesliga":("VIDEOPRÜFUNG","LETZTE 30 SEKUNDEN","WIEDERHOLUNG","NICHT LIVE","30 SEK. · WIEDERHOLUNG"),
    "premier":("VAR CHECK","LAST 30 SECONDS","INCIDENT REPLAY","NOT LIVE","REPLAY · 30 SEC"),
    "ligue1":("VÉRIFICATION VIDÉO","30 DERNIÈRES SECONDES","RALENTI DE L’ACTION","PAS EN DIRECT","RALENTI · 30 S"),
    "laliga":("REVISIÓN VAR","ÚLTIMOS 30 SEGUNDOS","REPETICIÓN DE LA JUGADA","NO ES DIRECTO","REPETICIÓN · 30 S"),
    "seriea":("CONTROLLO VAR","ULTIMI 30 SECONDI","REPLAY DELL’AZIONE","NON IN DIRETTA","REPLAY · 30 SEC"),
    "rpl":("ВИДЕОПРОВЕРКА","ПОСЛЕДНИЕ 30 СЕКУНД","ПОВТОР ЭПИЗОДА","НЕ ПРЯМОЙ ЭФИР","ПОВТОР · 30 СЕК"),
    "cs2":("INSTANT REPLAY","LAST 30 SECONDS","ROUND HIGHLIGHT","NOT LIVE","REPLAY · 30 SEC"),
    "dota":("BATTLE REPLAY","LAST 30 SECONDS","MOMENT OF THE MATCH","NOT LIVE","REPLAY · 30 SEC"),
    "blocks":("REPLAY","LAST 30 SECONDS","A MOMENT IN THE WORLD","NOT LIVE","REPLAY · 30 SEC"),
}
def font(s,kind=BOLD): return ImageFont.truetype(str(FONT_DIR/kind),s)
def txt(d,xy,s,n,col,kind=BOLD,anchor=None):
    d.text(xy,s,fill=col,font=font(n,kind),anchor=anchor)
def box(d,xy,col,r=0):
    if r: d.rounded_rectangle(xy,radius=r,fill=col)
    else: d.rectangle(xy,fill=col)
def poly(d,pts,color): d.polygon(pts,fill=color)
def progress(d,x,y,w,t,color,base):
    box(d,(x,y,x+w,y+8),base,4)
    finish=x+max(8,int(w*min(1,t/1.94)))
    box(d,(x,y,finish,y+8),color,4)
def screen(d,x,y,col,scale=1):
    w=76*scale; h=52*scale; thick=max(2,int(5*scale))
    d.rounded_rectangle((x,y,x+w,y+h),radius=6*scale,outline=col,width=thick)
    poly(d,[(x+28*scale,y+13*scale),(x+50*scale,y+26*scale),(x+28*scale,y+39*scale)],col)
    d.line((x+w/2,y+h,x+w/2,y+h+11*scale),fill=col,width=thick)
    d.line((x+22*scale,y+h+11*scale,x+54*scale,y+h+11*scale),fill=col,width=thick)
def pixel_text(im,xy,value,size,fill,anchor="mm"):
    # Rasterize at a low resolution and upscale to create original square lettering.
    factor=3 if size<70 else 5
    f=font(max(8,size//factor))
    bounds=f.getbbox(value)
    mask=Image.new("RGBA",(bounds[2]-bounds[0]+4,bounds[3]-bounds[1]+4))
    ImageDraw.Draw(mask).text((2-bounds[0],2-bounds[1]),value,font=f,fill=fill)
    mask=mask.resize((mask.width*factor,mask.height*factor),Image.Resampling.NEAREST)
    x,y=xy
    if anchor=="mm": x-=mask.width//2; y-=mask.height//2
    im.paste(mask,(int(x),int(y)),mask)

def cube(d,x,y,s,top,left,right):
    h=s//2
    poly(d,[(x,y),(x+s,y-h),(x+2*s,y),(x+s,y+h)],top)
    poly(d,[(x,y),(x+s,y+h),(x+s,y+h+s),(x,y+s)],left)
    poly(d,[(x+s,y+h),(x+2*s,y),(x+2*s,y+s),(x+s,y+h+s)],right)

def game_frame(key,t):
    bg,mid,accent,white,name=PALETTES[key]
    im=Image.new("RGB",(W,H),bg); d=ImageDraw.Draw(im)
    p=1-(1-min(1,t/.40))**3
    shift=int((1-p)*155); drift=int(42*math.sin(t*2))
    headline,detail,replay,notlive,short=COPY[key]
    if key=="cs2":
        # Fast arena LED geometry and original broadcast graphics.
        for j in range(0,H,48): d.line((0,j,W,j),fill="#1b252c",width=1)
        for i in range(-400,1600,96): d.line((i+drift,0,i-280+drift,H),fill="#1f323b",width=2)
        poly(d,[(900+drift,0),(1280,0),(1280,720),(600+drift,720)],"#172e36")
        poly(d,[(1160+drift,0),(1280,0),(1280,720),(875+drift,720)],"#273b41")
        poly(d,[(0,0),(455,0),(380,75),(0,75)],accent)
        txt(d,(73,39),name,23,bg,BOLD,"lm")
        x=90-shift; y=196
        poly(d,[(x+14,y+16),(x+1110,y+16),(x+1035,y+363),(x+14,y+363)],"#05080b")
        poly(d,[(x,y),(x+1100,y),(x+1020,y+345),(x,y+345)],mid)
        poly(d,[(x,y),(x+317,y),(x+260,y+345),(x,y+345)],accent)
        # Rewind/play mark (no tournament logo).
        poly(d,[(x+77,y+79),(x+171,y+28),(x+171,y+130)],bg)
        poly(d,[(x+145,y+79),(x+239,y+28),(x+239,y+130)],bg)
        txt(d,(x+141,y+211),"30s",100,bg,ITALIC,"mm")
        txt(d,(x+350,y+72),headline,66,white,ITALIC)
        txt(d,(x+354,y+167),detail,29,accent)
        progress(d,x+354,y+263,603,t,accent,"#40545c")
        for i in range(4): poly(d,[(90+i*39,596),(114+i*39,596),(102+i*39,613),(78+i*39,613)],accent)
        txt(d,(78,662),replay,23,white)
    elif key=="dota":
        # Layered crystal facets, metallic gold framing and arena glow.
        for i in range(10):
            x=70+i*145+drift
            poly(d,[(x,-130),(x+120,95),(x,320),(x-120,95)],("#352037","#2a162b")[i%2])
        for r in (235,285,335,385):
            d.ellipse((640-r,360-r,640+r,360+r),outline="#60404e",width=2)
        poly(d,[(0,720),(0,315),(240,575),(370,720)],"#361c32")
        poly(d,[(1280,0),(1280,720),(1060,620),(940,250)],"#41213a")
        txt(d,(76,70),name,26,accent)
        y=177; x=92+shift
        poly(d,[(x+16,y+12),(x+1098,y+12),(x+1018,y+371),(x+16,y+371)],"#120919")
        poly(d,[(x,y),(x+1080,y),(x+1010,y+352),(x,y+352)],mid)
        d.line((x,y,x+1080,y,x+1010,y+352,x,y+352,x,y),fill=accent,width=3)
        cx=x+185; cy=y+176
        poly(d,[(cx,cy-139),(cx+137,cy),(cx,cy+139),(cx-137,cy)],"#a9784b")
        poly(d,[(cx,cy-119),(cx+116,cy),(cx,cy+119),(cx-116,cy)],"#5b3048")
        poly(d,[(cx,cy-119),(cx+116,cy),(cx,cy+17)],"#c18e55")
        poly(d,[(cx,cy-119),(cx-116,cy),(cx,cy+17)],"#f6cf84")
        poly(d,[(cx-33,cy-48),(cx+51,cy),(cx-33,cy+48)],white)
        txt(d,(x+362,y+69),headline,64,white)
        txt(d,(x+367,y+158),detail,28,accent)
        progress(d,x+367,y+263,570,t,accent,"#755160")
        txt(d,(78,662),replay,23,accent)
    else:
        # Original voxel landscape; no textures or game assets are sampled.
        for j in range(18):
            color=(37+j*3,84+j*4,91+j*3)
            box(d,(0,j*32,1280,(j+1)*32),color)
        for x,y in [(100,115),(380,74),(875,118),(1110,49)]:
            for a,b in [(0,0),(1,0),(2,0),(1,-1)]:
                box(d,(x+32*a+drift//4,y+32*b,x+32*(a+1)+drift//4,y+32*(b+1)),"#c9e6d6")
        for i in range(16):
            x=i*80; h=460-int(75*math.sin(i*1.1))
            box(d,(x,h,x+80,720),"#476b39")
            box(d,(x,h,x+80,h+25),"#83b85b")
            for j in range(3):
                box(d,(x+(i*19+j*23)%67,h+45+j*47,x+(i*19+j*23)%67+10,h+55+j*47),"#395833")
        for i,(x,y) in enumerate([(7,575),(104,625),(1120,565),(1200,615)]):
            cube(d,x,y+int(5*math.sin(t*3+i)),48,"#a3cc63","#74523d","#503d2c")
        box(d,(58,48,455,102),"#233723")
        pixel_text(im,(74,60),name,23,white,"lt")
        x=171; y=192+int((1-p)*100)
        box(d,(x+15,y+15,x+952,y+337),"#1b281b")
        box(d,(x,y,x+940,y+322),"#78503a")
        box(d,(x,y,x+940,y+25),"#aed76a")
        box(d,(x+12,y+25,x+928,y+307),"#344b2e")
        # Wood/stone block-like corner tiles.
        for cx in (x,x+892):
            for cy in (y+25,y+274):
                box(d,(cx,cy,cx+48,cy+48),"#a87a4f")
                box(d,(cx+8,cy+8,cx+40,cy+40),"#855b3c")
        cube(d,x+56,y+113,43,"#c1df7a","#8d6448","#5b4836")
        cube(d,x+110,y+156,35,"#c1df7a","#8d6448","#5b4836")
        pixel_text(im,(x+548,y+107),headline,101,white)
        pixel_text(im,(x+548,y+185),detail,30,accent)
        for i in range(12):
            xx=x+276+i*41
            box(d,(xx,y+238,xx+34,y+258),"#a8e066" if i/12<min(1,t/1.94) else "#526643")
        box(d,(55,635,450,690),"#233723")
        pixel_text(im,(71,647),replay,22,white,"lt")
    return im

def game_overlay(key):
    bg,mid,accent,white,name=PALETTES[key]
    headline,detail,replay,notlive,short=COPY[key]
    im=Image.new("RGBA",(1920,1080)); d=ImageDraw.Draw(im)
    if key=="cs2":
        poly(d,[(54,55),(750,55),(711,143),(54,143)],bg)
        poly(d,[(54,55),(221,55),(193,143),(54,143)],accent)
        txt(d,(125,99),"30s",41,bg,ITALIC,"mm")
        txt(d,(242,75),name,20,accent)
        txt(d,(242,112),headline,29,white,ITALIC,"lm")
        box(d,(54,143,710,149),accent)
    elif key=="dota":
        poly(d,[(54,65),(90,49),(712,49),(746,65),(746,131),(712,147),(90,147),(54,131)],bg)
        d.line((54,65,90,49,712,49,746,65,746,131,712,147,90,147,54,131,54,65),fill=accent,width=3)
        poly(d,[(115,59),(153,98),(115,137),(77,98)],accent)
        poly(d,[(106,79),(129,98),(106,117)],mid)
        txt(d,(182,73),name,19,accent)
        txt(d,(182,111),headline,30,white,BOLD,"lm")
    else:
        box(d,(54,55,707,145),"#6b4c35")
        box(d,(54,55,707,65),accent)
        box(d,(68,68,693,132),bg)
        cube(d,82,85,18,"#b8e271","#966745","#614931")
        pixel_text(im,(151,74),name,19,accent,"lt")
        pixel_text(im,(151,105),headline,26,white,"lt")
    badge_w=max(215,int(d.textlength(notlive,font=font(23)))+65)
    badge_x=1865-badge_w
    box(d,(badge_x,55,1865,111),bg,0 if key!="dota" else 8)
    box(d,(badge_x+15,76,badge_x+31,92),accent)
    txt(d,(badge_x+44,83),notlive,23,white,BOLD,"lm")
    box(d,(55,965,362,1024),bg,0 if key!="dota" else 8)
    txt(d,(75,990),short,24,white,BOLD,"lm")
    box(d,(55,1017,362,1023),accent)
    return im

def frame(key,t):
    if key in ("cs2","dota","blocks"): return game_frame(key,t)
    bg,mid,accent,white,name=PALETTES[key]
    im=Image.new("RGB",(W,H),bg); d=ImageDraw.Draw(im)
    p=1-(1-min(1,t/.42))**3
    shift=int((1-p)*150)
    drift=int(36*math.sin(t*1.7))
    headline,detail,replay,notlive,short=COPY[key]
    if key=="bundesliga":
        for i in range(-2,8):
            x=i*220+drift
            poly(d,[(x,0),(x+34,0),(x-310,720),(x-344,720)],"#25282e")
        poly(d,[(0,0),(800,0),(230,720),(0,720)],"#a80f27")
        poly(d,[(0,0),(480,0),(0,630)],accent)
        txt(d,(72,70),name,27,white)
        x=95-shift; y=176
        poly(d,[(x+14,y+16),(x+1110,y+16),(x+1030,y+384),(x+14,y+384)],"#0e1013")
        poly(d,[(x,y),(x+1100,y),(x+1020,y+368),(x,y+368)],white)
        poly(d,[(x,y),(x+395,y),(x+315,y+368),(x,y+368)],mid)
        screen(d,x+132,y+45,white,1.15)
        txt(d,(x+172,y+212),"VAR",135,white,ITALIC,"mm")
        txt(d,(x+405,y+72),headline,57,bg,ITALIC)
        txt(d,(x+408,y+168),detail,30,bg)
        progress(d,x+408,y+277,550,t,accent,"#dedee0")
        txt(d,(76,661),replay,25,white)
    elif key=="premier":
        # Rounded glass-like purple cards with a sharply contrasting mint stripe.
        d.ellipse((775+drift,-240,1440+drift,425),fill=mid)
        d.ellipse((-380,410,450,1250),outline="#43246b",width=58)
        poly(d,[(970+drift,0),(1100+drift,0),(680+drift,720),(550+drift,720)],"#351653")
        box(d,(72,66,352,116),accent,25); txt(d,(212,91),name,23,bg,BOLD,"mm")
        x=98-shift; y=200
        box(d,(x+8,y+12,x+1088,y+335),"#160a28",28)
        box(d,(x,y,x+1080,y+323),mid,28)
        box(d,(x,y,x+330,y+323),accent,28)
        box(d,(x+275,y,x+330,y+323),accent)
        screen(d,x+125,y+29,bg,1.05)
        txt(d,(x+165,y+180),"VAR",124,bg,BOLD,"mm")
        txt(d,(x+392,y+50),headline,67,white)
        txt(d,(x+395,y+140),detail,28,accent)
        progress(d,x+395,y+229,600,t,accent,"#6b4c91")
        txt(d,(74,661),replay,23,white)
    elif key=="ligue1":
        # High-contrast geometric review board; the lime frame is intentionally offset.
        for x in range(-120,1450,96): d.line((x+drift,0,x-160+drift,H),fill=mid,width=2)
        poly(d,[(0,0),(215,0),(0,420)],mid)
        poly(d,[(1280,0),(1280,720),(1040,720)],"#1b2938")
        txt(d,(78,78),name,26,accent)
        x=150+shift; y=156
        d.rectangle((x,y,x+980,y+393),outline=accent,width=4)
        for cx,cy,sx,sy in [(x,y,1,1),(x+980,y,-1,1),(x,y+393,1,-1),(x+980,y+393,-1,-1)]:
            d.line((cx,cy,cx+sx*85,cy),fill=accent,width=13); d.line((cx,cy,cx,cy+sy*60),fill=accent,width=13)
        box(d,(x+26,y+26,x+954,y+367),"#172532")
        txt(d,(x+78,y+58),"VAR",143,accent,BOLD)
        screen(d,x+766,y+60,accent,1.45)
        d.line((x+75,y+211,x+900,y+211),fill=mid,width=3)
        txt(d,(x+76,y+233),headline,56,white)
        txt(d,(x+77,y+315),detail,23,white)
        progress(d,x+530,y+325,370,t,accent,mid)
        txt(d,(79,661),replay,23,accent)
    elif key=="laliga":
        # Warm, energetic color field with circular cut-outs and an angular title.
        d.ellipse((790+drift,-230,1440+drift,420),fill=accent)
        d.ellipse((835+drift,-182,1395+drift,375),fill=bg)
        d.ellipse((-360,350,410,1120),fill=mid)
        poly(d,[(0,0),(480,0),(0,520)],"#f66d51")
        txt(d,(74,75),name,26,white)
        x=144-shift; y=164
        poly(d,[(x+12,y+15),(x+985,y+15),(x+925,y+403),(x+12,y+403)],mid)
        poly(d,[(x,y),(x+980,y),(x+920,y+388),(x,y+388)],white)
        box(d,(x+35,y+36,x+363,y+352),bg,20)
        screen(d,x+155,y+57,white,1.04)
        txt(d,(x+199,y+222),"VAR",125,white,ITALIC,"mm")
        txt(d,(x+410,y+54),"REVISIÓN",66,"#401f35",ITALIC)
        txt(d,(x+410,y+128),"VAR",80,"#401f35",ITALIC)
        txt(d,(x+414,y+240),detail,25,mid)
        progress(d,x+414,y+294,455,t,bg,"#e8cdb9")
        txt(d,(78,662),replay,23,white)
    elif key=="seriea":
        # Original Italian-inspired faceted azure graphics and tricolour detailing.
        for j in range(9):
            c=11*j
            poly(d,[(0,j*90),(1280,j*90),(1280,j*90+92),(0,j*90+92)],
                 (7+c//5,19+c//3,51+c//2))
        poly(d,[(840+drift,0),(1280,0),(1280,720),(408+drift,720)],"#102d79")
        poly(d,[(1130+drift,0),(1280,0),(1280,720),(700+drift,720)],mid)
        for i in range(5):
            x=930+i*90+drift
            d.line((x,0,x-405,720),fill="#2652bb",width=2)
        box(d,(72,64,273,112),"#0d2156",5)
        txt(d,(90,88),name,27,white,BOLD,"lm")
        for i,color in enumerate(("#20b06b","#f5f9ff","#e84150")):
            box(d,(74+i*65,113,74+(i+1)*65,119),color)
        x=90-shift; y=184
        poly(d,[(x+14,y+16),(x+1115,y+16),(x+1053,y+360),(x+14,y+360)],"#040c24")
        poly(d,[(x,y),(x+1110,y),(x+1040,y+344),(x,y+344)],"#102555")
        poly(d,[(x,y),(x+352,y),(x+304,y+344),(x,y+344)],mid)
        poly(d,[(x,y),(x+352,y),(x+331,y+137),(x+204,y)],"#205de2")
        d.line((x+353,y,x+305,y+344),fill=accent,width=4)
        screen(d,x+132,y+32,accent,1.05)
        txt(d,(x+157,y+190),"VAR",127,white,ITALIC,"mm")
        txt(d,(x+393,y+77),headline,61,white)
        txt(d,(x+398,y+163),detail,30,accent)
        progress(d,x+398,y+265,560,t,accent,"#294981")
        for i,color in enumerate(("#20b06b","#f5f9ff","#e84150")):
            box(d,(x+37+i*81,y+291,x+37+(i+1)*81,y+299),color)
        txt(d,(77,660),replay,25,white)
    else:
        # Cool, faceted panels and diagonal light-blue striping.
        poly(d,[(780+drift,0),(1280,0),(1280,720),(850+drift,720),(1000,350)],mid)
        poly(d,[(0,0),(305,0),(95,720),(0,720)],"#192f56")
        for i in range(7):
            x=820+i*75+drift; d.line((x,0,x-310,H),fill="#2c507a",width=2)
        box(d,(72,60,224,112),accent,12); txt(d,(148,86),name,24,bg,BOLD,"mm")
        x=144+shift; y=162
        poly(d,[(x+20,y+14),(x+1000,y+14),(x+920,y+412),(x+20,y+412)],"#0b142d")
        poly(d,[(x,y),(x+994,y),(x+914,y+398),(x,y+398)],white)
        poly(d,[(x,y),(x+373,y),(x+306,y+398),(x,y+398)],mid)
        screen(d,x+119,y+58,accent,1.1)
        txt(d,(x+154,y+217),"VAR",120,white,ITALIC,"mm")
        box(d,(x+42,y+324,x+250,y+334),accent)
        txt(d,(x+412,y+62),"ВИДЕО",69,bg,ITALIC)
        txt(d,(x+412,y+136),"ПРОВЕРКА",69,bg,ITALIC)
        txt(d,(x+416,y+249),detail,25,mid)
        progress(d,x+416,y+302,480,t,mid,"#d4e4ee")
        txt(d,(77,660),replay,23,white)
    return im

def overlay(key):
    if key in ("cs2","dota","blocks"): return game_overlay(key)
    bg,mid,accent,white,name=PALETTES[key]
    im=Image.new("RGBA",(1920,1080)); d=ImageDraw.Draw(im)
    headline,detail,replay,notlive,short=COPY[key]
    shape={"bundesliga":0,"premier":29,"ligue1":0,"laliga":14,"seriea":5,"rpl":5}[key]
    if key=="bundesliga":
        poly(d,[(54,55),(664,55),(647,135),(54,135)],bg)
        poly(d,[(54,55),(209,55),(190,135),(54,135)],accent)
        txt(d,(124,95),"VAR",43,white,ITALIC,"mm")
        box(d,(54,135,647,141),accent)
    elif key=="premier":
        box(d,(54,55,664,135),bg,shape)
        box(d,(54,55,205,135),accent,shape)
        txt(d,(129,95),"VAR",43,bg,BOLD,"mm")
    elif key=="ligue1":
        box(d,(54,55,664,135),bg)
        d.rectangle((54,55,664,135),outline=accent,width=3)
        box(d,(54,55,199,135),accent)
        txt(d,(127,95),"VAR",42,bg,BOLD,"mm")
    elif key=="laliga":
        box(d,(54,55,664,135),bg,shape)
        box(d,(54,55,200,135),white,shape)
        txt(d,(127,95),"VAR",44,bg,ITALIC,"mm")
        d.arc((209,61,267,122),250,95,fill=accent,width=5)
    elif key=="seriea":
        poly(d,[(54,55),(676,55),(650,135),(54,135)],bg)
        poly(d,[(54,55),(219,55),(198,135),(54,135)],mid)
        poly(d,[(54,55),(219,55),(210,91),(145,55)],"#205de2")
        txt(d,(128,95),"VAR",43,white,ITALIC,"mm")
        d.line((219,55,198,135),fill=accent,width=3)
        for i,col in enumerate(("#20b06b","#f5f9ff","#e84150")):
            box(d,(54+i*198,135,54+(i+1)*198,141),col)
    else:
        poly(d,[(54,55),(664,55),(644,135),(54,135)],bg)
        poly(d,[(54,55),(215,55),(191,135),(54,135)],mid)
        txt(d,(126,95),"VAR",43,white,ITALIC,"mm")
        box(d,(54,135,644,140),accent)
    label_x=280 if key=="laliga" else 228
    txt(d,(label_x,76),name,19,accent if key!="laliga" else white)
    txt(d,(label_x,108),headline,26,white,BOLD,"lm")
    badge_w=max(218,int(d.textlength(notlive,font=font(23)))+66)
    badge_x=1865-badge_w
    box(d,(badge_x,55,1865,111),bg,shape)
    d.ellipse((badge_x+16,75,badge_x+32,91),fill=accent)
    txt(d,(badge_x+46,83),notlive,23,white,BOLD,"lm")
    short_w=max(315,int(d.textlength(short,font=font(25)))+42)
    box(d,(55,965,55+short_w,1024),bg,shape)
    txt(d,(75,991),short,25,white,BOLD,"lm")
    box(d,(55,1017,55+short_w,1023),accent)
    return im

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--theme", choices=PALETTES, action="append", help="Rebuild only selected theme(s)")
    args=parser.parse_args()
    for key in args.theme or PALETTES:
        folder=ASSETS if key=="bundesliga" else ASSETS/"themes"/key; folder.mkdir(parents=True,exist_ok=True)
        overlay(key).save(folder/"replay_overlay.png")
        frame(key,1.7).save(folder/"intro_preview.png")
        frame(key,1.7).resize((256,144),Image.Resampling.LANCZOS).save(folder/"menu_preview.png")
        cue=ASSETS/"sounds"/f"{key}.m4a"
        if key in ("cs2","dota","blocks"):
            audio_input=["-i",str(cue)] if cue.is_file() else ["-f","lavfi","-i","anullsrc=r=48000:cl=stereo"]
        else: audio_input=["-i",str(ASSETS/"whistle.m4a")]
        args=["ffmpeg","-hide_banner","-loglevel","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s","1280x720","-r","30","-i","pipe:0",*audio_input,"-map","0:v:0","-map","1:a:0","-c:v","libx264","-preset","fast","-crf","20","-pix_fmt","yuv420p","-c:a","aac" if key in ("cs2","dota","blocks") else "copy","-movflags","+faststart","-t","2.2",str(folder/"var_intro.mp4")]
        process=subprocess.Popen(args,stdin=subprocess.PIPE)
        for i in range(66): process.stdin.write(frame(key,i/30).tobytes())
        process.stdin.close()
        if process.wait(): raise RuntimeError(f"FFmpeg failed: {key}")
        print(key,flush=True)
    # README comparison of actual intro artwork, not fake broadcast screenshots.
    entries=[(k,v[4],ASSETS if k=="bundesliga" else ASSETS/"themes"/k) for k,v in PALETTES.items()]
    board=Image.new("RGB",(1440,130+280*math.ceil(len(entries)/2)),"#141720"); d=ImageDraw.Draw(board)
    txt(d,(42,32),f"STREAM VAR · {len(entries)} ОФОРМЛЕНИЙ",42,"#f7f8fb")
    for idx,(key,label,folder) in enumerate(entries):
        x=42+(idx%2)*698; y=112+(idx//2)*280
        txt(d,(x,y),label,25,"#f7f8fb")
        preview=Image.open(folder/"intro_preview.png").convert("RGB").resize((398,224),Image.Resampling.LANCZOS)
        board.paste(preview,(x,y+35))
        # Actual transparent replay graphic on a neutral color field.
        base=Image.new("RGBA",(1920,1080),"#394756")
        bd=ImageDraw.Draw(base)
        for j in range(6): bd.line((0,j*210,1920,j*210),fill="#445667",width=2)
        bd.line((960,0,960,1080),fill="#617487",width=3)
        base.alpha_composite(Image.open(folder/"replay_overlay.png").convert("RGBA"))
        small=base.convert("RGB").resize((252,142),Image.Resampling.LANCZOS)
        board.paste(small,(x+410,y+35))
        txt(d,(x+410,y+185),"Плашки повтора",18,"#b7c1d3")
    (ROOT/"docs").mkdir(exist_ok=True)
    board.save(ROOT/"docs"/"themes.png")
if __name__=="__main__": main()
