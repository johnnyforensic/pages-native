# SPDX-License-Identifier: MPL-2.0
"""Bounded edits to Pages plot records, preserving identities, style sharing and data."""
from .charts import BY_CODE,KINDS,control,grid,read_data,check_geometry
from .graph import fresh_uuid
from .object_edit import recent,solid
from .read import frame_of
from .util import box_of,enum,fields,num,require
from .wire import Message,Record,field

SLICES={'pie','donut','3d-pie'}
POINTS={'scatter','interactive-scatter','bubble','interactive-bubble'}
BASIC=set(KINDS)-SLICES-POINTS


def known(r,q,kind):
    """Only a measured chart schema can change families or gain grid identities."""
    with control(kind) as d:
        proto,=d.of_kind(5021)
        example=proto.body.sub(10000)
        require([f.n for f in r.body.fields]==[1,10000] and
                len(r.payloads)==len(proto.payloads) and r.payloads[1:]==proto.payloads[1:] and
                r.header.all(2)[1:]==proto.header.all(2)[1:] and
                r.header.all(3)==proto.header.all(3) and
                r.infos[0].all(2)==proto.infos[0].all(2),
                'chart has unknown compatibility data')
        def constants(m):
            return b''.join(f.raw for f in m.fields if f.n not in (3,7,10,12,14,16,19,21,10021))
        require(constants(q)==constants(example) and
                all(len(q.all(k))==len(example.all(k)) for k in (3,7,10,12,14,16,19,21))
                and len(q.all(10021))<=1,'choose a chart with the tested style and orientation')
        if kind in BASIC:
            require(q.get(19)==example.get(19),'unexpected series overrides')


def convert(editor,r,q,op):
    """Use the destination type fallback only after checking the complete source fallback."""
    keys={'op','object','from','to'}
    fields(op,keys,keys)
    old=enum(op['from'],KINDS)
    new=enum(op['to'],KINDS)
    require(old!=new and q.get(1)==KINDS[old] and q.get(5)==1,
            'chart type or orientation differs, or type unchanged')
    known(r,q,old)
    with control(old) as donor:
        proto,=donor.of_kind(5021)
        for k in (10,12,14,16):
            for a,b in zip(q.refs(k),proto.body.sub(10000).refs(k),strict=True):
                require(editor.tx.current(a).payloads==donor.objects[b].payloads,
                        'convert charts with custom plot or axis settings in Pages')
    require(q.get(21)==0 and not q.get(10021),'return to the first dataset first')
    values=grid(read_data(q.sub(7)))
    check_geometry(old,values)
    check_geometry(new,values)
    compatible=(old in BASIC and new in BASIC or old in POINTS and new in POINTS or
                {old,new}=={'donut','3d-pie'})
    require(compatible,'convert slice or incompatible data families in Pages')
    with control(new) as d:
        proto,=d.of_kind(5021)
        other=proto.body.sub(10000)
        if old in SLICES|POINTS:
            require(q.sub(19).get(1)==other.sub(19).get(1) and
                    len(q.sub(19).all(2))==len(other.sub(19).all(2)),'unrecognized overrides')
            for v,w in zip(map(Message,q.sub(19).all(2)),map(Message,other.sub(19).all(2))):
                source=editor.tx.current(v.rid(2))
                target=d.objects[w.rid(2)]
                require(v.get(1)==w.get(1) and source.kind==target.kind and
                        source.payloads==target.payloads,'use Pages for custom series overrides')
        q=q.put(1,KINDS[new])
        body=r.body.put(10000,q)
        # Only the compatibility payload changes beyond the type code. A generic
        # update deliberately refuses to turn one multi-payload type into another.
        primary=r.infos[0].put(3,len(bytes(body))).put(2,proto.infos[0].get(2))
        info=r.header.replace(2,[primary,*proto.header.all(2)[1:]]).replace(3,proto.header.all(3))
        result=Record(info,(bytes(body),*proto.payloads[1:]))
        known(result,q,new)
        editor.tx.changed[r.oid]=result


def select(q,value):
    kind=BY_CODE.get(q.get(1),'')
    require(kind.startswith('interactive-') and q.get(5)==1,'expected interactive row data')
    current=q.get(10021,0)
    require(current==q.get(21) and len(q.all(21))==1 and len(q.all(10021))<=1,
            'unrecognized chart dataset state')
    count=len(q.sub(7).all(2))
    target=num(value,0,count-1,integer=True)
    q=q.put(21,target).replace(10021,[target] if target else [])
    return Message(b''.join(f.raw for f in sorted(q.fields,key=lambda f:f.n)))


def match_box(value,expected):
    require(isinstance(value,list) and len(value)==len(expected)==4 and
            all(abs(num(x,-100000,100000)-y)<.005 for x,y in zip(value,expected)),
            'current frame differs. Read the full point values before resizing')


