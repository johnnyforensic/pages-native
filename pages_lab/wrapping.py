# SPDX-License-Identifier: MPL-2.0
"""Flow ownership and object wrapping. The 2003 offset and the last page frame are different."""
from __future__ import annotations
from .wire import Message,ref,field,scalar
from .util import fields,require,enum,num,box_of,pair_of,string
from .text import units,utf16slice,plain,entries,refs_for,RUNS
from .graph import prototype
from .read import MARGINS,WRAP,draw_path,frame_of
from .drawing import point
from .object_edit import recent

MODES={v:k for k,v in WRAP.items() if k!=0}
FITS={'rectangle':0,'contour':1}
CAPABLE=('shape','textbox','image','movie','gallery','model3d','group','equation')
SWITCH=('shape','textbox','image','movie','gallery','equation')

def options(w):
    return dict(mode=WRAP.get(w.get(1),'other'),fit={0:'rectangle',1:'contour'}.get(w.get(3),'other'),
                spacing=scalar(w.get(4)),alpha=scalar(w.get(5)),side_code=w.get(2),flags=w.get(6))

def patch(w,spec,*,picture=False,old=None):
    keys={'mode','fit','spacing'}|({'alpha'} if picture else set())
    fields(spec,keys)
    require(spec and [f.n for f in w.fields]==[1,2,3,4,5,6] and w.get(2)==2 and
            w.get(3) in (0,1) and w.get(6)==0,'unsupported wrap or empty specification')
    def assign(v):
        out=w
        if 'mode' in v:out=out.put(1,MODES[enum(v['mode'],MODES)])
        if 'fit' in v:out=out.put(3,FITS[enum(v['fit'],FITS)])
        if 'spacing' in v:out=out.put(4,num(v['spacing'],0,144),5)
        if 'alpha' in v:out=out.put(5,num(v['alpha'],0,1),5)
        return out
    if old is not None:
        fields(old,keys)
        require(old.keys()==spec.keys() and bytes(assign(old))==bytes(w),'guard every changed wrap setting')
    after=assign(spec)
    require(after.get(1) in MODES.values() and (old is None or bytes(after)!=bytes(w)),
            'wrap mode not eligible or unchanged')
    return after

def describe_anchor(d,a):
    r=d.objects.get(a['attachment_id'])
    if r and r.kind==2003:
        m=r.body
        a['relative_codes']=[m.get(2),m.get(4)]
        a['displacement']=[scalar(m.get(3)),scalar(m.get(5))]

def fixed(drawings,spec):
    settings=spec.get('wrap')
    if 'wrap' not in spec:return drawings.item(spec)
    require(spec.get('kind') not in ('chart','audio') and isinstance(settings,dict),
            'choose text wrapping on fixed artwork')
    tx=drawings.tx
    require(tx.current(tx.current(1).body.rid(7)).body.get(1),'choose wrapping in a word-processing document')
    # Set options structurally while the drawing is being built, before assigning it a record.
    drawings.next_wrap=settings
    try:
        oid=drawings.item({k:v for k,v in spec.items() if k!='wrap'})
        require(drawings.next_wrap is None,'unsupported object for wrapping')
        return oid
    finally:drawings.next_wrap=None

