# SPDX-License-Identifier: MPL-2.0
"""Build UTF-16 run tables, field attachments and native footnotes."""
from __future__ import annotations
import re
from urllib.parse import urlsplit

from .graph import fresh_uuid
from .wire import Message, ref, field
from .util import fields, string, require, num, enum
from .styles import CHAR_OPTIONS
from .text import units, compact, refs_for, reference_table, data_table

SLOTS=('left','center','right')


def url_string(address):
    string(address,limit=2048)
    require(not any(c.isspace() or ord(c)==127 for c in address),'unexpected space or control in link')
    if address.startswith('mailto:'):
        user,sep,domain=address[7:].partition('@')
        require(sep and len(address)<=261 and '.' in domain and
                re.fullmatch(r'[A-Za-z0-9_+.-]{1,64}',user) and '..' not in user and
                not user.startswith('.') and not user.endswith('.') and
                all(re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?',label)
                    for label in domain.split('.')) and
                re.fullmatch(r'[A-Za-z]{2,63}',domain.split('.')[-1]),
                'supply one explicit email address without headers')
        return address
    if address.startswith('tel:'):
        require(re.fullmatch(r'tel:\+[1-9][0-9]{7,14}',address),
                'use a plus sign and 8 to 15 digits without separators')
        return address
    u=urlsplit(address)
    require(u.scheme in ('http','https') and u.hostname and u.username is None
            and u.password is None and '\\' not in address and not any(c.isspace() for c in address),
            'use an explicit HTTP(S) URL without credentials or spaces')
    if u.port is not None:
        num(u.port,1,65535,integer=True)
    return address


def slots(options):
    if options is None:return {}
    fields(options,{'style',*SLOTS})
    for key in SLOTS:
        if key not in options:continue
        if isinstance(options[key],dict):
            fields(options[key],{'inline'},{'inline'})
            require(isinstance(options[key]['inline'],dict),'choose a single inline running drawing')
        else:string(options[key],limit=1024,allow_empty=True)
    return options


def put_story(tx,m,oid=None):
    if oid is None:
        return tx.add(2001,m,refs_for(m))
    return tx.update(oid,m,refs=refs_for(m))


