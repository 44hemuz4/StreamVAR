"""Native Midnight Glass fallback and control styles, shared with ChatLovec."""
import struct,zlib,tkinter as tk
from tkinter import ttk,font as tkfont
PALETTES={
    'dark': dict(BG='#203C75',PANEL='#294779',SIDEBAR='#203C75',FIELD='#162C50',
                 TEXT='#F6F9FF',MUTED='#CFDEF2',ACC='#DFEBFC',MINT='#86D9B6',SAND='#F2CD95',
                 HOVER='#2A3B55',SELECTED='#344B6C',DISABLED='#92A4BE',DARK_TEXT='#142440',
                 DIVIDER='#354761',EDGE='#526783',FOCUS='#91BAF8',ACC_HOVER='#D6E6FF',ACC_DOWN='#9DBEEC'),
    'light': dict(BG='#CBD9EB',PANEL='#E8F0FA',SIDEBAR='#CBD9EB',FIELD='#DFE8F4',
                  TEXT='#182D49',MUTED='#4B617D',ACC='#234A83',MINT='#216F57',SAND='#88571E',
                  HOVER='#D8E6F7',SELECTED='#C9DCF3',DISABLED='#667A92',DARK_TEXT='#FFFFFF',
                  DIVIDER='#C9D8EA',EDGE='#FFFFFF',FOCUS='#3167A6',ACC_HOVER='#315D9C',ACC_DOWN='#193A6B'),
}
globals().update(PALETTES['dark'])

def _rgb(color):
    return tuple(int(color[i:i+2],16) for i in (1,3,5))

def _png_image(root,width,height,pixel):
    """Small RGBA theme assets, generated once. No external image library."""
    def chunk(name,data):
        return struct.pack('>I',len(data))+name+data+struct.pack('>I',zlib.crc32(name+data)&0xffffffff)
    rows=[]
    for y in range(height):
        row=bytearray([0])
        for x in range(width): row.extend(pixel(x,y))
        rows.append(row)
    data=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',width,height,8,6,0,0,0))
    data+=chunk(b'IDAT',zlib.compress(b''.join(rows)))+chunk(b'IEND',b'')
    return tk.PhotoImage(master=root,data=data,format='png')

def rounded_image(root,color,radius,outline=None,matte=None,glass=False):
    """Nine-slice source with antialiased corners and optional focus outline."""
    size=radius*2+5
    main=_rgb(color)
    edge=_rgb(outline) if outline else main
    background=_rgb(matte or BG)
    def pixel(x,y):
        dx=max(radius-x-.5,0,x+.5-(size-radius))
        dy=max(radius-y-.5,0,y+.5-(size-radius))
        distance=(dx*dx+dy*dy)**.5
        alpha=round(255*max(0,min(1,radius+.5-distance)))
        border=outline and (distance>radius-1.6 or min(x,y,size-x-1,size-y-1)<1)
        fill=edge if border else main
        if glass and not outline:
            # Static glass rim: brighter above, diffuse inner sheen, darker
            # below. All child widgets sit on the exactly flat middle.
            inset=min(x+.5,y+.5,size-x-.5,size-y-.5,radius-distance)
            if inset<7:
                upper=max(0,min(1,(radius+2-y)/max(1,radius)))
                rim=_rgb(EDGE)
                fine=(.85+.15*upper)*max(0,min(1,(1.4-inset)/.9))
                diffuse=(.13+.14*upper)*max(0,1-inset/7)**2
                strength=max(fine,diffuse)
                fill=tuple(round(c+(h-c)*strength) for c,h in zip(main,rim))
            if y>=size-7 and inset>=1.4:
                shade=.12*max(0,(7-(size-y))/7)
                fill=tuple(round(c+(h-c)*shade) for c,h in zip(fill,background))
        return (*(round((c*alpha+b*(255-alpha))/255) for c,b in zip(fill,background)),255)
    return _png_image(root,size,size,pixel)


