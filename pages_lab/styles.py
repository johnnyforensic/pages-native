# SPDX-License-Identifier: MPL-2.0
"""Style registration for the pinned Pages Blank family only."""
from __future__ import annotations

from .drawing import typeface, FONTS
from .wire import Message, field, ref
from .util import require, enum, fields, flag, num, string, paint
from .graph import prototype
from .text import runs_for
from . import paragraphs

PARAGRAPH = {
    'Body':1731511, 'Title':1731491, 'Subtitle':1731497, 'Heading':1731502,
    'Heading 2':1731503, 'Heading 3':1731504, 'Caption':1731517, 'Label':1731523,
    'Header & Footer':1731520, 'Footnote':1731522, 'Object Caption':1732134, 'Object Title':1732133,
}
LISTS = {'none':1731481,'bullet':1731482,'bullet_big':1731483,'image':1731484,
         'lettered':1731485,'numbered':1731486,'harvard':1731487,'dash':1731488,'note_taking':1731489}
CHAR_OPTIONS = {'font','size','color','bold','italic','underline','strike','highlight','uppercase','caps',
                'baseline','baseline_shift','tracking','ligatures','outline','shadow'}
PARA_OPTIONS = paragraphs.OPTIONS | {'text_gradient','base','align','space_before','space_after','fill','keep_with_next',
                'keep_together','page_break_before','first_indent','left_indent','right_indent','line_spacing'}
ALIGN = {'left':0,'right':1,'center':2,'justify':3}


def character(m, spec, *, base=None):
    for name,n in [('bold',1),('italic',2),('underline',11),('strike',12),('uppercase',13)]:
        if name in spec:
            m=m.put(n,int(flag(spec[name])))
    require(not ('caps' in spec and 'uppercase' in spec),'choose caps or uppercase')
    if 'caps' in spec:
        mode=enum(spec['caps'],('normal','all','small','title','start'))
        m=m.put(13,{'normal':0,'all':1,'small':2,'title':3,'start':3}[mode])
        if mode=='title' or m.get(41) is not None:m=m.put(41,int(mode=='title'))
    for k,n,choices in [('baseline',10,('normal','super','sub')),('ligatures',16,('none','default','all'))]:
        if k in spec:m=m.put(n,choices.index(enum(spec[k],choices)))
    if 'baseline_shift' in spec:m=m.put(14,num(spec['baseline_shift'],-36,36),5)
    if 'tracking' in spec:m=m.put(27,num(spec['tracking'],-20,100)/100,5)
    for k,n,clear in [('outline',44,43),('shadow',21,20)]:
        if k in spec:
            from .graph import source_records
            effect=spec[k]
            value=source_records('80-two-letters.pages')[1733294].body.sub(11,n)
            if isinstance(effect,dict):
                fields(effect,{'color','width'} if k=='outline' else {'color'})
                require(effect,'choose effect properties or true')
                if 'color' in effect:value=value.put(1,paint(effect['color']))
                if 'width' in effect:value=value.put(2,num(effect['width'],.1,8),5)
            elif not flag(effect):
                m=m.replace(n,[]).put(clear,1)
                continue
            m=m.replace(clear,[]).put(n,value)
    if 'size' in spec:
        m=m.put(3,num(spec['size'],4,288),5)
    if isinstance(spec.get('font'),dict):
        from .fonts import exact
        chosen=exact(spec)
        m=m.put(1,int(chosen['bold'])).put(2,int(chosen['italic'])).put(5,chosen['postscript'])
    elif 'font' in spec or (base is not None and ('bold' in spec or 'italic' in spec)):
        source=base if base is not None else m
        current=next((k for k,faces in FONTS.items() if source.string(5) in faces),None)
        require('font' in spec or current or not source.string(5),'specify the exact new font when changing this face')
        current=current or 'Helvetica Neue'
        ps=typeface(dict(font=spec.get('font',current),bold=bool(m.get(1)),italic=bool(m.get(2))))
        m=m.put(5,ps)
    if 'text_gradient' in spec:
        from .text_paint import change
        m=change(m,spec)
    if 'color' in spec:
        from .text_paint import supported
        supported(m)
        rgb=paint(spec['color'])
        m=m.put(7,rgb).put(46,field(1,rgb))
    if 'highlight' in spec:
        m=m.replace(25,[]).put(26,paint(spec['highlight']))
    return m


