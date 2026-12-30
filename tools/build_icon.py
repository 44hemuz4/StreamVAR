"""Render original StreamVAR branding in multiple Windows icon sizes."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import os
ROOT=Path(__file__).resolve().parents[1]
FONT=Path(os.environ.get("STREAMVAR_FONT_DIR","/usr/share/fonts/truetype/dejavu"))/"DejaVuSansCondensed-BoldOblique.ttf"

def render(n):
    k=4
    im=Image.new("RGBA",(256*k,256*k)); d=ImageDraw.Draw(im)
    def rect(b,r,fill,outline=None,w=1):
        d.rounded_rectangle(tuple(int(a*k) for a in b),radius=r*k,fill=fill,outline=outline,width=w*k)
    def poly(pts,c):
        d.polygon([(int(x*k),int(y*k)) for x,y in pts],fill=c)
    rect((8,8,248,248),56,"#10141e","#2e3747",4)
    rect((21,21,235,235),45,"#e31a3e")
    # Diagonal contrast on the video-review tile.
    poly([(30,145),(132,30),(196,30),(30,214)],"#bf1433")
    rect((41,45,215,164),21,"#161a24","#fff5f7",8)
    poly([(105,75),(105,133),(158,104)],"#ffffff")
    # Distinct review-corner marks, keeping the playback glyph large at small sizes.
    d.line([(52*k,69*k),(52*k,55*k),(68*k,55*k)],fill="#ff627b",width=5*k)
    d.line([(188*k,154*k),(203*k,154*k),(203*k,140*k)],fill="#ff627b",width=5*k)
    if n>=32:
        font=ImageFont.truetype(str(FONT),54*k)
        d.text((128*k,197*k),"VAR",font=font,fill="#ffffff",anchor="mm")
    else:
        rect((78,188,178,205),7,"#ffffff")
    return im.resize((n,n),Image.Resampling.LANCZOS)

sizes=[16,24,32,48,64,128,256]
images=[render(n) for n in sizes]
images[-1].save(ROOT/"assets"/"streamvar.ico",sizes=[(n,n) for n in sizes],append_images=images[:-1])
render(52).save(ROOT/"assets"/"streamvar_logo.png")
render(256).save(ROOT/"docs"/"icon.png")
