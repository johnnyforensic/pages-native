# SPDX-License-Identifier: MPL-2.0
"""Cell-local, copy-on-write TST cell and TSWP paragraph overrides.

Never modify the named parent or another range sharing the old local entry.
The style IDs in a v5 tile are dictionary keys, not archive object numbers.
"""
from __future__ import annotations
from collections import Counter
from hashlib import sha256
from math import degrees
from .wire import Message,field,ref,scalar
from .util import require,num,enum,fields,flag,paint
from .cell_formats import rectangle,unpack,get_slot,put_slot,pack_cell
from .drawing import FONTS
from .graph import source_records
from . import effects

CHAR={'bold':1,'italic':2,'underline':11,'strike':12}
ALIGN=('left','right','center','justify','natural')
VERT=('top','middle','bottom')
SPACING={'space_before':21,'space_after':20}
CELL={'fill','wrap','vertical','inset'}
TEXT={'align','size','font','color',*CHAR,*SPACING}
OPTIONS=CELL|TEXT
STYLES={5:6004,6:2022}


def _rgb(v):
    if isinstance(v,str):return paint(v)
    require(isinstance(v,list) and len(v)==3,'use #RRGGBB or a measured RGB triple')
    m=paint('#000000')
    for i,x in enumerate(v,3):m=m.put(i,num(x,0,1),5)
    return m


def _describe_rgb(m):
    from .read import color
    c=color(m)
    require(c and 'hex' in c and c['alpha']==1,'unmodeled RGB value')
    if paint(c['hex']).raw==m.raw:return c['hex']
    require(_rgb(c['values']).raw==m.raw,'unknown color space')
    return c['values']


def _paint(v):
    if v is None:return Message()
    if not isinstance(v,dict):return Message(field(1,_rgb(v)))
    fields(v,{'type','angle','stops','advanced'},{'type','stops'})
    require(isinstance(v['stops'],list) and all(isinstance(t,dict) and 'color' in t for t in v['stops']),
            'choose gradient stops')
    # Use the same stop constraints as shape gradients. Preserve the measured
    # sRGB components of native presets that cannot be expressed in eight bits.
    base={k:x for k,x in v.items() if k!='advanced'}
    base['stops']=[dict(stop,color='#000000') for stop in v['stops']]
    g=effects.gradient(base).sub(2)
    if flag(v.get('advanced',False)):g=g.put(4,1)
    stops=[Message(t).put(1,_rgb(z['color'])) for t,z in zip(g.all(2),v['stops'],strict=True)]
    return Message(field(2,g.replace(2,stops)))


def _describe_fill(m):
    if not m.fields:return None
    if m.get(1):return _describe_rgb(m.sub(1))
    require(m.get(2),'unknown cell background')
    g=m.sub(2)
    rows=[]
    for t in map(Message,g.all(2)):
        stop=dict(position=scalar(t.get(2)),color=_describe_rgb(t.sub(1)))
        if scalar(t.get(3))!=.5:stop['midpoint']=scalar(t.get(3))
        rows.append(stop)
    theta=degrees(scalar(g.sub(5).get(2)))%360
    if abs(round(theta)-theta)<.00005:theta=round(theta)%360
    return dict(type=('linear','radial')[g.get(1)],angle=theta,stops=rows,advanced=bool(g.get(4)))