def paragraph(m, spec, *, override=False):
    if 'align' in spec:
        m=m.put(1,ALIGN[enum(spec['align'],ALIGN)])
    for opt,n in [('space_before',21),('space_after',20),('first_indent',7),
                  ('left_indent',11),('right_indent',19)]:
        if opt in spec:
            m=m.put(n,num(spec[opt],0,400),5)
    for opt,n in [('keep_with_next',10),('keep_together',9),('page_break_before',14)]:
        if opt in spec:
            m=m.put(n,int(flag(spec[opt])))
    m=paragraphs.apply_more(m,spec,override=override)
    if 'fill' in spec:
        m=m.replace(5,[]).put(6,paint(spec['fill']))
    return m


class Styles:
    def __init__(self,tx,styles,character_styles=None):
        self.tx=tx
        self.lists=LISTS.copy()
        self.paragraphs=PARAGRAPH.copy()
        self.overrides={}
        self.fills={}
        self.layouts={(1,0):runs_for(tx.d.body(tx.root),12)[0][1]}
        require(isinstance(styles,dict) and len(styles)<=128,'use up to 128 custom styles')
        existing={r.body.sub(1).string(1,'').casefold() for r in tx.d.of_kind(2022)}
        for name,spec in styles.items():
            string(name,limit=80)
            require(name.strip()==name and name.casefold() not in existing,f'reserved or duplicate style name: {name}; choose a distinct name and use base to inherit a built-in style')
            existing.add(name.casefold())
            fields(spec,CHAR_OPTIONS|PARA_OPTIONS)
            base=PARAGRAPH[enum(spec.get('base','Body'),PARAGRAPH)]
            proto=tx.d.objects[base]
            m=proto.body
            identifier='pages-lab-paragraph-'+str(tx.high+1)
            root=m.sub(1).put(1,name).put(2,identifier)
            c=character(m.sub(11),spec,base=m.sub(11))
            p=paragraph(m.sub(12),spec)
            m=m.put(1,root).put(11,c).put(12,p)
            if paragraphs.OPTIONS & spec.keys():
                m=m.put(10,paragraphs.count(c,p))
            self.paragraphs[name]=tx.add_style(2022,m,proto.infos[0].packed(5),
                                               proto=proto,identifier=identifier)

        # The anonymous parent and link style are reserved for special runs.
        self.characters={r.body.sub(1).string(1):r.oid for r in tx.d.of_kind(2021)
                         if r.body.sub(1).string(1) and r.body.sub(1).string(1) not in ('None','Link')}
        existing={name.casefold() for name in [*self.characters,'None','Link']}
        named={} if character_styles is None else character_styles
        require(isinstance(named,dict) and len(named)<=128,'use up to 128 character styles')
        for name,spec in named.items():
            string(name,limit=80)
            require(name.strip()==name and name.casefold() not in existing,'duplicate or ambiguous character style')
            existing.add(name.casefold())
            require(fields(spec,CHAR_OPTIONS),'a character style needs attributes')
            props=character(Message(),spec)
            identifier='pages-lab-character-'+str(tx.high+1)
            root=field(1,name)+field(2,identifier)+field(5,ref(tx.sheet))
            m=Message().put(1,root).put(10,paragraphs.count(props,Message())).put(11,props)
            self.characters[name]=tx.add_style(2021,m,[],identifier=identifier)

    def named(self,name):
        return self.characters[enum(name,self.characters)]

    def paragraph(self,name):
        return self.paragraphs[enum(name,self.paragraphs)]

    def character(self,spec=None,*,superscript=False):
        spec=fields(spec or {},CHAR_OPTIONS)
        if not spec and not superscript:
            return None
        c=character(Message(),spec)
        if superscript:c=c.put(10,1)
        key=bytes(c)
        if key not in self.overrides:
            parent=1731539
            root=field(3,ref(parent))+field(4,1)+field(5,ref(self.tx.sheet))
            m=Message().put(1,root).put(10,paragraphs.count(c,Message())).put(11,c)
            self.overrides[key]=self.tx.add_style(2021,m,[parent],parent=parent)
        return self.overrides[key]

    def drop_cap(self,spec):
        fields(spec,{'preset','lines','characters'})
        preset=num(spec.get('preset',1),1,6,integer=True)
        parent=1732136+preset
        src=self.tx.d.body(parent,10024)
        cfg=src.sub(12,1)
        lines=num(spec.get('lines',cfg.get(2)),2,6,integer=True)
        chars=num(spec.get('characters',cfg.get(10)),1,4,integer=True)
        require(src.sub(1).string(2)=='dropcap-style-'+str(preset-1),'unknown drop cap family')
        if (lines,chars)==(cfg.get(2),cfg.get(10)):return parent,chars
        from .graph import source_records
        key=(parent,lines,chars)
        if key not in self.overrides:
            proto=source_records('80-two-letters.pages')[1733535]
            root=field(3,ref(parent))+field(4,1)+field(5,ref(self.tx.sheet))
            m=proto.body.put(1,root).put(12,field(1,cfg.put(2,lines).put(10,chars)))
            self.overrides[key]=self.tx.add_style(10024,m,[parent],parent=parent,proto=proto)
        return self.overrides[key],chars

    def layout(self,value):
        if value is None:return self.layouts[1,0]
        key=bytes(value)
        if key not in self.layouts:
            proto=prototype(2024,1741167)
            m=proto.body.within((1,),lambda x:x.put(5,ref(self.tx.sheet)))
            m=m.within((11,),lambda x:x.put(7,value))
            parent=m.sub(1).rid(3)
            self.layouts[key]=self.tx.add_style(2024,m,[parent],proto=proto,parent=parent)
        return self.layouts[key]

    def shape(self,spec,*,textbox=False,image=False):
        from .effects import decorate,fill
        changes=fields(spec.get('effects',{}),{'opacity','shadow','reflection','stroke'})
        if image and not changes:return 1731560
        if not image and textbox and spec.get('fill') is None and not changes and not {'vertical','insets'} & spec.keys():
            return 1731559
        donor=self.tx.d.objects[1731560 if image else 1731559 if textbox else 1731553]
        m=donor.body
        path=(11,) if image else (1,11)
        attrs=m.sub(*path)
        data=[]
        if not image:
            from .picture_fill import is_picture,build as picture
            color=spec.get('fill',None if textbox else '#000000')
            if is_picture(color):
                value,data=picture(color,self.assets)
            else:value=fill(color)
            attrs=attrs.put(1,value)
            if 'vertical' in spec:
                align=('top','center','bottom')
                m=m.within((11,),lambda x:x.put(2,align.index(enum(spec['vertical'],align))))
            if 'insets' in spec:
                v=num(spec['insets'],0,72)
                require(2*v<min(spec['box'][2:]),'insets leave no room')
                m=m.within((11,),lambda x:x.put(6,b''.join(field(i,v,5) for i in (1,2,3,4))))
        attrs=decorate(attrs,changes,image=image)
        if spec.get('endpoints'):
            from .line_style import apply_endpoints
            attrs=apply_endpoints(attrs,spec['endpoints'])
        m=m.within(path,lambda _:attrs)
        key=(bytes(m),image,textbox)
        if key not in self.fills:
            ident=('pages-lab-image-' if image else 'pages-lab-shape-')+str(self.tx.high+1)
            m=m.within((1,) if image else (1,1),lambda x:x.put(2,ident))
            self.fills[key]=self.tx.add_style(donor.kind,m,donor.infos[0].packed(5),proto=donor,identifier=ident,data=data)
        return self.fills[key]