def apply_style(self,theme="dark"):
    globals().update(PALETTES.get(theme,PALETTES["dark"]))
    s=ttk.Style(self.root)
    s.theme_use('clam')
    s.configure('.',background=BG,foreground=TEXT,font=('Segoe UI',10))
    self._status_font=tkfont.Font(root=self.root,font=('Segoe UI',10))
    self._ui_images=[]
    # DPI-scaled radius; the images are built once and stretched only in
    # their flat centers. Native ttk controls retain keyboard/focus behavior.
    scale=max(1.0,float(self.root.tk.call('tk','scaling'))/(4/3))
    card_r=max(18,round(24*scale)); control_r=max(10,round(14*scale))
    def element(name,color,radius,states=(),matte=BG):
        normal=rounded_image(self.root,color,radius,matte=matte,glass=color!=matte);self._ui_images.append(normal)
        variants=[]
        for spec,fill,outline in states:
            img=rounded_image(self.root,fill,radius,outline,matte,glass=True);self._ui_images.append(img)
            variants.append((*spec,img))
        s.element_create(name,'image',normal,*variants,border=radius,padding=0,sticky='nsew')
        return name
    s.configure('TFrame',background=BG)
    s.configure('Panel.TFrame',background=PANEL)
    s.configure('Sidebar.TFrame',background=SIDEBAR)
    s.configure('Field.TFrame',background=FIELD)
    for style,bg,radius in (
        ('Card.TFrame',PANEL,card_r),('SideCard.TFrame',SIDEBAR,card_r),
        ('Well.TFrame',FIELD,control_r)):
        name=element(style+'.surface',bg,radius,matte=PANEL if style=='Well.TFrame' else BG)
        s.layout(style,[(name,{'sticky':'nsew'})])
        s.configure(style,background=BG if style!='Well.TFrame' else PANEL)
    for name,bg,fg in (
        ('TLabel',BG,TEXT),('Muted.TLabel',BG,MUTED),
        ('Panel.TLabel',PANEL,TEXT),('PanelMuted.TLabel',PANEL,MUTED),
        ('PanelStatus.TLabel',PANEL,MUTED),('Field.TLabel',FIELD,TEXT),
        ('FieldMuted.TLabel',FIELD,MUTED),('Sidebar.TLabel',SIDEBAR,TEXT),
        ('SidebarMuted.TLabel',SIDEBAR,MUTED)):
        s.configure(name,background=bg,foreground=fg)
    s.configure('PageTitle.TLabel',background=BG,foreground=TEXT,font=('Segoe UI',26))
    s.configure('Section.TLabel',background=PANEL,foreground=TEXT,font=('Segoe UI',14))
    s.configure('Brand.TLabel',background=BG,foreground=TEXT,font=('Segoe UI',15))
    s.configure('Author.TLabel',background=BG,foreground=MUTED,font=('Segoe UI',10))
    s.configure('User.TLabel',background=PANEL,foreground=MINT,font=('Segoe UI',11))
    s.configure('TSeparator',background=DIVIDER)

    def button(style,parent,normal,fg,hover,pressed,padding=(11,8),font=('Segoe UI',10),anchor='center'):
        name=element(style+'.surface',normal,control_r,(
            (('disabled',),FIELD,None),
            (('pressed',),pressed,FOCUS),
            (('focus','active'),hover,FOCUS),
            (('focus',),normal,FOCUS),
            (('active',),hover,None),
        ),matte=parent)
        s.layout(style,[(name,{'sticky':'nsew','children':[
            ('Button.padding',{'sticky':'nsew','children':[('Button.label',{'sticky':'nsew'})]})
        ]})])
        s.configure(style,background=parent,foreground=fg,padding=padding,font=font,anchor=anchor)
        s.map(style,foreground=[('disabled',DISABLED)],background=[('disabled',parent),('active',parent),('pressed',parent),('focus',parent)])
    button('TButton',PANEL,HOVER,TEXT,SELECTED,SELECTED)
    button('Accent.TButton',PANEL,ACC,DARK_TEXT,ACC_HOVER,ACC_DOWN,padding=(12,9),font=('Segoe UI',11))
    button('PageAccent.TButton',BG,ACC,DARK_TEXT,ACC_HOVER,ACC_DOWN,padding=(12,9),font=('Segoe UI',11))
    button('Nav.TButton',SIDEBAR,SIDEBAR,MUTED,HOVER,SELECTED,padding=(15,10),font=('Segoe UI',11))
    button('Selected.Nav.TButton',SIDEBAR,SELECTED,TEXT,HOVER,SELECTED,padding=(15,10),font=('Segoe UI',11))
    button('Theme.TButton',BG,SIDEBAR,TEXT,HOVER,SELECTED,padding=(12,8))

    name=element('Round.Entry.field',FIELD,control_r,(
        (('focus',),FIELD,FOCUS),),matte=PANEL)
    s.layout('TEntry',[(name,{'sticky':'nsew','children':[
        ('Entry.padding',{'sticky':'nsew','children':[('Entry.textarea',{'sticky':'nsew'})]})
    ]})])
    s.configure('TEntry',background=PANEL,fieldbackground=FIELD,foreground=TEXT,
                insertcolor=TEXT,padding=(10,7),selectbackground=SELECTED,selectforeground=TEXT)
    s.map('TEntry',foreground=[('disabled',DISABLED),('readonly',TEXT)],
          fieldbackground=[('readonly',FIELD),('disabled',FIELD)])
    arrow_size=round(22*scale)
    arrow_color=_rgb(MUTED)
    def arrow_pixel(x,y):
        cx=(arrow_size-1)/2;cy=(arrow_size-1)/2
        # A small solid triangle on transparent background.
        inside=cy-2*scale<=y<=cy+3*scale and abs(x-cx)<=(cy+3*scale-y)
        return (*arrow_color,255 if inside else 0)
    arrow=_png_image(self.root,arrow_size,arrow_size,arrow_pixel)
    self._ui_images.append(arrow)
    s.element_create('Round.Combobox.downarrow','image',arrow,sticky='')
    name=element('Round.Combobox.field',FIELD,control_r,(
        (('focus',),FIELD,FOCUS),),matte=PANEL)
    s.layout('TCombobox',[(name,{'sticky':'nsew','children':[
        ('Round.Combobox.downarrow',{'side':'right','sticky':'ns'}),
        ('Combobox.padding',{'sticky':'nsew','children':[('Combobox.textarea',{'sticky':'nsew'})]})
    ]})])
    s.configure('TCombobox',background=PANEL,fieldbackground=FIELD,foreground=TEXT,
                padding=(10,7),selectbackground=FIELD,selectforeground=TEXT)
    s.map('TCombobox',fieldbackground=[('readonly',FIELD)],foreground=[('readonly',TEXT)],
          selectbackground=[('readonly',FIELD)],selectforeground=[('readonly',TEXT)])
    check_r=max(3,round(4*scale)); check_size=check_r*2+9
    def checkbox(selected):
        fill=_rgb(ACC if selected else FIELD);background=_rgb(PANEL);mark=_rgb(DARK_TEXT)
        def distance(x,y,ax,ay,bx,by):
            vx,vy=bx-ax,by-ay
            t=max(0,min(1,((x-ax)*vx+(y-ay)*vy)/(vx*vx+vy*vy)))
            return ((x-ax-t*vx)**2+(y-ay-t*vy)**2)**.5
        def pixel(x,y):
            # Leave a consistent gap between the indicator and its label.
            if x>=check_size: return (0,0,0,0)
            # Small rounded checkbox with a conventional check mark.
            dx=max(check_r-x-.5,0,x+.5-(check_size-check_r))
            dy=max(check_r-y-.5,0,y+.5-(check_size-check_r))
            alpha=max(0,min(1,check_r+.5-(dx*dx+dy*dy)**.5))
            color=tuple(round(c*alpha+b*(1-alpha)) for c,b in zip(fill,background))
            if not selected and alpha>.5 and min(x,y,check_size-x-1,check_size-y-1,check_r-(dx*dx+dy*dy)**.5)<1.2:
                color=_rgb(FOCUS)
            if selected:
                q=x/check_size*16;r=y/check_size*16
                d=min(distance(q,r,4,8,7,11),distance(q,r,7,11,12,5))
                opacity=max(0,min(1,1.3-d))
                color=tuple(round(c*opacity+b*(1-opacity)) for c,b in zip(mark,color))
            return (*color,round(255*alpha))
        return _png_image(self.root,check_size+round(6*scale),check_size,pixel)
    checked,unchecked=checkbox(True),checkbox(False)
    self._ui_images.extend((checked,unchecked))
    s.element_create('Round.Checkbutton.indicator','image',unchecked,('selected',checked),sticky='w')
    s.layout('Panel.TCheckbutton',[('Checkbutton.padding',{'sticky':'nsew','children':[
        ('Round.Checkbutton.indicator',{'side':'left','sticky':'w'}),
        ('Checkbutton.focus',{'side':'left','sticky':'w','children':[('Checkbutton.label',{'sticky':'nsew'})]})
    ]})])
    s.configure('Panel.TCheckbutton',background=PANEL,foreground=TEXT,padding=(0,4))
    s.map('Panel.TCheckbutton',background=[('active',PANEL)])
    s.configure('Vertical.TScrollbar',background=HOVER,troughcolor=FIELD,
                bordercolor=FIELD,arrowcolor=MUTED,lightcolor=HOVER,darkcolor=HOVER,arrowsize=10)
    s.map('Vertical.TScrollbar',background=[('disabled',FIELD),('active',SELECTED)],
          arrowcolor=[('disabled',MUTED)],lightcolor=[('disabled',FIELD)],
          darkcolor=[('disabled',FIELD)],troughcolor=[('disabled',FIELD)])
    s.configure('Preview.Vertical.TScrollbar',background=HOVER,troughcolor=FIELD,bordercolor=FIELD,arrowcolor=MUTED,lightcolor=HOVER,darkcolor=HOVER,arrowsize=10)
    s.map('Preview.Vertical.TScrollbar',background=[('disabled',FIELD)],arrowcolor=[('disabled',FIELD)],lightcolor=[('disabled',FIELD)],darkcolor=[('disabled',FIELD)])
    self.root.option_add('*TCombobox*Listbox.background',FIELD)
    self.root.option_add('*TCombobox*Listbox.foreground',TEXT)
    self.root.option_add('*TCombobox*Listbox.selectBackground',SELECTED)
    self.root.option_add('*TCombobox*Listbox.selectForeground',TEXT)