class Story:
    def __init__(self,styles,kind=0):
        self.styles=styles
        self.tx=styles.tx
        self.kind=kind
        self.number_format='decimal'
        self.parts=[]
        self.pos=0
        self.paragraphs=[]
        self.list_styles=[]
        self.starts=[]
        self.depths=[]
        self.caps=[]
        self.char=[(0,None)]
        self.links=[(0,None)]
        self.attach=[]
        self.notes=[]
        self.bookmarks=[(0,None)]
        self.targets={}
        self.defined=set()
        self.ruby=[(0,None)]
        self.layouts=[]
        self.sections=[]

    def append(self,text,style=None,link=None):
        if text:
            self.char.append((self.pos,style))
            self.links.append((self.pos,link))
            if self.ruby[-1][0]!=self.pos:self.ruby.append((self.pos,None))
            if self.bookmarks[-1][0]!=self.pos:self.bookmarks.append((self.pos,None))
            self.parts.append(text)
            self.pos+=units(text)
            require(self.pos<=2_000_000,'new story exceeds two million UTF-16 units')

    def begin(self,style='Body',list_name='none',level=0,*,restart=False):
        self.caps.append((self.pos,None))
        p=self.styles.paragraph(style)
        self.paragraphs.append((self.pos,p))
        lid=self.styles.lists[enum(list_name,self.styles.lists)]
        num(level,0,8,integer=True)
        require(list_name!='none' or not level,'a list level needs a list')
        initial=list_name!='none' and (restart or not self.list_styles or self.list_styles[-1][1]!=lid)
        self.list_styles.append((self.pos,lid))
        self.starts.append((self.pos,int(initial)))
        self.depths.append((self.pos,level))

    def attach_field(self,oid,style=None):
        self.attach.append((self.pos,oid))
        self.append('\ufffc',style)

    def page_field(self,total):
        from .pagination import page_field
        field_value=page_field(total,self.number_format)
        self.attach_field(self.tx.add(2043,field_value))

    def header(self,template,style,number_format='decimal'):
        self.number_format=number_format
        self.begin(style)
        for part in re.split(r'(\{pages?\})',template):
            if part in ('{page}','{pages}'):
                self.page_field(part=='{pages}')
            else:
                self.append(part)
        return self.build()

    def footnote(self,value):
        require(self.kind==0,'footnotes are supported in body paragraphs')
        mark=self.styles.character(superscript=True)
        obj=make_note(self.styles,mark,value)
        self.notes.append((self.pos,obj))
        self.append('\x0e',mark)

    def run(self,r):
        if isinstance(r,str):
            self.append(string(r,allow_empty=True,soft=True))
            return
        if isinstance(r,dict) and set(r)&{'anchor','inline'}:
            from .wrapping import flow_item
            flow_item(self,r)
            return
        if isinstance(r,dict) and 'placeholder' in r:
            from .masters import add_marker
            fields(r,{'placeholder'})
            require(self.kind in (0,3),'use placeholders in body text and text boxes')
            self.append(string(r['placeholder'],limit=4096),None,add_marker(self.tx))
            return
        if isinstance(r,dict) and 'ruby' in r:
            from .language import add_reading
            fields(r,{'text','ruby'},{'text','ruby'})
            require(self.kind==0,'use phonetic guides in body paragraphs')
            text=string(r['text'],limit=64)
            self.ruby.append((self.pos,add_reading(self.tx,r['ruby'])))
            self.append(text)
            return
        if isinstance(r,dict) and 'equation' in r:
            from .equations import insert
            fields(r,{'equation'})
            insert(self,r['equation'])
            return
        if isinstance(r,dict) and set(r)&{'bookmark','jump','date','merge','field'}:
            from .fields import insert
            require(len(set(r)&{'bookmark','jump','date','merge','field'})==1,'use one field per run')
            insert(self,r)
            return
        fields(r,CHAR_OPTIONS|{'text','link','note','character_style'})
        if 'note' in r:
            require(len(r)==1,'place a note in its own run')
            self.footnote(r['note'])
            return
        text=string(r.get('text'),soft='link' not in r)
        if 'character_style' in r:
            fields(r,{'text','character_style'})
            self.append(text,self.styles.named(r['character_style']))
        elif 'link' in r:
            fields(r,{'text','link'})
            link=Message().put(1,field(1,fresh_uuid())).put(2,url_string(r['link']))
            self.append(text,1731540,self.tx.add(2032,link))
        else:
            self.append(text,self.styles.character({k:v for k,v in r.items() if k!='text'}))

    def paragraph(self,block,*,default='Body',restart=False):
        if isinstance(block,str):block={'text':block}
        fields(block,{'style','text','runs','list','level','drop_cap','start'})
        require(('text' in block)^('runs' in block),'each paragraph needs text or runs')
        self.begin(block.get('style',default),block.get('list','none'),
                   block.get('level',0),restart=restart)
        if 'start' in block:
            require(block.get('list','none')!='none','list start needs a list style')
            self.starts[-1]=(self.pos,num(block['start'],0,3999,integer=True))
        if 'drop_cap' in block:
            from .language import initial
            require(self.kind==0 and 'text' in block and block.get('list','none')=='none',
                    'drop caps need a simple body paragraph')
            cap,n=self.styles.drop_cap(block['drop_cap'])
            initial(string(block['text']),n)
            self.caps[-1]=(self.pos,cap)
        if 'text' in block:
            self.append(string(block['text'],allow_empty=True,soft=True))
        else:
            runs=block['runs']
            require(isinstance(runs,list) and 1<=len(runs)<=4000,'use 1 to 4000 runs')
            for r in runs:self.run(r)

    def build(self):
        require(self.paragraphs,'empty story has no initial style')
        m=Message()
        if self.kind!=3:m=m.put(1,self.kind)
        m=m.put(2,ref(self.tx.sheet))
        if self.pos:m=m.put(3,''.join(self.parts))
        prev=None
        para=[]
        for at,p in self.paragraphs:
            para.append((at,None if prev==p else p))
            prev=p
        m=m.put(5,reference_table(para))
        m=m.put(6,data_table((p,v,0) for p,v in compact(self.depths)))
        m=m.put(7,reference_table(compact(self.list_styles)))
        chars,links=compact(self.char),compact(self.links)
        if any(v for _,v in chars):m=m.put(8,reference_table(chars))
        if self.attach:m=m.put(9,reference_table(self.attach))
        m=m.put(10,1)
        if any(v for _,v in links):m=m.put(11,reference_table(links))
        if self.layouts:m=m.put(12,reference_table(compact(self.layouts)))
        m=m.put(14,data_table((p,v,0) for p,v in compact(self.starts)))
        require(self.defined==self.targets.keys(),'link target does not have a unique bookmark')
        if self.defined:m=m.put(15,reference_table(compact(self.bookmarks)))
        if self.notes:m=m.put(16,reference_table(self.notes))
        if self.sections:m=m.put(17,reference_table(self.sections))
        if any(v for _,v in self.ruby):m=m.put(18,reference_table(compact(self.ruby)))
        m=m.put(24,data_table([(0,0,0)]))
        if self.kind in (0,3):m=m.put(28,reference_table(compact(self.caps)))
        return m


def make_note(styles,mark,value):
    """The mark is shared between the body anchor and note label."""
    tx=styles.tx
    note=Story(styles,2)
    note.begin('Footnote')
    note.attach_field(tx.add(2004,Message().put(1,b'').put(2,2)),mark)
    if isinstance(value,str):
        note.append(' '+string(value,limit=12000))
    else:
        fields(value,{'runs','paragraphs'})
        require(('runs' in value)^('paragraphs' in value),'give note runs or paragraphs')
        rows=[value['runs']] if 'runs' in value else value['paragraphs']
        require(isinstance(rows,list) and 1<=len(rows)<=32,'give 1 to 32 note paragraphs')
        note.append(' ')
        for index,runs in enumerate(rows):
            if index:
                note.append('\n')
                note.begin('Footnote')
            at=note.pos
            if isinstance(runs,str):runs=[runs]
            require(isinstance(runs,list) and 1<=len(runs)<=128,'use strings or arrays of styled note runs')
            for item in runs:
                if not isinstance(item,str):fields(item,CHAR_OPTIONS|{'text','link','character_style'},{'text'})
                note.run(item)
            require(note.pos>at and note.pos<=12002,'empty or oversized note')
    storage=put_story(tx,note.build())
    return tx.add(2008,Message().put(1,b'').put(2,ref(storage)),[storage])


def shape_story(styles,blocks,default='Body'):
    require(isinstance(blocks,list) and 0<len(blocks)<=1000,'use 1 to 1000 paragraphs per shape')
    s=Story(styles,3)
    for i,block in enumerate(blocks):
        if i:s.append('\n')
        s.paragraph(block,default=default)
    return s.build()

