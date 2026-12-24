# SPDX-License-Identifier: MPL-2.0
"""Measured standalone line styles, controls 937–960.

Chart series share tip paths with native lines. Direction comes from the order
of path points. An explicit reset stores a small 'none' object, not a deletion.
"""
from __future__ import annotations
from . import line_ends
from . import effects
from .wire import field,ref,Message
from .util import fields,require,num,enum
from .paths import OPEN

CLEAR=field(1,b'')+field(2,0)+field(5,'none')
ENDS={'start':7,'end':6}
PARTS={'start','end','width','pattern','color'}


def tip(raw):
    return 'none' if raw==CLEAR else line_ends.describe(raw)


def value(name):
    if enum(name,('none',*line_ends.NAMES))=='none':return CLEAR
    return line_ends.geometry(name)


def apply_endpoints(props,spec):
    fields(spec,ENDS)
    for side,n in ENDS.items():
        if side in spec:props=props.put(n,value(spec[side]))
    return props


def edge_check(box,canvas,style):
    width=num(style['width'],.1,36)
    x,y,w,h=box
    margin=min(x,y,canvas[0]-x-w,canvas[1]-y-h)
    require(margin>=width/2,'allow room for the stroke on the page')
    tips=sum(style.get(key,'none')!='none' for key in ENDS)
    if tips:
        # The largest normalized tip extends six units plus stroke and cap.
        require(margin>=7*width and (w*w+h*h)**.5>=tips*6*width,
                'leave room for native tips or verify the tighter placement in Pages')
    if style.get('pattern') in effects.BRUSHES:
        require(margin>=2*width,'inspect the textured stroke near the page edge in Pages')


def inspect(d,sid):
    """Resolve current properties through sparse overrides without changing them."""
    seen=set()
    values={}
    while sid:
        require(sid not in seen and len(seen)<32,'unexpected line style chain')
        seen.add(sid)
        style=d.body(sid,2025)
        own=style.sub(1,11)
        for n in (2,6,7):
            if own.get(n) is not None:values.setdefault(n,own.get(n))
        sid=style.sub(1,1).rid(3)
    raw=values.get(2)
    require(raw,'a stroke is needed')
    stroke=effects.describe(Message(field(2,raw))).get('stroke',{})
    return dict(start=tip(values.get(7)),end=tip(values.get(6)),pattern=stroke.get('pattern'),
                width=stroke.get('width'),color=(stroke.get('color') or {}).get('hex'))


def override(parent,sheet,attrs):
    n=len(attrs.fields)
    h=field(3,ref(parent))+field(4,1)+field(5,ref(sheet))
    body=field(1,h)+field(10,n)+field(11,attrs)
    return Message(field(1,body)+field(10,n)+field(11,b''))


def family(tx,oid):
    s=tx.current(oid)
    require(s and s.kind==2025 and len(s.payloads)==1 and not s.infos[0].packed(6),
            'use a simple measured drawing style')
    parent=s.body.sub(1,1).rid(3)
    if not parent:return s,Message()
    attrs=s.body.sub(1,11)
    numbers=[x.n for x in attrs.fields]
    require(numbers==sorted(set(numbers)) and set(numbers)<={2,6,7}
            and s.body.raw==override(parent,tx.sheet,attrs).raw and s.infos[0].packed(5)==[parent],
            'unsupported inherited line properties')
    return tx.current(parent),attrs


def editable(tx,obj):
    """A line is a shape with a simple open path, never an attachment or connection line."""
    from .paths import _known_source
    from .text import plain
    r=tx.current(obj['id'])
    require(r.kind==2011 and [f.n for f in r.body.fields]==[1,2,4,6] and r.body.get(6)==0
            and r.body.rid(2)==r.body.rid(4) and not plain(tx.current(r.body.rid(2)).body),
            'use a simple open line without extra content')
    _known_source(r.body.sub(1,3),obj['box'][2:])
    return checked_style(tx,obj)