def flow_item(story,run):
    """Attach a native shape, text box or image at the current UTF-16 position."""
    inline='inline' in run
    key='inline' if inline else 'anchor'
    fields(run,{key})
    require(hasattr(story,'drawing_context') and (story.kind==0 or
            (story.kind in (1,3) and inline and hasattr(story,'inline_owner'))),
            'anchor to the body or insert inline in a body, independent box or running slot')
    drawings,area=story.drawing_context
    tx=drawings.tx
    raw=run[key]
    require(isinstance(raw,dict) and not {'page','locked','angle','mask','flip_horizontal','caption','title'}&raw.keys()
            and raw.get('kind') not in ('group','chart','movie','model3d','gallery','audio','bubble','callout'),
            'place an ordinary unrotated shape, picture or text box in a run')
    if story.kind!=0:
        require(raw.get('kind') in ('rectangle','ellipse','image') and
                not set(raw)&{'blocks','text','adjustments','effects','style'} and not drawings.in_run and
                drawings.next_wrap is None,'choose a simple inline graphic without nested content')
    spec=dict(raw)
    require('box' not in spec,'use size and, for an anchor, offset')
    w,h=pair_of(spec.pop('size',None),*area)
    require(min(w,h)>0,'empty drawing')
    if inline:
        require('offset' not in spec and 'wrap' not in spec,'inline content moves with its character')
        x=y=0
        spec['box']=[0,0,w,h]
    else:
        require(not tx.current(1).body.get(39),'anchor to a horizontal story')
        x,y=pair_of(spec.pop('offset',None),*area)
        box_of([x,y,w,h],area)
        # Cached origin only. Pages positions this using the attachment relative to the text line.
        spec['box']=[scalar(tx.current(1).body.get(MARGINS['left']))+x,
                     scalar(tx.current(1).body.get(MARGINS['top']))+y,w,h]
        drawings.next_wrap={'mode':'around',**fields(spec.pop('wrap',{}),{'mode','fit','spacing','alpha'})}
    drawings.in_run=inline
    try:
        oid=drawings.item(spec,owner=getattr(story,'inline_owner',tx.root))
        require(getattr(drawings,'next_wrap',None) is None,'wrap not applied to anchor')
    finally:
        drawings.in_run=False
        drawings.next_wrap=None
    if not inline:drawings.anchored.append(oid)
    story.attach_field(attachment(tx,oid,x,y))

def attachment(tx,oid,x,y):
    base=prototype(2003,1736323)
    m=base.body.put(1,ref(oid)).put(2,0).put(3,x,5).put(4,0).put(5,y,5)
    return tx.add(2003,m,[oid],proto=base)

def editable(editor,oid,kinds):
    recent(editor.tx)
    obj=editor.drawable(oid,kinds)
    if obj['kind']=='equation':
        from .equations import check_existing
        check_existing(editor,obj)
    require('thread_id' not in obj,'linked boxes must stay on their page')
    r=editor.tx.current(oid)
    require(len(r.payloads)==1,'unsupported alternate drawing representation')
    path=draw_path(r.kind)
    return obj,r,path,r.body.sub(*path)

def wrap(editor,op):
    keys={'op','object','from','to'}
    fields(op,keys,keys)
    obj,r,path,draw=editable(editor,op['object'],CAPABLE)
    require(editor.model['document']['mode']=='flow' and obj['placement']!='inline' and
            draw.sub(3).get(1) in MODES.values(),'wrap fixed or floating objects in word processing')
    require(isinstance(op['from'],dict),'supply the previous wrap settings')
    w=patch(draw.sub(3),op['to'],picture=obj['kind']=='image',old=op['from'])
    editor.tx.update(r.oid,r.body.within(path,lambda g:g.put(3,w)))

def anchor_of(editor,obj):
    tx=editor.tx
    require(obj['placement'] in ('inline','anchored') and obj.get('parent')==tx.root and
            len(obj['anchors'])==1 and obj['anchors'][0]['storage_id']==tx.root,
            'use a body attachment')
    aid=obj['anchors'][0]['attachment_id']
    r=tx.current(aid)
    m=r.body
    require(r.kind==2003 and len(r.payloads)==1 and [f.n for f in m.fields]==[1,2,3,4,5]
            and m.rid(1)==obj['id'] and (m.get(2),m.get(4))==(0,0) and
            r.infos[0].packed(5)==[obj['id']] and not r.infos[0].packed(6)
            and sum(v.rid(2)==aid for v in entries(tx.current(tx.root).body,9))==1,
            'unsupported or repeated attachment')
    return r

def anchor_offset(editor,op):
    keys={'op','object','from','to'}
    fields(op,keys,keys)
    obj,r,path,draw=editable(editor,op['object'],SWITCH)
    require(obj['placement']=='anchored' and draw.sub(3).get(1) in MODES.values() and
            draw.sub(1).get(3)==3 and not scalar(draw.sub(1).get(4)),'use a floating, unrotated body object')
    a=anchor_of(editor,obj)
    canvas=editor.model['document']['size']
    x,y=pair_of(op['to'],*canvas)
    dx,dy=pair_of(op['from'],*canvas)
    require(abs(scalar(a.body.get(3))-dx)<.001 and abs(scalar(a.body.get(5))-dy)<.001 and
            (dx,dy)!=(x,y),'anchor offset changed or unchanged request')
    left,top,w,h=frame_of(draw)
    margins=editor.model['document']['margins']
    require(x+w<=canvas[0]-margins['left']-margins['right']+.01 and
            y+h<=canvas[1]-margins['top']-margins['bottom']+.01,'anchor exceeds the body area')
    new=box_of([left+x-dx,top+y-dy,w,h],canvas)
    editor.tx.update(a.oid,a.body.put(3,x,5).put(5,y,5))
    editor.tx.update(r.oid,r.body.within(path+(1,),lambda g:g.put(1,point(*new[:2]))))

