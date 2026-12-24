# SPDX-License-Identifier: MPL-2.0
"""Narrow, preconditioned changes on a copy. No in-place writes or implicit matches."""
from __future__ import annotations
from contextlib import contextmanager
from collections import defaultdict
import re

from .archive import Document
from .contents_edit import ACTIONS as contents_ops
from .check import structural,identity
from .compare import against
from .drawing import point
from .graph import Transaction
from .read import project,draw_path,frame_of,MARGINS
from .resources import read,checksum,inspect
from .snapshot import fingerprint
from .story import url_string
from .styles import character,CHAR_OPTIONS
from .text import (units,plain,starts,entries,runs_for,table,reference_table,
                   refs_for,compact,RUNS,utf16slice)
from .util import require,fields,enum,string,num,box_of,pair_of
from .wire import Message,field,ref,scalar


from .graphemes import boundary


def locate(m,old,at=None):
    string(old,soft=True)
    value=plain(m)
    if at is None:
        left=value.find(old)
        require(left>=0 and value.find(old,left+1)<0,'expected exactly one match or an explicit UTF-16 offset')
        at=units(value[:left])
    else:
        num(at,0,units(value),integer=True)
        left=len(utf16slice(value,0,at))
        require(value.startswith(old,left),'the old text does not match the specified UTF-16 offset')
    require(boundary(value,left) and boundary(value,left+len(old)),'match splits a character sequence')
    end=at+units(old)
    for n in RUNS:
        for e in entries(m,n):
            p=e.get(1)
            require(not at<p<end,f'range crosses a {RUNS[n]} run')
            if n in (9,16):
                require(p!=at or e.rid(2) is None,'attachment at match start')
    return at,end,left


def active(m,n,pos):
    val=None
    for p,v in runs_for(m,n):
        if p>pos:break
        if n!=5 or v is not None:val=v
    return val


def change_text(m,op,*,attachment=None):
    old=string(op['old'],soft=True)
    new=string(op['new'],allow_empty=True,soft=True) if attachment is None else '\ufffc'
    require(old!=new,'replacement must change something')
    start,end,left=locate(m,old,op.get('at'))
    value=plain(m)
    if active(m,28,start):
        require(start>=max(i for i in starts(value) if i<=start)+4,'edit away from the drop cap')
    replaced=value[:left]+new+value[left+len(old):]
    require(boundary(replaced,left) and boundary(replaced,left+len(new)),
            'replacement joins character sequences')
    delta=units(new)-units(old)
    if not new:
        require(start>0 and end<units(value) and
                not any(e.get(1) in (start,end) for n in RUNS for e in entries(m,n)),
                'delete only inside one run, away from its edges')
    m=m.replace(3,[replaced] if replaced else [])
    if delta:
        for n in RUNS:
            if not m.get(n):continue
            source=m.sub(n)
            rows=entries(m,n)
            if rows and rows[-1].get(1)>=end:
                changed=[r.put(1,r.get(1)+delta) if r.get(1)>=end else r for r in rows]
                m=m.put(n,source.replace(1,changed))
    if attachment is not None:
        require('new' not in op and not any(v.get(1)==start for v in entries(m,9)),
                'replace plain text away from any existing attachment')
        table=m.sub(9)
        rows=entries(m,9)+[Message(ref(start)+field(2,ref(attachment)))]
        m=m.put(9,table.replace(1,sorted(rows,key=lambda e:e.get(1))))
    return m


