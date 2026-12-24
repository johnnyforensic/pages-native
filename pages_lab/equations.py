# SPDX-License-Identifier: MPL-2.0
"""Reuse verified native equations, including editable markup and their own PDF.

Use Pages' equation editor on a scratch copy to typeset new expressions.
Never take a PDF and guess (or invent) the associated mathematical source.
"""
from __future__ import annotations
from hashlib import sha256
import re
from pathlib import Path

from .archive import Document
from .graph import control,source_records
from .wire import Message,ref,scalar,field
from .util import fields,num,require,string,pair_of,box_of
from .resources import checksum,existing,unique_catalog
from .snapshot import fingerprint
from .drawing import point

SEED='90-mathml.pages'
STYLE='equation-0-imageStyle'
FLOAT='971-math-floating.pages'
KEYS={'asset','object','source'}
RENDER_LIMIT=4*1024**2
CATALOG_FLAGS=field(100,field(3,0)+field(5,0)+field(7,0))


def describe(m):
    from .read import color
    text=m.string(100) or m.string(103) or ''
    style=m.sub(101)
    return dict(source=text,original=m.string(103),
                syntax='mathml' if '<math' in text.lower() else 'latex',
                size=scalar(style.get(3)),font=style.string(5),color=color(style.sub(7)),baseline=scalar(m.get(102)))


def data(d,aid,original,limit):
    rows=[m for m in map(Message,d.body(2).all(4)) if m.get(1)==aid]
    require(len(rows)==1,'ambiguous equation resource')
    row=rows[0]
    flags=original=='equation.pdf' and row.get(10)==CATALOG_FLAGS
    expected={1,2,3,4,18}|({10} if flags else set())
    require(row.string(3)==original and sorted(f.n for f in row.fields)==sorted(expected),
            'unexpected native equation catalog')
    n='Data/'+row.string(4)
    require(n in d.source and d.media()[aid].get('available'),'missing equation resource')
    value=d.read(n)
    require(len(value)==row.get(18) and len(value)<=limit and checksum(value)==row.get(2),
            'invalid equation resource')
    return value


def publish(tx,stem,extension,value):
    seen=existing(tx,value)
    if seen is not None:
        row,=[item for item in map(Message,tx.meta.all(4)+tx.new_data) if item.get(1)==seen]
        require(row.string(3)==stem+'.'+extension,'unexpected owner of equation data')
        return seen
    tx.next_data+=1
    aid=tx.next_data
    name=f'{stem}-{aid}.{extension}'
    k='Data/'+name
    require(k not in tx.d.source and k not in tx.extra,'duplicate data member')
    m=(Message().put(1,aid).put(2,checksum(value)).put(3,stem+'.'+extension)
       .put(4,name).put(18,len(value)))
    tx.new_data.append(bytes(m))
    tx.extra[k]=value
    return aid


def setup(tx,seed):
    """Install a measured environment once or require a byte-identical existing one."""
    env=data(seed,seed.body(1).rid(45),'EQKitEnvironment.plist',512000)
    r=tx.current(1)
    require(r.kind==10000 and len(r.payloads)==1,'unsupported document record')
    key,=[x for x in seed.objects[1].infos[0].all(4) if Message(x).sub(1).get(1)==b'-']
    oldkeys=[x for x in r.infos[0].all(4) if Message(x).sub(1).get(1)==b'-']
    if r.body.get(45):
        aid=r.body.rid(45)
        require(oldkeys==[key] and r.infos[0].packed(6)==[aid] and
                data(tx.d,aid,'EQKitEnvironment.plist',512000)==env,'unexpected equation environment')
    else:
        require(not oldkeys and not r.infos[0].packed(6),'unsupported document resource graph')
        aid=publish(tx,'EQKitEnvironment','plist',env)
        tx.update(1,r.body.put(45,ref(aid)),data=[aid])
        tx.data_owners[1][aid].append(1)
        root=tx.current(1)
        info=root.infos[0]
        tx.changed[1]=root.changed(root.body,info=info.replace(4,info.all(4)+[key]))
    proto=seed.objects[1732653]
    styles=[o.oid for o in tx.d.of_kind(3016) if o.body.sub(1).string(2)==STYLE]
    m=proto.body.within((1,),lambda s:s.put(5,ref(tx.sheet)))
    if not styles:
        return tx.add_style(3016,m,[],proto=proto,identifier=STYLE)
    require(len(styles)==1 and bytes(tx.d.body(styles[0]))==bytes(m),'unexpected equation style')
    return styles[0]