def resize(editor,r,q,op):
    from .graphics import geometry
    keys={'op','object','from','to'}
    fields(op,keys,keys)
    obj=editor.model['objects'][r.oid]
    require(obj['placement']=='fixed' and obj.get('angle') in (None,0) and
            not any(k in obj for k in ('caption','title')),'choose an unrotated, unlabeled fixed chart')
    size=editor.model['document']['size']
    box=frame_of(r.body.sub(1))
    legend=q.sub(3)
    rel=frame_of(Message().put(1,legend))
    require(rel and [f.n for f in legend.fields]==[1,2] and
            all([f.n for f in legend.sub(k).fields]==[1,2] for k in (1,2)),
            'unrecognized legend geometry')
    if op['op']=='chart_frame':
        match_box(op['from'],box)
        dest=box_of(op['to'],size)
        require(dest[2]>=130 and dest[3]>=105 and dest[1]>=38 and list(dest)!=box,
                'leave room for labels and change the existing frame')
        if BY_CODE[q.get(1)] in SLICES|{'radar'}:
            require(abs(dest[2]-dest[3])<.01,'supply a square plot for pie, donut and radar')
        # Preserve the legend gap relative to the upper edge and its offset
        # from the horizontal center even when the plot height changes.
        rel[1]+=(box[3]-dest[3])/2
        box=dest
    else:
        match_box(op['from'],rel)
        require(isinstance(op['to'],list) and len(op['to'])==4,
                'supply legend left and top relative to plot center, width and height')
        dest=[num(v,-100000,100000) for v in op['to']]
        require(dest!=rel and dest[2]>=72 and dest[3]>=10,'make space for the legend')
        rel=dest
    x,y,w,h=box
    box_of([x+w/2+rel[0],y+h/2+rel[1],*rel[2:]],size)
    legend=geometry(legend,rel)
    m=r.body
    if op['op']=='chart_frame':
        m=m.within((1,1),lambda g:geometry(g,box))
    editor.tx.update(r.oid,m.put(10000,q.put(3,legend)))


def extend(editor,r,q,op):
    """Append categories or series without replacing any existing cells or IDs."""
    from .compare import uuid4
    keys={'op','object','type','from','to'}
    fields(op,keys,keys)
    kind=enum(op['type'],BASIC)
    require(q.get(1)==KINDS[kind] and q.get(5)==1 and q.get(21)==0 and not q.get(10021),
            'use an ordinary category chart on its first dataset')
    known(r,q,kind)
    data=q.sub(7)
    old=grid(op['from'])
    new=grid(op['to'])
    require(read_data(data)==old and len(data.all(4))==1 and
            all(f.n in (1,2,3,4) for f in data.fields),'unrecognized or stale chart grid')
    check_geometry(kind,new)
    rows,cols=(len(old[k]) for k in ('rows','columns'))
    require(new['rows'][:rows]==old['rows'] and new['columns'][:cols]==old['columns']
            and [row[:cols] for row in new['values'][:rows]]==old['values'] and new!=old,
            'append rows or columns without changing existing labels or cells')
    ids=data.sub(4)
    require(all(f.n in (1,2) for f in ids.fields),'unexpected chart identity extensions')
    seen=set()
    for n,k in ((1,'rows'),(2,'columns')):
        items=ids.all(n)
        require(len(items)==len(old[k]),'chart grid and identities disagree')
        for j,node in enumerate(map(Message,items)):
            uid=uuid4(node.string(1))
            require([x.n for x in node.fields]==[1,2] and node.get(2)==j and uid not in seen,
                    'unrecognized chart ID or index')
            seen.add(uid)
        items.extend(field(1,fresh_uuid())+field(2,j) for j in range(len(items),len(new[k])))
        ids=ids.replace(n,items)
    values=[]
    for i,line in enumerate(new['values']):
        old_row=Message(data.all(3)[i]) if i<rows else Message()
        cells=old_row.all(1)
        cells.extend(field(1,x,1) for x in line[len(cells):])
        values.append(old_row.replace(1,cells))
    changed=data.replace(1,new['rows']).replace(2,new['columns']).replace(3,values).put(4,ids)
    editor.tx.chart_growth[r.oid]=(rows,cols)
    editor.tx.update(r.oid,r.body.put(10000,q.put(7,changed)))


def palette(editor,op):
    from .charts import recolor
    keys={'op','from','to','scope'}
    fields(op,keys,keys)
    tx=editor.tx
    require(op['scope']=='document','the theme applies to all charts')
    before=fields(op['from'],set('123456'))
    after=fields(op['to'],set('123456'))
    require(before and before.keys()==after.keys() and before!=after,'supply matching series keys')
    ids=list(range(1731874,1731880))
    charts=tx.d.of_kind(5021)
    require(charts,'no active charts')
    for r in charts:
        editor.drawable(r.oid,('chart',))
        require(r.body.sub(10000).refs(17)==ids,'mixed chart themes')
    for key,c in before.items():
        idx=int(key)-1
        oid=ids[idx]
        style=tx.d.body(oid,5028)
        require(style.sub(1).string(2)==f'chart-0-series_{idx}','unexpected chart theme')
        solid(style.sub(10000,6,1),c)
        require(c!=after[key],'unchanged series color')
        tx.update(oid,recolor(style,after[key],strict=True))


def change(editor,op):
    recent(editor.tx)
    if op['op']=='chart_palette':
        palette(editor,op)
        return
    editor.drawable(op.get('object'),('chart',))
    r=editor.tx.current(op['object'])
    q=r.body.sub(10000)
    if op['op']=='chart_type':convert(editor,r,q,op)
    elif op['op']=='chart_extend':extend(editor,r,q,op)
    elif op['op']=='chart_dataset':
        keys={'op','object','from','to'}
        fields(op,keys,keys)
        require(num(op['from'],0,99,integer=True)==q.get(10021,0) and op['from']!=op['to'],
                'wrong dataset or no change')
        editor.tx.update(r.oid,r.body.put(10000,select(q,op['to'])))
    else:resize(editor,r,q,op)
