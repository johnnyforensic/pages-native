# SPDX-License-Identifier: MPL-2.0
"""Nondestructive masks and image adjustments measured in controls 117–134."""
from __future__ import annotations

from hashlib import sha256
from .wire import field, ref, Message, scalar, FormatError
from .drawing import point, read_path, encode_path, shape_commands
from .util import require, num, fields, enum, box_of

PRESETS=('rectangle','oval','rounded','triangle','right_triangle','arrow','double_arrow',
         'diamond','bubble','callout','star','polygon')
ADJUST=('exposure','saturation','contrast','highlights','shadows','sharpness','denoise','temperature','tint')
VERTICES={'triangle':[[.5,0],[1,1],[0,1]],'right_triangle':[[0,0],[0,1],[1,1]],
          'diamond':[[0,.5],[.5,1],[1,.5],[.5,0]]}


def adjustments(record):
    m=record.sub(14)
    out={key:scalar(m.get(i)) for i,key in enumerate(ADJUST,1) if m.get(i) is not None}
    unknown=sorted({f.n for f in m.fields}-{*range(1,10),13,14})
    if unknown:out['unmodeled_fields']=unknown
    out['parameters_sha256']=sha256(bytes(m)).hexdigest()
    return out


def preset(kind,w,h,spec):
    """Create a parametric or Bézier path source, preserving native handles."""
    opts={'star':{'points','inner'},'polygon':{'points'},'rounded':{'radius'}}
    opts.update(arrow={'handle'},double_arrow={'handle'},bubble={'tail','radius','tail_size'},
                callout={'tail','radius','tail_size'})
    require((spec.keys()-{'shape','box'})<=opts.get(kind,set()),'unexpected parameter for this preset')
    m=Message().put(1,0).put(2,0)
    if kind in ('star','arrow','double_arrow'):
        if kind=='star':
            t=100
            x=num(spec.get('points',5),3,15,integer=True)
            y=num(spec.get('inner',.382),.1,.9)
        else:
            t=1 if kind=='arrow' else 10
            handle=spec.get('handle',[.64 if t==1 else .4,.34])
            require(isinstance(handle,list) and len(handle)==2,'give the arrow handle as a pair of fractions')
            x=num(handle[0],.05,.95 if t==1 else .48)*w
            y=num(handle[1],.05,.48)
        return m.put(3,field(1,t)+field(2,point(x,y))+field(3,point(w,h)))
    if kind in ('rounded','polygon'):
        poly=kind=='polygon'
        v=(num(spec.get('points',5),3,12,integer=True) if poly else
           num(spec.get('radius',.15*min(w,h)),0,min(w,h)/2))
        return m.put(4,field(1,int(poly))+field(2,v,5)+field(3,point(w,h))+field(4,int(not poly)))
    if kind in ('bubble','callout'):
        bubble=kind=='bubble'
        if 'tail' in spec:
            anchor=spec['tail']
            require(isinstance(anchor,list) and len(anchor)==2,'use two relative tail coordinates')
            a,b=[num(v,-1,2) for v in anchor]
            require(not (0<=a<=1 and 0<=b<=1),'tail tip must leave the shape')
            anchor=point(a*w,b*h)
        else:anchor=point(w*.8/130,1.2*h) if bubble else point(-.2*w,.5*h)
        radius=num(spec.get('radius',min(w,h)*(.125 if bubble else .1)),0,min(w,h)/2)
        span=num(spec.get('tail_size',140 if bubble else 5),1,170 if bubble else 36)
        return m.put(6,field(1,point(w,h))+field(2,anchor)+field(3,radius,5)+
                     field(4,span,5)+field(5,int(bubble)))
    require(kind in ('rectangle','oval') or kind in VERTICES,'unknown shape preset')
    path=shape_commands('polygon' if kind in VERTICES else 'ellipse' if kind=='oval' else 'rectangle',
                        w,h,VERTICES.get(kind))
    return m.put(5,field(2,point(w,h))+field(3,encode_path(path)))