def prototype(inline):
    return source_records(SEED)[1732758] if inline else source_records(FLOAT)[1732708]


def rendering(blob,size):
    """The EQKit PDF has one media box. A negative x-origin is normal."""
    require(blob.startswith(b'%PDF-') and blob.rstrip().endswith(b'%%EOF') and
            not re.search(rb'/(?:OpenAction|JavaScript|Launch|EmbeddedFile|Encrypt)\b',blob),
            'unexpected equation rendering')
    boxes=re.findall(rb'/MediaBox\s*\[([0-9+.\- \n]+)\]',blob)
    require(len(boxes)==1 and len(boxes[0].split())==4,'expected a single native equation media box')
    x,y,w,h=map(float,boxes[0].split())
    require(abs(w-x-size[0])<.002 and abs(h-y-size[1])<.002,
            'equation dimensions do not match the rendering')


def get(source,oid,expected,seed):
    from .read import pair,WRAP
    donor=source.objects.get(oid)
    require(donor and donor.kind==3005 and len(donor.payloads)==1,'select a native equation object')
    m=donor.body
    draw=m.sub(1)
    inline=draw.sub(3).get(1)==0
    proto=prototype(inline)
    meta=donor.infos[0]
    require(sorted(f.n for f in m.fields)==sorted(f.n for f in proto.body.fields)
            and meta.get(2)==proto.infos[0].get(2) and meta.all(4)==proto.infos[0].all(4)
            and expected and m.string(103)==expected and (not inline or m.string(100)==expected)
            and draw.sub(3).get(1) in WRAP and not draw.get(5) and draw.sub(1).get(3)==3
            and not scalar(draw.sub(1).get(4)) and (m.get(7),m.get(18))==(0,0),
            'use an ordinary unmodified equation with matching markup from Pages')
    native_style=seed.body(1732653).within((1,),lambda z:z.put(5,ref(source.body(1).rid(2))))
    require(source.body(m.rid(3),3016).raw==native_style.raw,'unexpected equation image style')
    style=m.sub(101)
    require(sorted(f.n for f in style.fields)==[3,5,7,46] and style.string(5)
            and style.get(46)==field(1,style.get(7)) and describe(m)['color'],
            'unexpected equation typography')
    num(scalar(style.get(3)),1,1000)
    size=pair(m.sub(4))
    box_of([0,0,*size],[10000,10000])
    require(m.get(4)==draw.sub(1).get(2) and m.get(9) in (m.get(4),point(0,0)),
            'unexpected equation crop or size')
    num(scalar(m.get(102)),-size[1],size[1])
    require(meta.packed(5)==[draw.rid(11),draw.rid(10),m.rid(3)] and
            all(source.objects.get(draw.rid(k)) and source.objects[draw.rid(k)].kind==3097 and
                not source.body(draw.rid(k)).fields for k in (10,11)),
            'equation has a visible label or an unrecognized style dependency')
    require([m.rid(11)]==meta.packed(6) and source.body(1).rid(45)
            and source.body(1).rid(45) in source.objects[1].infos[0].packed(6),
            'unexpected equation data references')
    unique_catalog(source.body(2))
    require(data(source,source.body(1).rid(45),'EQKitEnvironment.plist',512000)==
            data(seed,seed.body(1).rid(45),'EQKitEnvironment.plist',512000),
            'equation environment differs from this Pages build')
    blob=data(source,m.rid(11),'equation.pdf',RENDER_LIMIT)
    rendering(blob,size)
    return m,blob


def bound(tx,bindings,spec):
    key=string(spec['asset'],limit=64)
    oid=num(spec['object'],1,2**63-1,integer=True)
    expected=string(spec['source'],limit=16384,multiline=True)
    require(key in bindings,'bind a Pages equation source with --asset')
    src=Path(bindings[key])
    require(src.suffix=='.pages','equation source must be a native Pages file')
    before=fingerprint(src)
    with control(SEED) as seed,Document(src) as source:
        m,blob=get(source,oid,expected,seed)
        require(before==fingerprint(src),'equation source changed')
        if tx.created and not hasattr(tx,'equation_style'):
            tx.equation_style=setup(tx,seed)
            tx.equation_pdfs={}
    tx.used_assets.add(key)
    return m,blob


