"""Shared native Midnight Ember controls; no additional dependencies."""
import struct,zlib,tkinter as tk
from tkinter import ttk,font as tkfont
BG='#151E23'; PANEL='#243237'; SIDEBAR='#1B282D'; FIELD='#18252A'
TEXT='#EFF3F2'; MUTED='#B2C2C5'; ACC='#ED806D'; MINT='#61C3B0'; SAND='#E4BB80'
HOVER='#35484D'; SELECTED='#344B4C'; DISABLED='#91A3A6'; DARK_TEXT='#151E23'
DIVIDER='#35464C'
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

def rounded_image(root,color,radius,outline=None,matte=BG):
    """Nine-slice source with antialiased corners and optional focus outline."""
    size=radius*2+5
    main=_rgb(color)
    edge=_rgb(outline) if outline else main
    background=_rgb(matte)
    def pixel(x,y):
        dx=max(radius-x-.5,0,x+.5-(size-radius))
        dy=max(radius-y-.5,0,y+.5-(size-radius))
        distance=(dx*dx+dy*dy)**.5
        alpha=round(255*max(0,min(1,radius+.5-distance)))
        border=outline and (distance>radius-1.6 or min(x,y,size-x-1,size-y-1)<1)
        fill=edge if border else main
        return (*(round((c*alpha+b*(255-alpha))/255) for c,b in zip(fill,background)),255)
    return _png_image(root,size,size,pixel)


def apply_style(self):
    s=ttk.Style(self.root)
    s.theme_use('clam')
    s.configure('.',background=BG,foreground=TEXT,font=('Segoe UI',10))
    self._status_font=tkfont.Font(root=self.root,font=('Segoe UI',10))
    self._ui_images=[]
    # DPI-scaled radius; the images are built once and stretched only in
    # their flat centers. Native ttk controls retain keyboard/focus behavior.
    scale=max(1.0,float(self.root.tk.call('tk','scaling'))/(4/3))
    card_r=max(10,round(13*scale)); control_r=max(7,round(9*scale))
    def element(name,color,radius,states=(),matte=BG):
        normal=rounded_image(self.root,color,radius,matte=matte);self._ui_images.append(normal)
        variants=[]
        for spec,fill,outline in states:
            img=rounded_image(self.root,fill,radius,outline,matte);self._ui_images.append(img)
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
    s.configure('PageTitle.TLabel',background=BG,foreground=TEXT,font=('Segoe UI',19,'bold'))
    s.configure('Section.TLabel',background=PANEL,foreground=TEXT,font=('Segoe UI',13,'bold'))
    s.configure('Brand.TLabel',background=BG,foreground=ACC,font=('Segoe UI',14,'bold'))
    s.configure('Author.TLabel',background=BG,foreground=MUTED,font=('Segoe UI',10))
    s.configure('User.TLabel',background=PANEL,foreground=MINT,font=('Segoe UI',11,'bold'))
    s.configure('TSeparator',background=DIVIDER)

    def button(style,parent,normal,fg,hover,pressed,padding=(11,8),font=('Segoe UI',10),anchor='center'):
        name=element(style+'.surface',normal,control_r,(
            (('disabled',),FIELD,None),
            (('pressed',),pressed,MINT),
            (('focus','active'),hover,MINT),
            (('focus',),normal,MINT),
            (('active',),hover,None),
        ),matte=parent)
        s.layout(style,[(name,{'sticky':'nsew','children':[
            ('Button.padding',{'sticky':'nsew','children':[('Button.label',{'sticky':'nsew'})]})
        ]})])
        s.configure(style,background=parent,foreground=fg,padding=padding,font=font,anchor=anchor)
        s.map(style,foreground=[('disabled',DISABLED)],background=[('disabled',parent),('active',parent),('pressed',parent),('focus',parent)])
    button('TButton',PANEL,HOVER,TEXT,SELECTED,SELECTED)
    button('Accent.TButton',PANEL,ACC,DARK_TEXT,'#F39886','#D86D5C',padding=(12,9),font=('Segoe UI',11,'bold'))
    button('PageAccent.TButton',BG,ACC,DARK_TEXT,'#F39886','#D86D5C',padding=(12,9),font=('Segoe UI',11,'bold'))
    button('Nav.TButton',SIDEBAR,SIDEBAR,MUTED,HOVER,SELECTED,padding=(11,10),font=('Segoe UI',11),anchor='w')
    button('Selected.Nav.TButton',SIDEBAR,SELECTED,MINT,HOVER,SELECTED,padding=(11,10),font=('Segoe UI',11),anchor='w')

    name=element('Round.Entry.field',FIELD,control_r,(
        (('focus',),FIELD,MINT),),matte=PANEL)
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
        (('focus',),FIELD,MINT),),matte=PANEL)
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
        fill=_rgb(MINT if selected else FIELD);background=_rgb(PANEL);mark=_rgb(DARK_TEXT)
        def distance(x,y,ax,ay,bx,by):
            vx,vy=bx-ax,by-ay
            t=max(0,min(1,((x-ax)*vx+(y-ay)*vy)/(vx*vx+vy*vy)))
            return ((x-ax-t*vx)**2+(y-ay-t*vy)**2)**.5
        def pixel(x,y):
            # Leave a consistent gap between the indicator and its label.
            if x>=check_size: return (*background,255)
            # Small rounded checkbox with a conventional check mark.
            dx=max(check_r-x-.5,0,x+.5-(check_size-check_r))
            dy=max(check_r-y-.5,0,y+.5-(check_size-check_r))
            alpha=max(0,min(1,check_r+.5-(dx*dx+dy*dy)**.5))
            color=tuple(round(c*alpha+b*(1-alpha)) for c,b in zip(fill,background))
            if selected:
                q=x/check_size*16;r=y/check_size*16
                d=min(distance(q,r,4,8,7,11),distance(q,r,7,11,12,5))
                opacity=max(0,min(1,1.3-d))
                color=tuple(round(c*opacity+b*(1-opacity)) for c,b in zip(mark,color))
            return (*color,255)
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
    s.configure('Preview.Vertical.TScrollbar',background=HOVER,troughcolor=PANEL,bordercolor=PANEL,arrowcolor=MUTED,lightcolor=HOVER,darkcolor=HOVER,arrowsize=10)
    s.map('Preview.Vertical.TScrollbar',background=[('disabled',PANEL)],arrowcolor=[('disabled',PANEL)],lightcolor=[('disabled',PANEL)],darkcolor=[('disabled',PANEL)])
    self.root.option_add('*TCombobox*Listbox.background',FIELD)
    self.root.option_add('*TCombobox*Listbox.foreground',TEXT)
    self.root.option_add('*TCombobox*Listbox.selectBackground',SELECTED)
    self.root.option_add('*TCombobox*Listbox.selectForeground',TEXT)