def path_info(source):
    """Identify preset-like geometry. Uncertain paths retain their control points."""
    p=read_path(source)
    if p:
        part=p['commands']
        name='path'
        w,h=p['natural_size']
        if w and h:
            if all(t[0] in (1,2,5) for t in part) and [t[0] for t in part[-2:]]==[5,1]:
                series=[[round(t[1]/w,4),round(t[2]/h,4)] for t in part[:-2] if len(t)==3]
                for k,pts in {**VERTICES,'rectangle':[[0,0],[1,0],[1,1],[0,1]]}.items():
                    if series==pts:name=k
            elif [t[0] for t in part]==[1,4,4,4,4,5,1]:
                from math import hypot
                pts=[part[0][1:]]+[t[-2:] for t in part[1:5]]
                if all(abs(hypot(x/w-.5,y/h-.5)-.5)<.0001 for x,y in pts):name='oval'
        return dict(shape=name,path=p)
    if source.get(3):
        g=source.sub(3)
        a=g.sub(2)
        kind={1:'arrow',10:'double_arrow',100:'star'}.get(g.get(1),'other')
        return dict(shape=kind,handle=[scalar(a.get(i)) for i in (1,2)])
    if source.get(4):
        g=source.sub(4)
        return dict(shape={0:'rounded',1:'polygon'}.get(g.get(1),'other'),parameter=scalar(g.get(2)))
    if source.get(6):
        g=source.sub(6)
        return dict(shape='bubble' if g.get(5) else 'callout',
                    tail=[scalar(g.sub(2).get(i)) for i in (1,2)],
                    radius=scalar(g.get(3)),tail_size=scalar(g.get(4)))
    return dict(shape='other')


def describe(d,oid,mid):
    from .read import frame_of
    r=d.objects.get(mid)
    if not r or r.kind!=3006:return {'shape':'unmodeled','parent_matches':False}
    m=r.body
    try:
        return dict(**path_info(m.sub(2)),box=frame_of(m.sub(1)),parent_matches=m.sub(1).rid(2)==oid,
                    angle=scalar(m.sub(1,1).get(4)),flags=m.sub(1,1).get(3),
                    sha256=sha256(bytes(m)).hexdigest())
    except (FormatError,TypeError,OverflowError,ValueError):
        return dict(shape='unmodeled',parent_matches=False,sha256=sha256(bytes(m)).hexdigest())


def compose(m,owner,size,spec):
    from .graphics import geometry
    fields(spec,{'box','shape','points','radius','inner'},{'box'})
    x,y,w,h=box_of(spec['box'],size)
    require(min(w,h)>=4,'mask must be at least 4 points across')
    kind=enum(spec.get('shape','rectangle'),PRESETS)
    if kind in ('bubble','callout'):
        require((y+1.2*h<=size[1]+.001 if kind=='bubble' else x-.2*w>=-.001),
                'leave room for the tail inside the image')
    draw=m.sub(1).put(2,ref(owner)).within((1,),lambda g:geometry(g,(x,y,w,h)))
    return m.put(1,draw).put(2,preset(kind,w,h,spec))


def add_mask(tx,owner,size,spec):
    from .graph import source_records
    proto=source_records('120-rectangle.pages')[1733302]
    return tx.add(3006,compose(proto.body,owner,size,spec),proto=proto)


def change(editor,op):
    """Change only a mask. Never flatten, discard or resample the original."""
    from .object_edit import recent
    from .read import frame_of
    keys={'op','object','from','to'}
    fields(op,keys,keys)
    tx=editor.tx
    recent(tx)
    oid=op['object']
    img=editor.drawable(oid,('image',),fixed=True)
    require(img.get('flags')==3 and not img.get('angle') and not img.get('title')
            and not img.get('caption') and img.get('wrap')=='none','use a simple unwrapped still image')
    r=tx.current(oid)
    draw=r.body.sub(1)
    size=frame_of(draw)[2:]
    mid=r.body.rid(5)
    require(not scalar(draw.sub(1).get(4)) and draw.sub(1).get(3)==3 and
            all(abs(a-scalar(r.body.sub(4).get(k)))<.01 for k,a in enumerate(size,1)),
            'mask needs untransformed, matching geometry')
    if not mid:
        require(op['from'] is None and op['to']!='reset','verify there is no existing mask')
        mid=add_mask(tx,oid,size,op['to'])
        tx.update(oid,r.body.put(5,ref(mid)),refs=[*r.infos[0].packed(5),mid])
        return
    require(mid in tx.d.objects,'specify a single mask operation')
    item=tx.current(mid)
    m=item.body
    require(item.kind==3006 and len(item.payloads)==1 and not item.infos[0].packed(5)
            and not item.infos[0].packed(6) and m.sub(1).rid(2)==oid
            and m.sub(1,1).get(3)==3 and not scalar(m.sub(1,1).get(4)) and not m.sub(1).get(5)
            and {f.n for f in m.fields}=={1,2} and {f.n for f in m.sub(2).fields}<={1,2,3,4,5,6}
            and sha256(bytes(m)).hexdigest()==op['from'],'unknown mask or stale mask hash')
    require([q.oid for q in tx.d.objects.values() if mid in q.infos[0].packed(5)]==[oid],
            'mask must have one owner')
    spec={'box':[0,0,*size]} if op['to']=='reset' else op['to']
    out=compose(m,oid,size,spec)
    require(bytes(out)!=bytes(m),'mask unchanged')
    tx.update(mid,out)