def material(tx,bindings,spec):
    m,blob=bound(tx,bindings,spec)
    key=sha256(blob).digest()
    if key not in tx.equation_pdfs:
        require(len(tx.equation_pdfs)<100,'use at most 100 distinct equation renderings')
        tx.equation_pdfs[key]=publish(tx,'equation','pdf',blob)
    return m,tx.equation_pdfs[key]


def apply_native(base,m,aid):
    """Transfer only measured glyph style, dimensions, source, baseline and PDF."""
    base=base.put(11,ref(aid)).within((1,1),lambda g:g.put(2,m.get(4)))
    for n in (4,9,101,103):base=base.put(n,m.get(n))
    if base.get(100):base=base.put(100,m.get(103))
    return base.put(102,m.get(102),5)


def floating(drawings,spec,m,aid,box,owner=None):
    tx=drawings.tx
    proto=prototype(False)
    oid=tx.alloc()
    draw,refs=drawings.base(proto.body.sub(1),oid,box,spec,False,owner)
    draw=Message(b''.join(f.raw for f in sorted(draw.fields,key=lambda f:f.n)))
    base=proto.body.put(1,draw).put(3,ref(tx.equation_style))
    return tx.add(3005,apply_native(base,m,aid),[*refs,tx.equation_style],
                  oid=oid,proto=proto,data=[aid])


def fixed(drawings,spec):
    from .read import pair
    fields(spec,KEYS|{'kind','position','page','alt','locked'},KEYS|{'position','kind'})
    m,aid=material(drawings.tx,drawings.assets.bindings,spec)
    xy=pair_of(spec['position'],*drawings.canvas)
    box=box_of([*xy,*pair(m.sub(4))],drawings.canvas)
    return floating(drawings,spec,m,aid,box)


def insert(story,spec):
    from .read import pair,MARGINS
    from .wrapping import attachment
    fields(spec,KEYS|{'offset','wrap'},KEYS)
    require(hasattr(story,'drawing_context') and (story.kind==0 or
            (story.kind==3 and hasattr(story,'inline_owner') and not set(spec)&{'offset','wrap'})),
            'use a body paragraph or an inline equation in an independent text box')
    tx=story.tx
    drawings,area=story.drawing_context
    m,aid=material(tx,story.styles.assets.bindings,spec)
    w,h=pair(m.sub(4))
    if 'offset' in spec:
        root=tx.current(1).body
        require(not root.get(39) and drawings.next_wrap is None,'use a horizontal paragraph')
        x,y=pair_of(spec['offset'],*area)
        box_of([x,y,w,h],area)
        # A new anchor with no displacement has no resolved page coordinates yet.
        box=([scalar(root.get(MARGINS['left']))+x,scalar(root.get(MARGINS['top']))+y,w,h]
             if x or y else [0,0,w,h])
        drawings.next_wrap={'mode':'above-below',**fields(spec.get('wrap',{}),{'mode','fit','spacing'})}
        obj=floating(drawings,spec,m,aid,box,tx.root)
        drawings.anchored.append(obj)
        story.attach_field(attachment(tx,obj,x,y))
        return
    require('wrap' not in spec,'wrap only a floating equation')
    box_of([0,0,w,h],area)
    story.attach_field(inline_object(tx,m,aid,getattr(story,'inline_owner',tx.root)))


def inline_object(tx,m,aid,owner):
    proto=prototype(True)
    caption,title=[tx.add(3097,Message()) for _ in range(2)]
    draw=proto.body.sub(1).put(2,ref(owner)).put(10,ref(title)).put(11,ref(caption))
    base=proto.body.put(1,draw).put(3,ref(tx.equation_style))
    obj=tx.add(3005,apply_native(base,m,aid),[caption,title,tx.equation_style],proto=proto,data=[aid])
    link=source_records(SEED)[1732766]
    return tx.add(2003,link.body.put(1,ref(obj)),[obj],proto=link)

