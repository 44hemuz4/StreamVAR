"""Composited in-window glass for native Tk widgets.

The background and backdrops are real raster composites, not solid-color skins.
They are rebuilt only when geometry changes. Native ttk text, input, menus,
keyboard focus, commands and the existing worker lifecycle are retained.
"""
import math
from functools import lru_cache
from collections import OrderedDict
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageChops, ImageDraw, ImageFilter

_RESAMPLE = Image.Resampling.LANCZOS

def rgb(color):
    return tuple(int(color[i:i+2],16) for i in (1,3,5))

def mix(a,b,t):
    return tuple(round(x+(y-x)*t) for x,y in zip(a,b))

def hexcolor(c):
    return '#%02x%02x%02x' % tuple(c[:3])

def wallpaper(size,theme):
    """The navy / ice field follows the user's palette, independent of OS wallpaper."""
    w,h=size
    sw,sh=160,112
    im=Image.new('RGB',(sw,sh))
    colors=[]
    dark=theme=='dark'
    for j in range(sh):
        y=j/(sh-1)
        for i in range(sw):
            x=i/(sw-1)
            if dark:
                c=mix((33,61,115),(8,13,28),min(1,y**1.25))
                # Wide blue reflections, like light diffused through a sheet of navy glass.
                right=math.exp(-((x-1.10)/.38)**2-((y-.35)/.48)**2)
                left=math.exp(-((x+.10)/.32)**2-((y-.62)/.28)**2)
                high=math.exp(-((x-.59)/.76)**2-((y+.22)/.42)**2)
                c=mix(c,(118,151,204),.80*right)
                c=mix(c,(80,112,164),.66*left)
                c=mix(c,(51,83,140),.38*high)
                arc=math.exp(-((y-(.82-.60*x+.10*x*x))/.12)**2)
                c=mix(c,(91,126,185),.13*arc)
            else:
                c=mix((187,204,226),(220,232,245),y)
                right=math.exp(-((x-1.04)/.44)**2-((y-.26)/.45)**2)
                left=math.exp(-((x-.05)/.40)**2-((y-.48)/.30)**2)
                bottom=math.exp(-((x-.73)/.65)**2-((y-1.08)/.25)**2)
                c=mix(c,(247,250,255),.88*right)
                c=mix(c,(154,181,212),.85*left)
                c=mix(c,(249,252,255),.70*bottom)
                arc=math.exp(-((y-(.80-.58*x+.12*x*x))/.10)**2)
                c=mix(c,(251,254,255),.26*arc)
            colors.append(c)
    im.putdata(colors)
    return im.resize((w,h),Image.Resampling.BICUBIC)

@lru_cache(maxsize=96)
def rounded_mask(size,radius,inset=0):
    w,h=size
    # Supersampling is restricted to the mask, not the whole scene.
    scale=2
    mask=Image.new('L',(w*scale,h*scale))
    r=min(radius,(w-1)/2,(h-1)/2)
    if w>2*inset and h>2*inset:
        ImageDraw.Draw(mask).rounded_rectangle(
            (inset*scale,inset*scale,(w-inset)*scale-1,(h-inset)*scale-1),
            radius=max(0,(r-inset)*scale),fill=255)
    return mask.resize(size,_RESAMPLE)

def tint_gradient(im,top,bottom,top_alpha,bottom_alpha):
    """Tint the underlying content, keeping its spatial color variations."""
    w,h=im.size
    stripe=Image.new('RGB',(1,h))
    alpha=Image.new('L',(1,h))
    stripe.putdata([mix(top,bottom,y/max(1,h-1)) for y in range(h)])
    alpha.putdata([round(top_alpha+(bottom_alpha-top_alpha)*y/max(1,h-1)) for y in range(h)])
    return Image.composite(stripe.resize((w,h)),im,alpha.resize((w,h)))