def set_plain(d,m,op):
    """Whole-story replacement is intentionally limited to uniformly styled stories."""
    old=string(op['old'],allow_empty=True,multiline=True,limit=2_000_000)
    new=string(op['new'],allow_empty=True,multiline=True,limit=2_000_000)
    require(plain(m)==old and old!=new,'whole-story expectation failed or no change')
    require(m.get(1,3) in (0,3),'replace whole text only in the body or a text box')
    require(not any(m.get(n) for n in (8,9,11,15,16,18,21,22,23)),
            'whole-story mode needs plain text without fields or character styles')
    require(not active(m,28,0),'whole-story edits cannot replace drop caps')
    require(m.get(5) and m.get(7) and all(len(entries(m,n))<=1 for n in (6,7,12,14,17,19,20,24,28)),
            'whole-story mode needs uniform attributes')
    style=runs_for(m,5)[0][1]
    require(style and all(i in (None,style) for _,i in runs_for(m,5)),
            'whole-story mode needs a single paragraph style')
    list_style=runs_for(m,7)[0][1]
    require(d.body(list_style,2023).sub(1).string(1)=='None','whole-story mode does not rewrite lists')
    for e in entries(m,5):
        require(not ({x.n for x in e.fields}-{1,2}),'unrecognized paragraph data')
    for n in (6,7,12,14,17,19,20,24,28):
        require(all(e.get(1)==0 for e in entries(m,n)),'unexpected initial attribute offset')
    m=m.replace(3,[new] if new else [])
    return m.put(5,reference_table((at,style if at==0 else None) for at in starts(new)))


def insert_before(tx,m,op):
    """Add plain paragraphs within a known layout, preserving later UTF-16 runs."""
    from .object_edit import recent
    recent(tx)
    value=plain(m)
    require(m.get(1)==0,'insert paragraphs only in the main word-processing story')
    at=num(op['at'],0,units(value),integer=True)
    indices=starts(value)
    require(at in indices and [i for i,_ in runs_for(m,5)]==indices,'choose a standard paragraph start')
    j=indices.index(at)
    end=indices[j+1]-1 if j+1<len(indices) else units(value)
    expected=string(op['before'])
    require(utf16slice(value,at,end)==expected,'next paragraph is not as expected')
    require(all(active(m,n,at) is None for n in (8,11,15)),'insert before unformatted text without an active link')
    if at:
        require(all(active(m,n,at-1) is None for n in (8,11)),'insert after an unformatted break')
    require(not active(m,28,at),'insert away from active drop caps')
    list_id=active(m,7,at)
    require(list_id and tx.d.body(list_id,2023).sub(1).string(1)=='None',
            'insert before a paragraph outside a list')
    text=op['paragraphs']
    require(isinstance(text,list) and 1<=len(text)<=500,'insert 1 to 500 plain paragraphs')
    style=num(op['style'],1,2**63-1,integer=True)
    base=tx.d.body(style,2022)
    require(base.sub(1).string(1) and base.sub(1).rid(5)==tx.sheet,'use an existing named paragraph style')
    original=active(m,5,at)
    require(original,'unknown style for the following paragraph')
    prefix=''.join(string(paragraph,allow_empty=True)+'\n' for paragraph in text)
    delta=units(prefix)
    require(delta+units(value)<=2_000_000,'story too large for paragraph insertion')
    m=m.put(3,utf16slice(value,0,at)+prefix+utf16slice(value,at))
    for n in RUNS:
        if not m.get(n):continue
        rows=[]
        for row in entries(m,n):
            i=row.get(1)
            if n==5 and i==at:
                for k,start in enumerate(starts(prefix)[:-1]):
                    rows.append(Message(ref(at+start)+(field(2,ref(style)) if not k else b'')))
                if row.rid(2) is None:row=row.put(2,ref(original))
            # Preserve section/layout/list and all other leading state at at.
            # Point events and the original paragraph move along with its text.
            if i>at or (i==at and n in (5,9,16)):row=row.put(1,i+delta)
            rows.append(row)
        m=m.put(n,m.sub(n).replace(1,rows))
    return m