def style_volume(self, theme):
    """Native ttk.Scale with a slim rounded track and circular thumb."""
    s=ttk.Style(self.root)
    palette=PALETTES[theme]
    scale=max(1.,float(self.root.tk.call("tk","scaling"))/(4/3))
    n=round(20*scale)
    def track_pixel(x,y):
        center=(n-1)/2
        radius=max(2,round(3*scale))
        dx=max(radius-x-.5,0,x+.5-(n-radius))
        dy=abs(y-center)
        alpha=round(145*max(0,min(1,radius+.5-(dx*dx+dy*dy)**.5)))
        return (*_rgb(palette["MUTED"]),alpha)
    def thumb_pixel(x,y):
        radius=n/2-1
        distance=((x-(n-1)/2)**2+(y-(n-1)/2)**2)**.5
        alpha=round(255*max(0,min(1,radius+.5-distance)))
        return (*_rgb(palette["ACC"]),alpha)
    track=_png_image(self.root,n,n,track_pixel)
    thumb=_png_image(self.root,n,n,thumb_pixel)
    self._ui_images.extend((track,thumb))
    s.element_create("Midnight.Scale.trough","image",track,border=(n//2-1,0,n//2-1,0),sticky="ew")
    s.element_create("Midnight.Scale.slider","image",thumb,sticky="")
    s.layout("Horizontal.TScale",[("Midnight.Scale.trough",{"sticky":"ew","children":[("Midnight.Scale.slider",{"side":"left","sticky":""})]})])