def rounded_surface(back,radius,fill,edge=None,edge_alpha=0):
    size=back.size
    mask=rounded_mask(size,radius)
    out=Image.composite(fill,back,mask)
    if edge and edge_alpha:
        ring=ImageChops.subtract(mask,rounded_mask(size,radius,1))
        ring=ring.point(lambda p:p*edge_alpha//255)
        out=Image.composite(Image.new('RGB',size,edge),out,ring)
    return out

def glass_plate(scene,blurred,rect,theme,radius):
    """Blur actual background underneath the rounded plate, tint, and add rim."""
    x,y,x2,y2=rect;w,h=x2-x,y2-y
    # Soft shadow diffused into the surrounding wallpaper, not a black outline.
    margin=14
    shadow_box=(x-margin,y-margin,x2+margin,y2+margin)
    sh=Image.new('L',(w+2*margin,h+2*margin))
    sh.paste(rounded_mask((w,h),radius),(margin,margin+4))
    sh=sh.filter(ImageFilter.GaussianBlur(8)).point(lambda p:p*(32 if theme=='dark' else 24)//255)
    x0,y0=max(0,shadow_box[0]),max(0,shadow_box[1])
    xe,ye=min(scene.width,shadow_box[2]),min(scene.height,shadow_box[3])
    if xe>x0 and ye>y0:
        sm=sh.crop((x0-shadow_box[0],y0-shadow_box[1],xe-shadow_box[0],ye-shadow_box[1]))
        local=scene.crop((x0,y0,xe,ye))
        scene.paste(Image.composite(Image.new('RGB',local.size,(0,7,23)),local,sm),(x0,y0))
    back=scene.crop(rect)
    base=blurred.crop(rect)
    if theme=='dark':
        fill=tint_gradient(base,(192,216,255),(11,19,43),42,33)
        rim=(205,225,255);alpha=88
    else:
        fill=tint_gradient(base,(255,255,255),(235,244,255),140,62)
        rim=(255,255,255);alpha=230
    # A thin, lightly diffused highlight on the upper edge gives the plate depth.
    mask=rounded_mask((w,h),radius)
    halo=ImageChops.subtract(mask,rounded_mask((w,h),radius,4)).filter(ImageFilter.GaussianBlur(1.2))
    highlight=halo.point(lambda p:p*(16 if theme=='dark' else 26)//255)
    fill=Image.composite(Image.new('RGB',(w,h),rim),fill,highlight)
    scene.paste(rounded_surface(back,radius,fill,rim,alpha),(x,y))

def control_surface(back,theme,kind,state,radius,field,accent):
    w,h=back.size
    dark=theme=='dark'
    ink=(221,237,255) if dark else (49,79,119)
    if kind.startswith('nav'):
        out=back.copy()
        draw=ImageDraw.Draw(out)
        if state in ('active','pressed','focus'):
            fill=tint_gradient(back,ink,ink,26,12)
            out=rounded_surface(back,7,fill)
            draw=ImageDraw.Draw(out)
        if kind=='nav_selected':
            # Reference: flat text navigation with one underline.
            margin=max(9,w//5)
            draw.line((margin,h-2,w-margin,h-2),fill=ink,width=2)
        return out
    if kind=='input':
        fill=Image.new('RGB',back.size,field)
        return rounded_surface(back,radius,fill,ink,125 if state=='focus' else 45)
    if kind=='primary' and state!='disabled':
        color=accent
        fill=Image.new('RGB',back.size,color)
        if state=='active':fill=Image.new('RGB',back.size,mix(color,(255,255,255),.16 if dark else .07))
        if state=='pressed':fill=Image.new('RGB',back.size,mix(color,(25,45,75),.18))
        return rounded_surface(back,radius,fill,ink,150 if state=='focus' else 55)
    alphas={'normal':(35,12),'active':(56,30),'pressed':(24,18),'focus':(43,22),'disabled':(12,5)}
    a,b=alphas[state]
    if not dark:a,b=a+22,b+8
    fill=tint_gradient(back,(245,250,255) if not dark else ink,(255,255,255) if not dark else (115,154,215),a,b)
    return rounded_surface(back,radius,fill,ink,145 if state=='focus' else 45 if state=='disabled' else 72)

def _photo_data(image):
    image=image.convert('RGB')
    return ('P6\n%d %d\n255\n'%image.size).encode('ascii')+image.tobytes()

def set_photo(photo,image):
    w,h=image.size
    photo.configure(width=w,height=h,data=_photo_data(image),format='PPM')

class GlassRenderer:
    """One cached backdrop and per-widget image elements (no rendering thread)."""
    def __init__(self,root,theme,palette):
        self.root=root;self.theme=theme;self.palette=palette
        self.style=ttk.Style(root)
        self.scale=max(1.,float(root.tk.call('tk','scaling'))/(4/3))
        self.radius=round(29*self.scale)
        self.control_r=round(14*self.scale)
        self.texture={};self.job=None;self.closed=False;self.scene=None;self.scene_key=None
        self.render_count=0;self.scene_count=0
        self.cache=OrderedDict();self.backdrop_size=None;self.backdrop=None;self.blurred=None
        self.bg=tk.PhotoImage(master=root,width=1,height=1)
        self.bg_widget=tk.Label(root,image=self.bg,borderwidth=0,highlightthickness=0)
        self.bg_widget.place(x=0,y=0,relwidth=1,relheight=1)
        self.bg_widget.lower()
        # Apply image-element layouts to every page before the first scene is
        # measured. This prevents native minimum-size changes from leaving
        # stale crops or doubled edges after a tab switch.
        for w in self._all(root):
            kind=self._kind(w)
            if kind:self._record(w,self._base(w),kind)
        root.update_idletasks()
        self.binding=root.bind('<Configure>',self.request,add='+')
        self.map_binding=root.bind('<Map>',self.request,add='+')
        self.request(now=True)

    def request(self,event=None,now=False):
        if self.closed:return
        if self.job is not None:
            if not now:return
            self.root.after_cancel(self.job)
        self.job=self.root.after(15 if now else 100,self.render)

    def _all(self,parent):
        for w in parent.winfo_children():
            if w is self.bg_widget or isinstance(w,tk.Toplevel):continue
            yield w
            yield from self._all(w)

    @staticmethod
    def _kind(w):
        if isinstance(w,ttk.Label):return 'label'
        if isinstance(w,ttk.Frame):return 'frame'
        if isinstance(w,ttk.Button):return 'button'
        if isinstance(w,ttk.Checkbutton):return 'check'
        if isinstance(w,ttk.Scale):return 'scale'
        if isinstance(w,(ttk.Entry,ttk.Combobox)):return 'input'
        return None

    def select_tab_style(self,w,base):
        self._record(w,base,'button')

    def _walk(self,parent):
        for w in parent.winfo_children():
            if w is self.bg_widget or isinstance(w,tk.Toplevel) or not w.winfo_ismapped():continue
            yield w
            yield from self._walk(w)

    def _rect(self,w,rx,ry,W,H):
        x,y=w.winfo_rootx()-rx,w.winfo_rooty()-ry
        return (max(0,x),max(0,y),min(W,x+w.winfo_width()),min(H,y+w.winfo_height()))

    def _base(self,w):
        value=str(w.cget('style')) or w.winfo_class()
        record=self.texture.get(w)
        return record['base'] if record and value==record['style'] else value

    def _record(self,w,base,kind):
        record=self.texture.get(w)
        if record is None:
            index=len(self.texture)
            name=f'Glass{index}.texture'
            states=('normal','disabled','pressed','focus','active') if kind in ('button','input') else ('normal',)
            photos={v:tk.PhotoImage(master=self.root,width=1,height=1) for v in states}
            variants=[(v,photos[v]) for v in states if v!='normal']
            self.style.element_create(name,'image',photos['normal'],*variants,width=1,height=1,sticky='nsew')
            record={'name':name,'photos':photos,'base':None,'style':None,'key':None,'fingerprint':None,'index':index,'pixels':0}
            self.texture[w]=record
        if record['base']!=base:
            derived=f'Glass{record["index"]}.{base}'
            opts={'sticky':'nsew'}
            if kind=='label':
                opts['children']=[('Label.padding',{'sticky':'nsew','children':[('Label.label',{'sticky':'nsew'})]})]
            elif kind in ('button','input'):
                opts['children']=self.style.layout(base)[0][1].get('children',[])
            elif kind in ('check','scale'):
                opts['children']=self.style.layout(base)
            self.style.layout(derived,[(record['name'],opts)])
            record.update(base=base,style=derived,key=None,fingerprint=None)
            w.configure(style=derived)
        return record

    def render(self):
        self.job=None
        if self.closed:return
        # Flush grid/pack and widget mapping before taking any coordinates.
        # This is only geometry work, not a nested event loop.
        self.root.update_idletasks()
        if not self.root.winfo_viewable():return
        W,H=self.root.winfo_width(),self.root.winfo_height()
        if W<10 or H<10:return
        rx,ry=self.root.winfo_rootx(),self.root.winfo_rooty()
        items=[]
        for w in self._walk(self.root):
            if isinstance(w,(ttk.Frame,ttk.Label,ttk.Button,ttk.Entry,ttk.Combobox,ttk.Checkbutton,ttk.Scale)):
                base=self._base(w);rect=self._rect(w,rx,ry,W,H)
                if rect[2]>rect[0] and rect[3]>rect[1]:items.append((w,base,rect))
        if not items:
            self.request();return
        plates=tuple((base,rect) for _,base,rect in items if base in ('Card.TFrame','Well.TFrame'))
        scene_key=(W,H,plates)
        changed=self.scene_key!=scene_key
        if changed:
            if self.backdrop_size!=(W,H):
                self.backdrop_size=(W,H)
                self.backdrop=wallpaper((W,H),self.theme)
                self.blurred=self.backdrop.filter(ImageFilter.GaussianBlur(12*self.scale))
                self.cache.clear();rounded_mask.cache_clear()
            scene=self.cache.get(scene_key)
            if scene is None:
                scene=self.backdrop.copy()
                for style,rect in plates:
                    if style=='Card.TFrame':
                        glass_plate(scene,self.blurred,rect,self.theme,self.radius)
                    else:
                        b=scene.crop(rect)
                        field=Image.new('RGB',b.size,rgb(self.palette['FIELD']))
                        scene.paste(rounded_surface(b,self.control_r,field),(rect[0],rect[1]))
                self.cache[scene_key]=scene
                # Reuse recently visited pages, cap memory at all resolutions.
                keep=max(1,min(4,7_000_000//(W*H)))
                while len(self.cache)>keep:self.cache.popitem(last=False)
                self.scene_count+=1
            else:self.cache.move_to_end(scene_key)
            self.scene=scene;self.scene_key=scene_key
            set_photo(self.bg,scene)
        current=set()
        updated=False
        for w,base,rect in items:
            current.add(w)
            kind=self._kind(w)
            record=self._record(w,base,kind)
            key=(scene_key,rect,base)
            if key==record['key']:continue
            back=self.scene.crop(rect)
            fingerprint=(back.size,base,hash(back.tobytes()))
            if fingerprint==record['fingerprint']:
                record['key']=key;continue
            if kind=='button':
                role='nav_selected' if base=='Selected.Nav.TButton' else 'nav' if base=='Nav.TButton' else 'primary' if 'Accent.TButton' in base else 'secondary'
            elif kind=='input':role='input'
            else:role=None
            if role:
                sample=back.getpixel((back.width//2,back.height//2))
                field=mix(sample,rgb(self.palette['FIELD']),.68)
                if role=='input':
                    # Native textarea is opaque; match its flat fill to the rounded surface.
                    c=hexcolor(field)
                    self.style.configure(record['style'],fieldbackground=c,selectbackground=c if isinstance(w,ttk.Combobox) else self.palette['SELECTED'])
                    self.style.map(record['style'],fieldbackground=[('readonly',c),('disabled',c)],selectbackground=[('readonly',c)])
                for state,photo in record['photos'].items():
                    set_photo(photo,control_surface(back,self.theme,role,state,self.control_r,field,rgb(self.palette['ACC'])))
            else:
                set_photo(record['photos']['normal'],back)
            record['key']=key;record['fingerprint']=fingerprint
            record['pixels']=back.width*back.height*len(record['photos']);updated=True
        # Keep recently visited tabs for instant revisits; bound inactive
        # texture memory and discard out-of-date dimensions on resize.
        hidden=0
        for w,record in self.texture.items():
            if w in current or record['key'] is None:continue
            hidden+=record['pixels']
            if record['key'][0][:2]!=(W,H) or hidden>10_000_000:
                for photo in record['photos'].values():
                    photo.blank();photo.configure(width=1,height=1)
                record.update(key=None,fingerprint=None,pixels=0)
        if changed or updated:
            self.render_count+=1
            self.root.update_idletasks()

    def close(self):
        self.closed=True
        if self.job is not None:
            self.root.after_cancel(self.job);self.job=None
        self.root.unbind('<Configure>',self.binding)
        self.root.unbind('<Map>',self.map_binding)
        self.scene=None;self.cache.clear();self.backdrop=None;self.blurred=None
        rounded_mask.cache_clear()