def style_span(tx,m,op):
    from .object_edit import recent
    recent(tx)
    start,end,_=locate(m,op['old'],op.get('at'))
    require(all(active(m,n,start) is None for n in (8,11)),
            'choose unformatted text outside a link or smart field')
    require(('style' in op)^('attributes' in op),'choose one character style or explicit attributes')
    if 'style' in op:
        oid=num(op['style'],1,2**63-1,integer=True)
        root=tx.d.body(oid,2021).sub(1)
        require(root.rid(5)==tx.sheet and root.string(1) and root.string(2) not in
                ('character-style-null','character-style-hyperlink'),'choose an existing non-link character style')
    else:
        spec=fields(op['attributes'],CHAR_OPTIONS)
        require(spec,'provide at least one character attribute')
        parent=[r.oid for r in tx.d.of_kind(2021) if r.body.sub(1).string(2)=='character-style-null'
                and r.body.sub(1).rid(5)==tx.sheet]
        require(len(parent)==1 and tx.d.objects[tx.sheet].kind==401,'unknown character style family')
        c=character(Message(),spec)
        head=field(3,ref(parent[0]))+field(4,1)+field(5,ref(tx.sheet))
        from .paragraphs import count
        obj=Message().put(1,head).put(10,count(c,Message())).put(11,c)
        oid=tx.add_style(2021,obj,parent,parent=parent[0])
    for row in entries(m,8):
        require([f.n for f in row.fields] in ([1],[1,2]) and
                (not row.get(2) or [f.n for f in row.sub(2).fields]==[1]),'unrecognized character metadata')
    pairs=runs_for(m,8) or [(0,None)]
    spans=[(p,v) for p,v in pairs if p!=start]+[(start,oid)]
    if end<units(plain(m)) and not any(p==end for p,_ in pairs):spans.append((end,None))
    return m.put(8,reference_table(compact(sorted(spans))))


def paragraph_style(tx,m,op):
    at=num(op['at'],0,units(plain(m)),integer=True)
    old=num(op['from'],1,2**63-1,integer=True)
    if op['op']=='paragraph_format':
        from .object_edit import recent
        recent(tx)
        from .paragraphs import override
        new=override(tx,old,op['attributes'])
    else:
        new=num(op['to'],1,2**63-1,integer=True)
        require(old!=new,'paragraph style unchanged')
        base=tx.d.body(new,2022).sub(1)
        prior=tx.d.body(old,2022).sub(1)
        require(base.rid(5)==prior.rid(5)==tx.sheet and base.string(1) and
                (prior.string(1) or prior.get(4)==1 and prior.rid(3)==new),
                'assign a named style or revert an override to its named parent')
    require(active(m,5,at)==old and at in starts(plain(m)),'paragraph style or start does not match')
    rows=entries(m,5)
    require([r.get(1) for r in rows]==starts(plain(m)),'nonstandard paragraph boundaries')
    result=[]
    for i,r in enumerate(rows):
        if r.get(1)==at:r=r.put(2,ref(new))
        elif i and rows[i-1].get(1)==at:
            if r.rid(2) is None:r=r.put(2,ref(old))
            elif (op['op']=='paragraph' and prior.get(4)==1 and r.get(2)==ref(new)
                  and len(r.all(2))==1):r=r.replace(2,[])
        result.append(r)
    return m.put(5,m.sub(5).replace(1,result))