def style(spec,slot,parent,sheet,*,existing=False):
    fields(spec,OPTIONS)
    base=field(3,ref(parent))+field(4,1)+field(5,ref(sheet))
    props={}
    para={}
    if slot==5:
        if 'fill' in spec:props[1]=_paint(spec['fill'])
        if 'wrap' in spec:props[3]=int(flag(spec['wrap']))
        if 'vertical' in spec:props[8]=VERT.index(enum(spec['vertical'],VERT))
        if 'inset' in spec:
            points=num(spec['inset'],0,36)
            props[9]=b''.join(field(i,points,5) for i in range(1,5))
        count=len(props)
    else:
        for key,k in CHAR.items():
            if key in spec:props[k]=int(flag(spec[key]))
        if 'size' in spec:props[3]=num(spec['size'],4,144)
        if 'font' in spec:
            choice=spec['font']
            if isinstance(choice,dict):
                from .fonts import exact
                from .util import string
                fields(choice,{'postscript'},{'postscript'})
                props[5]=(string(choice['postscript'],limit=255) if existing else
                          exact(spec,cell=True)['postscript'])
            else:props[5]=FONTS[enum(choice,FONTS)][0]
        if 'color' in spec:
            x=_rgb(spec['color'])
            props[7]=x
            props[46]=field(1,x)
        if 'align' in spec:para[1]=ALIGN.index(enum(spec['align'],ALIGN))
        for key,k in SPACING.items():
            if key in spec:para[k]=num(spec[key],0,120)
        count=len(props)+len(para)-int(46 in props)
    if not count:return None
    first=b''.join(field(k,v,5 if slot==6 and k==3 else None) for k,v in sorted(props.items()))
    out=field(1,base)+field(10,count)+field(11,first)
    if slot==6:out+=field(12,b''.join(field(k,v,5 if k!=1 else 0) for k,v in sorted(para.items())))
    return Message(out)


def describe(r):
    require(r and r.kind in STYLES.values() and len(r.payloads)==1,'unfamiliar cell style')
    obj=r.body
    parent,sheet=obj.sub(1).rid(3),obj.sub(1).rid(5)
    require(parent and sheet,'missing cell style parent or sheet')
    m=obj.sub(11)
    spec={}
    if r.kind==6004:
        if m.get(1) is not None:spec['fill']=_describe_fill(m.sub(1))
        if m.get(3) is not None:spec['wrap']=bool(m.get(3))
        if m.get(8) is not None:spec['vertical']=VERT[m.get(8)]
        if m.get(9) is not None:spec['inset']=scalar(m.sub(9).get(1))
        slot=5
    else:
        for key,k in CHAR.items():
            if m.get(k) is not None:spec[key]=bool(m.get(k))
        if m.get(3) is not None:spec['size']=scalar(m.get(3))
        if m.get(5):
            name=m.string(5)
            spec['font']=next((k for k,v in FONTS.items() if v[0]==name),{'postscript':name})
        if m.get(7):spec['color']=_describe_rgb(m.sub(7))
        a=obj.sub(12)
        if a.get(1) is not None:spec['align']=ALIGN[a.get(1)]
        for key,k in SPACING.items():
            if a.get(k) is not None:spec[key]=scalar(a.get(k))
        slot=6
    check=style(spec,slot,parent,sheet,existing=True)
    require(check and check.raw==obj.raw,'unmodeled properties in cell override')
    return slot,parent,sheet,spec


def lookup(d,store):
    key=store.rid(5)
    if not key:return {}
    tab=d.body(key,6005)
    result={}
    for row in map(Message,tab.all(3)):
        oid=row.rid(4)
        r=d.objects.get(oid)
        try:result[row.get(1)]=describe(r)
        except (ValueError,TypeError,KeyError,IndexError,ArithmeticError):
            result[row.get(1)]=(None,None,None,{'unmodeled':True,'id':oid,
                'sha256':sha256(r.encode()).hexdigest() if r else None})
    return result


def origin(model,pos,slot):
    i,j=pos
    role=(1 if i<model.get(9,0) else 3 if i>=model.get(6)-model.get(11,0)
          else 2 if j<model.get(10,0) else 0)
    return model.rid((18 if slot==5 else 24)+role)


def read_item(raw,model,cache,pos,item):
    if len(raw)<12 or raw[0]!=5 or not raw[8]&96:return
    try:
        parts=unpack(raw)
        for bit in sorted(parts.keys()&STYLES.keys()):
            k=get_slot(parts,bit)
            slot,parent,sheet,spec=cache[k]
            if slot==bit and parent==origin(model,pos,bit):item.setdefault('cell_style',{}).update(spec)
            else:item.setdefault('unmodeled_styles',{})[str(bit)]={'key':k,'parent':parent,'properties':spec}
    except (ValueError,TypeError,KeyError,IndexError):
        item['unmodeled_styles']={'sha256':sha256(raw).hexdigest()}


def actual_usage(g):
    return Counter(get_slot(p,k) for p in g.parts.values() for k in STYLES if k in p)