def release(editor,oid,aid):
    """Unlink exactly one equation. Keep the original rendering for any other owner."""
    tx=editor.tx
    row=editor.model['media'][aid]
    owners=[(part,v) for part,m in tx.parts.items() for v in map(Message,m.all(7)) if v.get(1)==aid]
    require(len(owners)==1 and owners[0][0]==1 and row['owners'].count(oid)==1 and
            sum(v['member']==row['member'] for v in editor.model['media'].values())==1,
            'unrecognized equation resource ownership')
    owner=owners[0][1]
    ids=owner.refs(2)
    require(sorted(ids)==sorted(row['owners']) and len(ids)==len(set(ids)) and
            all(tx.d.objects[v].kind==3005 and tx.d.body(v).rid(11)==aid and tx.d.body(v).get(103)
                for v in ids) and
            bytes(owner)==ref(aid)+b''.join(field(2,ref(k)+field(2,1)) for k in ids),
            'equation rendering has unsupported owners')
    links=[]
    for v in map(Message,tx.parts[1].all(7)):
        if v.get(1)!=aid:links.append(v)
        elif len(ids)>1:links.append(v.replace(2,[raw for raw in v.all(2) if Message(raw).get(1)!=oid]))
    tx.parts[1]=tx.parts[1].replace(7,links)
    if len(ids)==1:
        tx.meta=tx.meta.replace(4,[raw for raw in tx.meta.all(4) if Message(raw).get(1)!=aid])
        tx.omit.add(row['member'])


def check_existing(editor,obj):
    tx=editor.tx
    require(tx.d.location[obj['id']]==tx.document and set(obj['assets'])=={'image'},
            'use a simple equation in the main document')
    with control(SEED) as seed:
        return get(tx.d,obj['id'],obj['equation']['source'],seed)


def placement(tx,oid,inline):
    """Field 100 and its archive descriptor occur only on inline equations."""
    r=tx.current(oid)
    m=r.body
    info=r.infos[0]
    require(bool(m.get(100))!=inline and bool(m.sub(1,3).get(1)==0)==inline and
            info.all(4)==prototype(not inline).infos[0].all(4),'equation placement already changed')
    if inline:
        m=m.put(100,m.get(103)).within((1,1),lambda g:g.put(1,point(0,0)))
        m=Message(b''.join(f.raw for f in sorted(m.fields,key=lambda f:f.n)))
    else:m=m.replace(100,[])
    tx.changed[oid]=r.changed(m,info=info.replace(4,prototype(inline).infos[0].all(4)))


def change(editor,op):
    from .read import pair
    from .object_edit import recent
    from .wrapping import placement as convert,anchor_of
    keys={'op','object','from','to'}
    fields(op,keys|{'inline'},keys)
    tx=editor.tx
    recent(tx)
    oid=op['object']
    obj=editor.drawable(oid,('equation',))
    nested=None
    if obj['placement']!='fixed':
        if obj.get('parent')==tx.root:anchor_of(editor,obj)
        else:
            from .inline_place import check_anchor
            nested=check_anchor(editor,obj)
    old,prior=check_existing(editor,obj)
    guard=fields(op['from'],{'source','sha256'},{'source','sha256'})
    require(guard['source']==old.string(103) and guard['sha256']==sha256(prior).hexdigest(),
            'check original equation markup and rendering fingerprint')
    m,blob=bound(tx,editor.assets,fields(op['to'],KEYS,KEYS))
    require(blob!=prior,'replacement must include a fresh equation rendering')
    size=pair(m.sub(4))
    if 'inline' in op:
        require(op['inline'] is True and obj['placement']=='anchored',
                'convert an anchored rendering to inline with a verified donor')
        convert(editor,{'op':'placement','object':oid,'from':obj['wrap'],'to':'inline'})
    canvas=editor.model['document']['size']
    if obj['placement']=='fixed':
        box_of([*obj['box'][:2],*size],canvas)
    elif nested is not None:
        box_of([0,0,*size],nested)
    else:
        margins=editor.model['document']['margins']
        xy=[0,0] if op.get('inline') else obj['anchors'][0].get('displacement',[0,0])
        box_of([*xy,*size],[canvas[0]-margins['left']-margins['right'],
                           canvas[1]-margins['top']-margins['bottom']])
    aid=publish(tx,'equation','pdf',blob)
    release(editor,oid,old.rid(11))
    tx.update(oid,apply_native(tx.current(oid).body,m,aid),data=[aid])
    tx.data_owners[1][aid].append(oid)