class Editor:
    def __init__(self,d,model,assets):
        self.d=d
        self.tx=Transaction(d)
        self.model=model
        self.assets=assets
        self.owners=defaultdict(list)
        self.touched_assets=set()
        self.stories={self.tx.root}
        for s in model['sections']:
            for v in s['variants'].values():
                self.stories.update(v['header']+v['footer'])
        for sid,st in model['stories'].items():
            for note in st['runs'].get('footnote',[]):
                if note.get('note'):self.stories.add(note['note'])
        for oid,obj in model['objects'].items():
            if 'gallery' in obj:
                from .gallery import labels
                for sid in labels(obj['gallery']):self.owners[sid].append(oid)
            for owner in (obj,obj.get('caption',{}),obj.get('title',{})):
                sid=owner.get('storage_id')
                if sid:self.owners[sid].append(oid)

    def drawable(self,oid,kinds,*,fixed=False,grouped=False,inside=None):
        num(oid,1,2**63-1,integer=True)
        obj=self.model['objects'].get(oid)
        require(obj and obj['kind'] in kinds and not obj.get('locked'),'unknown, locked or unsupported drawable')
        r=self.tx.current(oid)
        require(r and not r.body.sub(*draw_path(r.kind)).get(5),'locked during transaction')
        if inside is not None:
            from .inline_place import validate_inside
            validate_inside(self,obj,inside)
            return obj
        if 'thread_id' in obj:
            from .threads import editable
            editable(self,oid)
        if grouped and obj['placement']=='grouped':
            from .groups import child
            child(self,obj)
            return obj
        require(obj['placement'] in (('fixed',) if fixed else ('fixed','inline','anchored'))
                and len(obj['pages'])+len(obj['anchors'])==1,'choose a uniquely placed object')
        if obj['placement']=='fixed':require(not obj.get('parent'),'nested objects are read-only')
        elif obj['placement']=='inline' and obj['anchors'][0]['storage_id']!=self.tx.root:
            require(obj['kind']=='equation' and obj['anchors'][0]['storage_id']==obj.get('parent'),
                    'inspect non-body inline objects on the native work copy')
        return obj

    def storage(self,op):
        oid=self.tx.root if op['storage']=='body' else num(op['storage'],1,2**63-1,integer=True)
        owners=self.owners.get(oid,[])
        require(len(owners)+int(oid in self.stories)==1,'unknown or ambiguous story owner')
        if owners:
            obj=self.drawable(owners[0],('shape','textbox','table','image','movie','gallery'),grouped=True)
            require('thread_id' not in obj or oid==obj.get('thread_storage_id'),
                    'target the shared thread storage, never a private frame storage')
        r=self.tx.current(oid)
        require(r and r.kind==2001 and len(r.payloads)==1,'unsupported story')
        m=r.body
        require(m.get(10)==1 and m.rid(2)==self.tx.sheet and len(m.all(3))<=1,
                'inactive, chunked or alternate stylesheet storage')
        if oid==self.tx.root:require(self.model['document']['mode']=='flow','page-layout body is structural')
        require({f.n for f in m.fields}<=set(RUNS)|{1,2,3,10}
                and not any(m.get(n) for n in (21,22,23))
                and (not m.get(18) or (op.get('op') in ('ruby','replace','span','paragraph','paragraph_format','character_format','rich_text') and
                     all(not v or self.tx.current(v).kind==2042 for _,v in runs_for(m,18))))
                and all(not v or self.d.objects[v].kind==2035 for _,v in runs_for(m,15)),
                'this story has unsupported range metadata')
        require(set(r.infos[0].packed(5))==set(refs_for(m)),'unrecognized story references')
        for n in RUNS:
            if not m.get(n):continue
            require(all(f.n==1 for f in m.sub(n).fields),'unrecognized run table metadata')
            require(all(len(e.all(1))==1 for e in entries(m,n)),'ambiguous run offset')
        return oid,m

    def text(self,op):
        action=op['op']
        required={'replace':{'old','new'},'set_text':{'old','new'},
                  'insert_before':{'at','before','style','paragraphs'},
                  'columns':{'at','end','from','columns'},
                  'paragraph_format':{'at','from','attributes'},
                  'span':{'old'},'paragraph':{'at','from','to'}}[action]|{'op','storage'}
        optional={'columns':{'gap'},'span':{'at','style','attributes'},'replace':{'at'}}.get(action,set())
        fields(op,required|optional,required)
        oid,m=self.storage(op)
        if action in ('replace','span'):
            at,_,_=locate(m,op['old'],op.get('at'))
            require(not active(m,18,at),'remove or edit the phonetic guide before changing its base text')
            field_id=active(m,11,at)
            require(not field_id or self.tx.current(field_id).kind in (2032,2039),
                    'use a typed operation or Pages for smart fields')
        if action=='replace':out=change_text(m,op)
        elif action=='set_text':out=set_plain(self.d,m,op)
        elif action=='insert_before':out=insert_before(self.tx,m,op)
        elif action=='span':out=style_span(self.tx,m,op)
        elif action=='columns':
            from .object_edit import recent
            recent(self.tx)
            from .columns import edit as columns
            out=columns(self,m,op)
        else:out=paragraph_style(self.tx,m,op)
        refs=refs_for(out)
        same=set(refs)==set(self.tx.current(oid).infos[0].packed(5))
        self.tx.update(oid,out,refs=None if same else refs)

    def move(self,op):
        keys={'op','object','from','to'}
        fields(op,keys,keys)
        oid=op['object']
        obj=self.drawable(oid,('shape','textbox','image','movie','gallery','model3d','group','equation'),fixed=True)
        if obj['kind']=='group':
            from .groups import members
            members(self,obj)
        r=self.tx.current(oid)
        if obj['kind']=='equation':
            from .object_edit import recent
            from .equations import check_existing
            recent(self.tx)
            check_existing(self,obj)
        if obj['kind']=='model3d':
            from .scene import resize
            from .object_edit import recent
            recent(self.tx)
            return resize(self,r,op,move=True)
        path=draw_path(r.kind)
        draw=r.body.sub(*path)
        box=frame_of(draw)
        canvas=self.model['document']['size']
        old=pair_of(op['from'],*canvas)
        new=pair_of(op['to'],*canvas)
        require(box and old!=new and all(abs(a-b)<.01 for a,b in zip(old,box[:2]))
                and not scalar(draw.sub(1).get(4)) and draw.sub(1).get(3)==3,
                'geometry mismatch or transformed object')
        box_of(new+box[2:],canvas)
        self.tx.update(oid,r.body.within(path+(1,),lambda g:g.put(1,point(*new))))

    def image(self,op):
        keys={'op','object','sha256','asset'}
        fields(op,keys|{'inside','isolate'},keys)
        oid=op['object']
        obj=self.drawable(oid,('image',),inside=op.get('inside'))
        isolate=op.get('isolate',False)
        require(type(isolate) is bool,'use a Boolean isolate option')
        require(set(obj.get('assets',{}))=={'image'} and not obj.get('mask_id'),
                'use Pages for masks, thumbnails, adjustments or multiple renditions')
        aid=obj['assets']['image']
        row=self.model['media'][aid]
        require(row['available'] and oid in row['owners'] and (row['owners']==[oid] or isolate) and aid not in self.touched_assets
                and row['sha256']==op['sha256'],'shared, unavailable, changed or repeated image')
        name=row['member']
        require(sum(v['member']==name for v in self.model['media'].values())==1,
                'shared image member')
        key=string(op['asset'],limit=64)
        require(key in self.assets,'the replacement needs a matching --asset NAME=PATH')
        self.tx.used_assets.add(key)
        before=inspect(self.d.read(name))
        after=read(self.assets[key])
        require(after.digest!=before.digest and after.size==before.size==tuple(obj['source_size'])
                and after.extension==before.extension,'use a different image with identical pixel dimensions and format')
        if isolate:
            from .resources import Assets,retire_ownership
            from .object_edit import recent
            tx=self.tx
            recent(tx)
            r=tx.current(oid)
            require(r.kind==3005 and len(r.payloads)==1 and r.infos[0].packed(6)==[aid] and
                    tx.d.location[oid]==tx.document and r.body.all(11)==[ref(aid)] and
                    all(f.n in (1,3,4,7,9,11,18,19) for f in r.body.fields) and
                    r.body.get(7,0)==r.body.get(18,0)==0,
                    'isolate one simple local image without masks or additional renditions')
            new,im=Assets(tx,self.assets).get(key)
            require(im.digest==after.digest and new!=aid,'replacement changed during read')
            retire_ownership(tx,self.model,{oid:([aid],[new])})
            tx.update(oid,r.body.put(11,ref(new)),data=[new])
            self.touched_assets.add(aid)
            return
        updated=[]
        for raw in self.tx.meta.all(4):
            m=Message(raw)
            if m.get(1)==aid:
                require(m.get(2)==checksum(before.blob) and m.get(18)==len(before.blob)
                        and {f.n for f in m.fields}<={1,2,3,4,10,18},'unsupported asset metadata')
                raw=bytes(m.put(2,checksum(after.blob)).put(18,len(after.blob)))
            updated.append(raw)
        self.tx.meta=self.tx.meta.replace(4,updated)
        self.tx.extra[name]=after.blob
        self.touched_assets.add(aid)

    def link(self,op):
        keys={'op','storage','at','old','new'}
        fields(op,keys,keys)
        _,m=self.storage(op)
        at=num(op['at'],0,units(plain(m)),integer=True)
        target=dict(runs_for(m,11)).get(at)
        require(target is not None and self.d.objects[target].kind==2032,'select a URL field by its exact start')
        count=sum(v==target for r in self.d.of_kind(2001) for _,v in runs_for(r.body,11))
        require(count==1,'shared URL field')
        source=self.tx.current(target).body
        require(source.string(2)==op['old'] and op['old']!=op['new'],'URL mismatch or unchanged URL')
        self.tx.update(target,source.put(2,url_string(op['new'])))

    def margins(self,op):
        keys={'op','from','to'}
        fields(op,keys,keys)
        before=fields(op['from'],MARGINS)
        after=fields(op['to'],MARGINS)
        require(before and before.keys()==after.keys() and before!=after,'match old and new margin keys')
        root=self.tx.current(1).body
        require(self.model['document']['mode']=='flow','use word processing for margins')
        for key,value in before.items():
            n=MARGINS[key]
            require(abs(scalar(root.get(n))-num(value,0,500))<.01,'margin precondition failed')
            root=root.put(n,num(after[key],0,500),5)
        w,h=self.model['document']['size']
        props={key:scalar(root.get(n)) for key,n in MARGINS.items()}
        require(w-props['left']-props['right']>=90 and h-props['top']-props['bottom']>=90,
                'insufficient body area')
        for slot,edge in [('header','top'),('footer','bottom')]:
            if self.model['document'][slot+'_enabled']:
                require(props[slot]+14<=props[edge],'insufficient header/footer area')
        self.tx.update(1,root)

    def apply(self,ops):
        for op in ops:
            require(isinstance(op,dict),'each operation must be an object')
            from . import object_edit
            from .table_edit import EDITS as table_ops
            text_ops=('replace','set_text','insert_before','span','paragraph','paragraph_format','columns')
            object_ops=('fill','alt','frame','background','appearance','transform','lock')
            k=enum(op.get('op'),(*contents_ops,'document_mode','add_note','move_note','remove_note',*text_ops,*object_ops,*table_ops,'section_art_move','character_format','rich_text','ruby','language','drop_cap','list','named_list','thread','thread_lock','named_style','move','equation','insert_equation','section_copy','section_split','section_order','page_order','layout_insert','layout_copy','layout_remove_blank','break','link','link_range','bookmark','retarget','remove_bookmark','unlink','image','margins','page_size','merge','unmerge','cell','cell_format','cell_convert','custom_format','remove_custom_format','cell_style','cell_rules','formula','chart','chart_type','chart_dataset','chart_frame','chart_legend','chart_extend','chart_palette','chart_format','notes','date','merge_field','mask','image_adjustments','reshape','line_points','line_style','connection','running','running_enabled','page_settings','section','page_format','template_name','insert_merge','copy_merge','remove_merge','fill_field','personalize','playback','clip','gallery','gallery_alt','gallery_insert','gallery_remove','gallery_image','pose','group','ungroup','layers','arrange','wrap','anchor_offset','placement','attach','detach'))
            if k in contents_ops:
                from .contents_edit import change as change_contents
                require(len(ops)==1,'change contents in a separate patch')
                change_contents(self,op)
            elif k=='document_mode':
                from .mode import change as convert_mode
                require(len(ops)==1,'convert a document in its own patch')
                convert_mode(self,op)
            elif k=='section_art_move':
                from .section_art import change as move_art
                require(len(ops)==1,'move a section object in a separate patch')
                move_art(self,op)
            elif k in text_ops:self.text(op)
            elif k in object_ops:getattr(object_edit,k)(self,op)
            elif k in ('character_format','rich_text'):
                from .character_edit import format_range,rich_text
                require(len(ops)==1,'edit character properties in a separate patch')
                (format_range if k=='character_format' else rich_text)(self,op)
            elif k in ('ruby','language','drop_cap'):
                from . import language
                require(len(ops)==1,'edit the guide, writing system or initial in a separate patch')
                {'ruby':language.ruby,'language':language.settings,'drop_cap':language.cap}[k](self,op)
            elif k in ('date','merge_field'):
                from .fields import change
                change(self,op)
            elif k in ('insert_merge','copy_merge','remove_merge'):
                from .forms import change_range
                require(all(v.get('op') in ('insert_merge','copy_merge','remove_merge') for v in ops),
                        'edit recipient ranges in their own patch')
                change_range(self,op)
            elif k in ('fill_field','personalize'):
                from . import forms
                getattr(forms,k)(self,op)
            elif k=='named_list':
                require(len(ops)==1,'update a shared list in its own patch')
                from .lists import named
                named(self,op)
            elif k=='list':
                from .lists import edit as list_edit
                list_edit(self,op)
            elif k in ('thread','thread_lock'):
                require(len(ops)==1,'change thread membership or lock in a separate patch')
                from .threads import change
                change(self,op)
            elif k=='named_style':
                object_edit.recent(self.tx)
                from .paragraphs import named
                named(self,op)
            elif k=='template_name':
                from .masters import rename
                rename(self,op)
            elif k in ('running','running_enabled'):
                from .running import change as running
                require(all(o.get('op') in ('running','running_enabled') for o in ops),
                        'edit running slots separately from other changes')
                running(self,op)
            elif k in ('page_settings','section','page_format'):
                from .pagination import change
                change(self,op)
            elif k in ('equation','insert_equation'):
                from .equations import change,place
                require(len(ops)==1,'change an equation in a separate patch')
                (change if k=='equation' else place)(self,op)
            elif k in ('wrap','anchor_offset','placement','attach','detach'):
                from . import wrapping
                require(k in ('wrap','anchor_offset') or len(ops)==1,
                        'change object placement in a separate patch')
                getattr(wrapping,k)(self,op)
            elif k=='arrange':
                from .groups import arrange
                arrange(self,op)
            elif k in ('group','ungroup','layers'):
                from . import groups
                require(len(ops)==1,'use a separate patch for layer or group membership')
                object_edit.recent(self.tx)
                getattr(groups,k)(self,op)
            elif k=='pose':
                from .scene import change
                change(self,op)
            elif k in ('gallery_insert','gallery_remove','gallery_image'):
                from .gallery_items import change as gallery_items
                require(len(ops)==1,'edit one gallery membership or image at a time')
                gallery_items(self,op)
            elif k in ('gallery','gallery_alt'):
                from . import gallery
                (gallery.change if k=='gallery' else gallery.alt)(self,op)
            elif k in ('playback','clip'):
                from .media import change
                change(self,op)
            elif k in ('section_copy','section_split','section_order'):
                from .flow_sections import change as change_sections
                require(len(ops)==1,'change the section set in a separate patch')
                change_sections(self,op)
            elif k in ('page_order','layout_insert','layout_copy','layout_remove_blank'):
                from .sheets import operation as sheets
                require(len(ops)==1,'change the page set in a separate patch')
                sheets(self,op)
            elif k=='break':
                from .breaks import change as change_break
                require(len(ops)==1,'change a break in its own patch')
                change_break(self,op)
            elif k in ('link_range','bookmark','retarget','remove_bookmark','unlink'):
                require(len(ops)==1,'change a field range or internal target in its own patch')
                from .links import change as change_link
                change_link(self,op)
            elif k=='page_size':
                from .paper import resize
                require(len(ops)==1,'change the paper in its own patch')
                resize(self,op)
            elif k in ('reshape','line_points'):
                from .paths import change
                change(self,op)
            elif k=='image_adjustments':
                from .adjustment import change
                change(self,op)
            elif k=='mask':
                from .masks import change
                change(self,op)
            elif k in ('add_note','move_note','remove_note'):
                require(len(ops)==1,'apply one note marker transaction at a time')
                from .note_edit import change as note_edit
                note_edit(self,op)
            elif k=='notes':
                from .notes import change
                change(self,op)
            elif k in ('chart_type','chart_dataset','chart_frame','chart_legend','chart_extend','chart_palette'):
                from .chart_edit import change as change_chart
                if k=='chart_palette':require(len(ops)==1,'change shared chart colors in a separate patch')
                change_chart(self,op)
            elif k=='chart_format':
                from .chart_format import change as format_chart
                require(len(ops)==1,'format a chart in its own patch')
                format_chart(self,op)
            elif k=='chart':
                from .charts import change
                change(self,op)
            elif k in table_ops:
                require(len(ops)==1,'change the table structure in a separate patch')
                from .table_edit import edit as edit_table
                edit_table(self,op)
            elif k in ('merge','unmerge'):
                require(len(ops)==1,'change the merged range in a separate patch')
                from .merge import edit as merge_edit
                merge_edit(self,op)
            elif k=='connection':
                from .connections import change as change_connection
                require(len(ops)==1,'change one connection per patch')
                change_connection(self,op)
            elif k=='line_style':
                from .line_style import change as change_line
                require(len(ops)==1,'change a line appearance in a separate patch')
                change_line(self,op)
            elif k=='cell_style':
                from .cell_styles import change as change_style
                change_style(self,op)
            elif k=='cell_rules':
                from .highlights import edit as edit_rules
                edit_rules(self,op)
            elif k in ('custom_format','remove_custom_format'):
                from .custom_formats import change as change_format
                require(len(ops)==1,'edit one shared definition at a time')
                change_format(self,op)
            elif k in ('cell_format','cell_convert'):
                from .grid_edit import edit as edit_grid
                edit_grid(self,op)
            elif k in ('cell','formula'):
                from .cell_edit import change_cell
                self.drawable(op.get('object'),('table',))
                change_cell(self.tx,op)
            else:getattr(self,k)(op)
        require(self.tx.used_assets==self.assets.keys(),'extra --asset binding')
        return self.tx


