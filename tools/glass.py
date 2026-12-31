"""Fixed-size Mono Glass style images for ttk.

No scene compositor, window-sized bitmaps, Configure/Map bindings, delayed
renders, Pillow dependency, or per-widget texture allocations.  Tk stretches
a few shared nine-slice images itself, without Python rendering callbacks.
"""
import struct
import zlib
import tkinter as tk

MAX_ASSET_EDGE = 96

def rgb(color):
    return tuple(int(color[i:i+2],16) for i in (1,3,5))

def ui_scale(root):
    # Bound image size even if the desktop uses unusually large DPI scaling.
    return min(1.35,max(1.0,float(root.tk.call("tk","scaling"))/(4/3)))

def png_image(root,width,height,pixel):
    if not (1 <= width <= MAX_ASSET_EDGE and 1 <= height <= MAX_ASSET_EDGE):
        raise ValueError("UI style images must be small fixed-size assets")
    def chunk(name,data):
        return struct.pack(">I",len(data))+name+data+struct.pack(">I",zlib.crc32(name+data)&0xffffffff)
    rows=[]
    for y in range(height):
        row=bytearray([0])
        for x in range(width):
            row.extend(pixel(x,y))
        rows.append(row)
    data=b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",width,height,8,6,0,0,0))
    data+=chunk(b"IDAT",zlib.compress(b"".join(rows)))+chunk(b"IEND",b"")
    return tk.PhotoImage(master=root,data=data,format="png")

class ThemeAssets:
    def __init__(self,root,palette):
        self.root=root
        self.palette=palette
        self.cache={}

    def rounded(self,color,radius,outline=None,matte=None,glass=False):
        radius=min(36,max(1,radius))
        matte=matte or self.palette["BG"]
        key=(color,radius,outline,matte,glass)
        if key in self.cache:return self.cache[key]
        size=radius*2+5
        main=rgb(color); edge=rgb(outline or color);background=rgb(matte);rim=rgb(self.palette["EDGE"]); lower_rim=rgb(self.palette["DIVIDER"])
        def pixel(x,y):
            dx=max(radius-x-.5,0,x+.5-(size-radius))
            dy=max(radius-y-.5,0,y+.5-(size-radius))
            distance=(dx*dx+dy*dy)**.5
            alpha=max(0,min(1,radius+.5-distance))
            inset=min(x+.5,y+.5,size-x-.5,size-y-.5,radius-distance)
            fill=edge if outline and inset<1.6 else main
            if glass and not outline and inset<7:
                upper=max(0,min(1,(radius+2-y)/radius))
                strength=max((.72+.28*upper)*max(0,min(1,(1.4-inset)/.9)),
                             (.10+.18*upper)*max(0,1-inset/7)**2)
                highlight=rim if y<size/2 else lower_rim
                fill=tuple(round(c+(h-c)*strength) for c,h in zip(main,highlight))
            return (*(round(c*alpha+b*(1-alpha)) for c,b in zip(fill,background)),255)
        image=png_image(self.root,size,size,pixel)
        self.cache[key]=image
        return image

    def navigation(self,color,selected=False,focus=False):
        key=("navigation",color,selected,focus)
        if key in self.cache:return self.cache[key]
        fill=rgb(color);line=rgb(self.palette["FOCUS"] if focus else self.palette["TEXT"])
        def pixel(x,y):
            return (*(line if (selected or focus) and y>=12 else fill),255)
        image=png_image(self.root,14,14,pixel)
        self.cache[key]=image
        return image