def checked_style(tx,obj):
    r=tx.current(obj['id'])
    old=obj.get('line_style')
    require(old and 'other' not in old.values() and old['pattern'] in effects.STROKES,
            'preserve unrecognized tips or stroke')
    sid=r.body.sub(1).rid(2)
    parent,attrs=family(tx,sid)
    h=parent.body.sub(1,1)
    require(parent.kind==2025 and len(parent.payloads)==1 and not h.rid(3) and h.string(2)
            and h.rid(5)==tx.sheet and not parent.infos[0].packed(6),'use an independent base stroke style')
    base=parent.body.sub(1,11)
    require(not base.get(1) and not base.sub(4).get(6),'use an open stroke without fill or shadow')
    effective=attrs.get(2,base.get(2))
    source={k:old[k] for k in ('pattern','width','color')}
    require(effects.stroke(source).raw==effective,'preserve unknown stroke properties')
    return r,sid,parent,attrs,base,source


def change(editor,op):
    from .object_edit import recent
    tx=editor.tx
    recent(tx)
    keys={'op','object','from','to'}
    fields(op,keys,keys)
    oid=op['object']
    obj=editor.drawable(oid,('shape','connector'),fixed=True)
    connection=obj['kind']=='connector'
    require((connection or obj.get('geometry_kind') in OPEN) and obj.get('wrap')=='none' and
            obj['flags']==3 and not obj.get('angle') and not obj.get('title') and
            not obj.get('caption') and obj.get('line_style'),'select an untransformed, unlabelled fixed line')
    old=obj['line_style']
    before=fields(op['from'],PARTS)
    after=fields(op['to'],PARTS)
    require(after and before.keys()==after.keys() and all(old[k]==v and type(v)!=bool for k,v in before.items()),
            'verify the old values for every line property')
    target=dict(old,**after)
    if connection:
        from .connections import editable as live,spacing
        centers,sep=live(tx,obj)
        spacing(sep,[obj['connection'][k] for k in ('start_gap','end_gap')],target)
        r,sid,parent,attrs,base,source=checked_style(tx,obj)
    else:
        r,sid,parent,attrs,base,source=editable(tx,obj)
        edge_check(obj['box'],editor.model['document']['size'],target)
    if after.keys()&source.keys():
        raw=effects.stroke({k:target[k] for k in source}).raw
        attrs=attrs.replace(2,[] if raw==base.get(2) else [raw])
    for side,n in ENDS.items():
        if side in after and before[side]!=after[side]:
            raw=value(after[side])
            attrs=attrs.replace(n,[] if raw==base.get(n) else [raw])
    attrs=Message(b''.join(f.raw for f in sorted(attrs.fields,key=lambda f:f.n)))
    if attrs.fields:
        out=override(parent.oid,tx.sheet,attrs)
        require(tx.current(sid).body.raw!=out.raw,'line appearance unchanged')
        new=tx.add_style(2025,out,[parent.oid],proto=parent,parent=parent.oid)
    else:
        new=parent.oid
        require(new!=sid,'line appearance unchanged')
    refs=r.infos[0].packed(5)
    require(refs.count(sid)==1 and new not in refs,'ambiguous line style reference')
    tx.update(oid,r.body.within((1,),lambda x:x.put(2,ref(new))),
              refs=[new if i==sid else i for i in refs])


def equivalent(a,b,one,two,ops):
    """Only reassign a local style when every payload and the sole use match."""
    verified=[]
    for op in ops:
        if op.get('op')!='line_style':continue
        oid=op['object']
        left=one['objects'][oid]
        right=two['objects'].get(oid,{})
        i=left['style_id']
        j=right.get('style_id')
        if not j or i==j:continue
        r=a.objects[i]
        s=b.objects[j]
        def uses(model,sid):
            return [k for k,v in model['objects'].items() if v.get('style_id')==sid]
        require(r.kind==s.kind==2025 and r.body.sub(1,1).get(4)==1 and
                r.header.put(1,j).raw==s.header.raw and r.payloads==s.payloads and
                left['line_style']==right.get('line_style') and
                i not in two['styles'] and j not in one['styles'] and
                uses(one,i)==uses(two,j)==[oid],'active line override differs')
        right['style_id']=i
        row=two['styles'].pop(j)
        two['styles'][i]=dict(row,id=i)
        verified.append(dict(object=oid,expected=i,actual=j,kind=2025,exact=True))
    return verified