def order_change(tx,oid,append):
    order=tx.current(tx.d.body(1).rid(20))
    ids=order.body.refs(1)
    require(order.kind==10015 and len(order.payloads)==1 and order.infos[0].packed(5)==ids and
            ids.count(oid)==int(not append) and order.body.all(1)==list(map(ref,ids)),
            'ambiguous stacking order')
    if append:ids.append(oid)
    else:ids.remove(oid)
    tx.update(order.oid,order.body.replace(1,map(ref,ids)),refs=ids)

def placement(editor,op):
    """Change a body attachment's flow behavior without removing or inserting any text."""
    keys={'op','object','from','to'}
    fields(op,keys,keys)
    obj,r,path,draw=editable(editor,op['object'],SWITCH)
    anchor_of(editor,obj)
    old=draw.sub(3)
    require(op['from']==WRAP.get(old.get(1)) and
            ((op['from']=='inline')^(op['to']=='inline')),'switch between inline and a floating wrap mode')
    wanted=enum(op['to'],WRAP.values())
    code=0 if wanted=='inline' else MODES[wanted]
    order_change(editor.tx,r.oid,code!=0)
    editor.tx.update(r.oid,r.body.within(path+(3,),lambda w:w.put(1,code)))
    if obj['kind']=='equation':
        from .equations import placement as convert
        convert(editor.tx,r.oid,code==0)

def marker(editor,at,aid,inserting,*,equation=False):
    """Change one U+FFFC strictly within plain text. Never slide across a run boundary."""
    from .edit import boundary
    tx=editor.tx
    _,m=editor.storage({'storage':'body'})
    t=plain(m)
    num(at,1,units(t)-1,integer=True)
    require(not any(m.get(n) for n in (8,11,15,16,18)) and not any(v.rid(2) for v in entries(m,28)),
            'place the anchor in a plain story')
    left=utf16slice(t,0,at)
    right=utf16slice(t,at+(0 if inserting else 1))
    require(boundary(t,len(left)) and right and left[-1].isprintable() and
            (right[0].isprintable() or equation and right[0]=='\n')
            and '\ufffc' not in left[-1]+right[0] and boundary(left+right,len(left)),
            'point inside an ordinary paragraph')
    rows=entries(m,9)
    if inserting:
        require(not any(e.get(1)==at for e in rows),'an attachment is already present')
    else:
        require(t[len(left)]=='\ufffc' and sum(e.get(1)==at and bytes(e)==ref(at)+field(2,ref(aid))
                                               for e in rows)==1,'attachment marker changed')
    for n in RUNS:
        if not m.get(n):continue
        entries_new=[]
        for e in entries(m,n):
            p=e.get(1)
            if n==9 and not inserting and p==at:continue
            require(p!=at and (inserting or p!=at+1),'choose an anchor away from run edges')
            entries_new.append(e.put(1,p+(1 if inserting else -1)) if p>at else e)
        if n==9 and inserting:
            entries_new.append(Message(ref(at)+field(2,ref(aid))))
            entries_new.sort(key=lambda e:e.get(1))
        if n==9 and not entries_new:
            require({f.n for f in m.sub(9).fields}=={1},'unknown attachment table')
            m=m.replace(n,[])
        else:m=m.put(n,m.sub(n).replace(1,entries_new))
    if inserting and not rows:m=m.put(9,field(1,ref(at)+field(2,ref(aid))))
    m=m.put(3,left+('\ufffc' if inserting else '')+right)
    tx.update(tx.root,m,refs=refs_for(m))