@contextmanager
def changes(source,spec,assets=None):
    fields(spec,{'operations','source_sha256'},{'operations'})
    ops=spec['operations']
    require(isinstance(ops,list) and 0<len(ops)<=250,'use 1 to 250 ordered operations')
    from .table_edit import EDITS as table_ops
    if any(isinstance(o,dict) and 'isolate' in o for o in ops):
        require(len(ops)==1 and 'source_sha256' in spec,'isolate a single image with source_sha256')
    if any(isinstance(o,dict) and 'inside' in o for o in ops):
        require(len(ops)==1 and 'source_sha256' in spec and isinstance(ops[0]['inside'],dict),
                'identify one nested drawing with its owner and source_sha256')
    if any(isinstance(o,dict) and o.get('op') in (*contents_ops,'document_mode','section_art_move','gallery_insert','gallery_remove','gallery_image','add_note','move_note','remove_note',*table_ops,'reshape','line_points','line_style','connection','equation','insert_equation','insert_merge','copy_merge','remove_merge','image_adjustments','character_format','rich_text','language','ruby','drop_cap','named_style','named_list','cell_rules','custom_format','remove_custom_format','chart_palette','chart_format','running','running_enabled','merge','unmerge','break','section_copy','section_split','section_order','page_order','layout_insert','layout_copy','layout_remove_blank') for o in ops):
        require('source_sha256' in spec,'this structural or shared edit requires source_sha256')
    before=fingerprint(source)
    require(spec.get('source_sha256',before['sha256'])==before['sha256'],'source fingerprint differs')
    with Document(source) as d:
        model=project(d,True)
        report=structural(d,model=model)
        require(not report['warnings'],'direct edits refused. '+', '.join(report['warnings'][:6]))
        require(not d.of_kind(2240) or (len(ops)==1 and isinstance(ops[0],dict) and ops[0].get('op') in contents_ops),
                'use a contents operation or refresh the live table of contents with Pages on a duplicate')
        require(not d.of_kind(2060) and not d.of_kind(2062) and not d.body(1).get(40),
                'use Pages on a duplicate for review documents')
        require(not identity(d)[0].get('hasExternalReferenceOrMissingData'),'source reports missing content')
        editor=Editor(d,model,assets or {})
        tx=editor.apply(ops)
        if any(o['op'] in (*table_ops,'merge','unmerge') for o in ops):
            from .grid import refresh_count
            refresh_count(tx)
        yield tx,before
    require(before==fingerprint(source),'source changed during editing')


def edit(source,spec,destination,assets=None):
    with changes(source,spec,assets) as (tx,before):
        def validate(d):
            require(before==fingerprint(source),'source changed before publication')
            return against(tx,d)
        result=tx.finish(destination,validate)
        return {**result,'source_sha256':before['sha256'],'operations':len(spec['operations']),
                'changed_records':sorted(tx.changed),'added_records':len(tx.by_id),
                'consumed_fields':sorted(tx.consumed),
                'removed_previews':sorted(n for n in tx.omit if not n.startswith('Data/')),
                'retired_renditions':len([n for n in tx.omit if n.startswith('Data/')]),'source_unchanged':True}


def check_edit(source,spec,d,assets=None):
    with changes(source,spec,assets) as (tx,_):
        tx.prepare()
        return {**structural(d),**against(tx,d)}