def inspect_grid(g):
    from .cell_edit import sole_owner
    tx=g.tx
    tid=g.store.rid(5)
    usage=actual_usage(g)
    if not tid and not usage:return {}
    sole_owner(tx.d,tid,g.mid)
    catalog=tx.current(tid)
    m=catalog.body
    require(catalog.kind==6005 and len(catalog.payloads)==1 and m.get(1)==4 and
            all(f.n in (1,2,3) for f in m.fields) and len(m.all(2))==1 and
            1<=m.get(2)<2**30,'unsupported cell style list')
    records={}
    for row in map(Message,m.all(3)):
        k=row.get(1)
        oid=row.rid(4)
        require(k not in records and 0<k<m.get(2) and usage[k]==row.get(2)>0 and
                row.raw==ref(k)+field(2,usage[k])+field(4,ref(oid)),'shared cell style counts differ')
        r=tx.current(oid)
        slot,parent,sheet,spec=describe(r)
        require(sheet==tx.sheet and r.infos[0].packed(5)==[parent] and not r.infos[0].packed(6),
                'unfamiliar style owner or references')
        records[k]=(slot,parent,spec,oid)
    require(records.keys()==usage.keys() and sorted(catalog.infos[0].packed(5))==
            sorted(set(v[3] for v in records.values())),'style lookup or references changed')
    for pos,p in g.parts.items():
        for bit in p.keys()&STYLES.keys():
            slot,parent,_,_=records[get_slot(p,bit)]
            require(bit==slot and parent==origin(g.model,pos,slot),'cell style points to the wrong parent')
    return records


def _prototype(bit,props):
    if bit==5:return source_records('488-grid-tint.pages')[1740587]
    if props.sub(11).get(7):return source_records('488-grid-tint.pages')[1739951]
    return source_records('466-grid-size.pages')[1737724]


def assign(tx,oid,items):
    from .grid_edit import Grid
    g=Grid(tx,oid,styles=True,rules=True)
    key=g.store.rid(5)
    catalog=tx.current(key).body
    next_key=catalog.get(2)
    mapping={k:rec[3] for k,rec in g.styles.items()}
    existing={(tx.current(v).kind,tx.current(v).payloads[0]):k for k,v in mapping.items()}
    changed=set()
    for region,prior,spec in items:
        fields(spec,OPTIONS)
        if prior is not None:fields(prior,OPTIONS)
        for pos in rectangle(region,g.shape):
            _,p=g.select(pos)
            require(pos not in changed,'overlapping cell style requests')
            changed.add(pos)
            for bit,kind in STYLES.items():
                parent=origin(g.model,pos,bit)
                require(parent and tx.current(parent) and tx.current(parent).kind==kind,
                        'missing parent for this region')
                old=get_slot(p,bit) if bit in p else None
                if prior is not None:
                    expected=style(prior,bit,parent,tx.sheet,existing=True)
                    require((expected.raw if expected else None)==
                            (tx.current(mapping[old]).payloads[0] if old is not None else None),
                            'old cell style differs from the supplied overrides')
                raw=style(spec,bit,parent,tx.sheet)
                if not raw:
                    p.pop(bit,None)
                    continue
                identity=kind,raw.raw
                if identity not in existing:
                    require(next_key<2**30,'too many style entries')
                    new=tx.add_style(kind,raw,[parent],proto=_prototype(bit,raw),parent=parent)
                    existing[identity]=next_key
                    mapping[next_key]=new
                    next_key+=1
                put_slot(p,bit,existing[identity])
    usage=actual_usage(g)
    rows=[ref(k)+field(2,usage[k])+field(4,ref(mapping[k])) for k in sorted(usage)]
    tx.update(key,catalog.put(2,next_key).replace(3,rows),refs=[mapping[k] for k in sorted(usage)])
    g.save()
    Grid(tx,oid,styles=True,rules=True)


def install(tx,oid,spec):
    require(isinstance(spec,dict) and 1<=len(spec)<=300 and all(v for v in spec.values()),
            'provide cell style ranges with nonempty overrides')
    assign(tx,oid,[(region,None,props) for region,props in spec.items()])


def change(editor,op):
    required={'op','object','range','from','to'}
    fields(op,required,required)
    fields(op['from'],OPTIONS)
    editor.drawable(op['object'],('table',))
    assign(editor.tx,op['object'],[(op['range'],op['from'],op['to'])])