def fixed_map(editor,oid,page,append):
    tx=editor.tx
    layer=tx.current(tx.d.body(1).rid(3))
    rows=list(map(Message,layer.body.all(1)))
    require(layer.kind==10010 and len(layer.payloads)==1 and not layer.body.get(2)
            and all({f.n for f in row.fields}=={1,4} and
                    all(bytes(x)==field(1,ref(x.rid(1))) for x in map(Message,row.all(4))) for row in rows),
            'use a plain page layer')
    current=editor.model['fixed_pages']
    pages={p:ids[:] for p,ids in current.items()}
    num(page,1,1000000,integer=True)
    require(sorted(pages)==list(pages) and layer.infos[0].packed(5)==sum(pages.values(),[]),
            'unsupported page order')
    if append:
        require(oid not in sum(pages.values(),[]),'object is already fixed')
        pages.setdefault(page,[]).append(oid)
    else:
        require(page in pages and pages[page].count(oid)==1,'page does not match fixed object')
        pages[page].remove(oid)
        if not pages[page]:del pages[page]
    pages=dict(sorted(pages.items()))
    out=[ref(p-1)+b''.join(field(4,field(1,ref(k))) for k in ids) for p,ids in pages.items()]
    tx.update(layer.oid,layer.body.replace(1,out),refs=sum(pages.values(),[]))

def attach(editor,op):
    keys={'op','object','page','at','before','offset'}
    fields(op,keys,keys)
    obj,r,path,draw=editable(editor,op['object'],SWITCH)
    tx=editor.tx
    require(obj['placement']=='fixed' and draw.sub(3).get(1) in MODES.values()
            and not obj.get('parent') and not obj.get('mask_id'),'select an ordinary fixed drawing')
    body=plain(tx.current(tx.root).body)
    pos=num(op['at'],1,units(body)-1,integer=True)
    require(utf16slice(body,pos).startswith(string(op['before'],limit=256,multiline=obj['kind']=='equation')),'check text after the insertion point')
    x,y=pair_of(op['offset'],*editor.model['document']['size'])
    margins=editor.model['document']['margins']
    w,h=editor.model['document']['size']
    box_of([x,y,*obj['box'][2:]],[w-margins['left']-margins['right'],h-margins['top']-margins['bottom']])
    aid=attachment(tx,r.oid,x,y)
    marker(editor,pos,aid,True,equation=obj['kind']=='equation')
    fixed_map(editor,r.oid,op['page'],False)
    tx.update(r.oid,r.body.within(path,lambda g:g.put(2,ref(tx.root))))

def detach(editor,op):
    keys={'op','object','page','at','to'}
    fields(op,keys,keys)
    obj,r,path,draw=editable(editor,op['object'],SWITCH)
    tx=editor.tx
    anchor=anchor_of(editor,obj)
    aid=anchor.oid
    require(obj['placement']=='anchored' and obj['anchors'][0]['offset']==op['at'] and
            not obj.get('mask_id') and not scalar(draw.sub(1).get(4)) and draw.sub(1).get(3)==3,
            'select an anchored object at the recorded position')
    require(op['page']==1 and tx.current(tx.d.body(1).rid(20)).body.refs(1)[-1]==r.oid,
            'use a frontmost body object on the first page')
    require(tx.d.location[aid]==tx.document and
            [v.oid for v in tx.d.objects.values() if any(aid in i.packed(5) for i in v.infos)]==[tx.root]
            and not any(Message(k).get(2)==aid for c in tx.parts.values() for k in c.all(6))
            and not any(Message(k).get(1)==aid for c in tx.parts.values() for k in c.all(11))
            and anchor.infos[0].get(2)==prototype(2003,1736323).infos[0].get(2)
            and len(anchor.infos[0].fields)==4 and len(anchor.header.fields)==2
            and {f.n for f in anchor.infos[0].fields}=={1,2,3,5},'shared or unrecognized attachment')
    xy=pair_of(op['to'],*editor.model['document']['size'])
    box_of(xy+obj['box'][2:],editor.model['document']['size'])
    marker(editor,op['at'],aid,False,equation=obj['kind']=='equation')
    fixed_map(editor,r.oid,op['page'],True)
    out=draw.replace(2,[]).within((1,),lambda g:g.put(1,point(*xy)))
    tx.update(r.oid,r.body.within(path,lambda _:out))
    tx.consumed.add(aid)