def catalog(d):
    """Compact, explicitly requested local bindings for native equation reuse."""
    from .read import project
    from .wire import FormatError
    model=project(d,True)
    results=[]
    with control(SEED) as seed:
        for oid,obj in model['objects'].items():
            if obj['kind']!='equation':continue
            key=obj.get('assets',{}).get('image')
            row=dict(object=oid,placement=obj['placement'],box=obj.get('box'),
                     anchors=obj.get('anchors',[]),rendering=key,
                     sha256=model['media'].get(key,{}).get('sha256'),**obj['equation'])
            try:get(d,oid,row['source'],seed)
            except FormatError as exc:row.update(reusable=False,reason=str(exc))
            else:row.update(reusable=True)
            results.append(row)
    return dict(equations=results,environment=d.body(1).rid(45))


def equivalent(a,b,left,right,ops):
    """Allow only a newly allocated equation PDF with identical bytes and a single owner."""
    if len(ops)!=1 or ops[0].get('op')!='equation':return []
    oid=ops[0]['object']
    x=left['objects'].get(oid,{})
    y=right['objects'].get(oid,{})
    if not x.get('equation') or x.get('equation')!=y.get('equation'):return []
    want=x.get('assets',{}).get('image')
    found=y.get('assets',{}).get('image')
    if not want or not found or want in right['media'] or found in left['media']:return []
    u=left['media'].get(want,{})
    v=right['media'].get(found,{})
    if (u.get('owners')!=[oid] or not u.get('sha256') or u.get('member')!=f'Data/equation-{want}.pdf'
            or v!={**u,'id':found,'member':f'Data/equation-{found}.pdf'}):return []
    for d,aid in ((a,want),(b,found)):
        rows=[(c.get(1),r) for c in map(Message,d.body(2).all(3)) for r in c.all(7)
              if Message(r).get(1)==aid]
        if rows!=[(1,ref(aid)+field(2,ref(oid)+field(2,1)))]:return []
    with control(SEED) as seed:
        first,pdf=get(a,oid,x['equation']['source'],seed)
        second,other=get(b,oid,y['equation']['source'],seed)
        if pdf!=other or first.raw!=second.put(11,ref(want)).raw:return []
    y['assets']['image']=want
    right['media'][want]=right['media'].pop(found)|{'id':want,'member':u['member']}
    return [dict(object=oid,expected=want,actual=found,sha256=u['sha256'])]

def place(editor,op):
    """Replace one plain placeholder in the body or an independent text box."""
    from .edit import change_text,locate,active
    from .text import refs_for
    from .read import pair
    from .object_edit import recent
    keys={'op','storage','old','to'}
    fields(op,keys|{'at'},keys)
    tx=editor.tx
    recent(tx)
    require(not tx.d.body(1).get(39),'use a horizontal story for an inline equation')
    sid,story=editor.storage(op)
    require(op['storage']=='body' or sid!=tx.root,'specify body for main text')
    string(op['old'],limit=4096)
    start,end,_=locate(story,op['old'],op.get('at'))
    require(all(not active(story,n,start) for n in (8,11,15,18,28)) and
            all(not active(story,n,end-1) for n in (8,11,15,18,28)),
            'replace a plain placeholder without an active character style, link or drop cap')
    with control(SEED) as seed:
        tx.equation_style=setup(tx,seed)
        tx.equation_pdfs={}
    m,aid=material(tx,editor.assets,fields(op['to'],KEYS,KEYS))
    w,h=editor.model['document']['size']
    margins=editor.model['document']['margins']
    from .inline_place import area as box_area
    area=([w-margins['left']-margins['right'],h-margins['top']-margins['bottom']]
          if sid==tx.root else box_area(editor,sid))
    box_of([0,0,*pair(m.sub(4))],area)
    attachment=inline_object(tx,m,aid,sid)
    updated=change_text(story,op,attachment=attachment)
    tx.update(sid,updated,refs=refs_for(updated))
