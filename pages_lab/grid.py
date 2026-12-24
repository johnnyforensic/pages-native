# SPDX-License-Identifier: MPL-2.0
"""Native table axes, body ranges, shared labels and calculation registries.

Built from single-feature controls 02 to 04, 43 to 45, 572 to 587.
Only canonical table families may rewrite their shared registries.
"""
from __future__ import annotations
from collections import defaultdict
from unicodedata import normalize
from uuid import UUID, uuid5

from .wire import Message, field, ref
from .util import require

LIMIT=(30,10)
AXES=1734872
REGION=1734833
EXTENTS=1736318
LABELS=1737558
LOOKUP=1732642
CELLS=1732724
DEPENDENCIES=1736319
BUCKET=1736333


def pair(raw):
    m=Message(raw)
    return m.get(2),m.get(1)


def axis(m,n):
    """Physical UUID storage is sorted by high then low word, independent of display order."""
    values=m.all(n)
    order=m.packed(n+1)
    inverse=m.packed(n+2)
    size=len(values)
    require(0<size<=max(LIMIT) and sorted(order)==sorted(inverse)==list(range(size))
            and all(order[j]==i for i,j in enumerate(inverse))
            and sorted(values,key=pair)==values and len(set(values))==size,
            'unsupported row or column identity index')
    return [values[j] for j in inverse]


def resize_axis(m,n,size,namespace):
    values=axis(m,n)[:size]
    for j in range(len(values),size):
        # This private table namespace is part of the pinned layout. The
        # extension is deterministic, just like the identities in the seed.
        u=uuid5(namespace,f'axis-{n}-{j}').int
        values.append(field(1,u&((1<<64)-1))+field(2,u>>64))
    order=sorted(range(size),key=lambda i:pair(values[i]))
    inverse=[order.index(i) for i in range(size)]
    result=m.replace(n,[values[i] for i in order]).replace(n+1,order).replace(n+2,inverse)
    require(axis(result,n)==values,'failed table axis round trip')
    return result


BANDS=('header_rows','header_columns','footer_rows','repeat_headers')
SEEDS=('580-populated-headerless.pages','03-values.pages','581-two-grids.pages',
       '582-three-grids.pages','583-four-grids.pages','584-five-grids.pages',
       '585-six-grids.pages','586-seven-grids.pages','587-eight-grids.pages')


def seed(tables):
    require(1<=len(tables)<len(SEEDS),'use one to eight flow tables')
    listed=any(t.get('header_rows',1) or t.get('header_columns',1) for t in tables)
    require(all('caption' not in t or t.get('header_rows',1) or t.get('header_columns',1) for t in tables),'use Pages for a native caption on a headerless table')
    if len(tables)==1 and listed and 'caption' in tables[0]:return '04-caption.pages'
    require(listed or len(tables)==1,'use Pages for multiple tables with no header cells anywhere')
    return SEEDS[len(tables) if listed else 0]


def settings(spec,nr,nc):
    from .util import num,flag
    hr=num(spec.get('header_rows',1),0,min(nr-1,5),integer=True)
    hc=num(spec.get('header_columns',1),0,min(nc-1,5),integer=True)
    fr=num(spec.get('footer_rows',0),0,min(nr-hr-1,5),integer=True)
    repeat=flag(spec.get('repeat_headers',True))
    return hr,hc,fr,repeat


def header_keys(grid,header_columns,header_rows=1):
    for i,row in enumerate(grid):
        for j in range(len(row) if i<header_rows else header_columns):
            yield i,j,row[j]


def members(axes,hr,hc):
    return sorted(axis(axes,4)[:hr],key=pair),sorted(axis(axes,1)[:hc],key=pair)


def index_all(entries):
    """The cross-table 6365 registry groups a label by table, column and row UUID."""
    targets=defaultdict(lambda:defaultdict(lambda:defaultdict(list)))
    for axes,link,grid,hc,hr in entries:
        cols,rows=axis(axes,1),axis(axes,4)
        require((len(grid),len(grid[0]))==(len(rows),len(cols)),'table axis sizes disagree')
        require((link.all(5),link.all(6))==members(axes,hr,hc),'header identity mismatch')
        for i,j,text in header_keys(grid,hc,hr):
            if text is None:continue
            require(type(text) is str and text and text.strip()==text,'table headers need trimmed text')
            key=normalize('NFC',text.lower())
            targets[key][link.get(1)][cols[j]].append(rows[i])
    if not targets:return None
    ids={key:i+2 for i,key in enumerate(targets)}
    rows=[]
    for key,tables in sorted(targets.items()):
        owners=[]
        for name,columns in sorted(tables.items(),key=lambda entry:pair(entry[0])):
            positions=[]
            for col,row_list in sorted(columns.items(),key=lambda entry:pair(entry[0])):
                row_data=b''.join(field(2,row) for row in sorted(row_list,key=pair))
                positions.append(field(1,field(1,col)+row_data))
            owners.append(field(1,field(1,name)+field(2,b''.join(positions))))
        rows.append(field(1,key)+field(2,field(2,ids[key])+field(3,1))+field(3,b''.join(owners)))
    return Message().put(1,min(targets)).put(2,max(targets)).replace(3,rows)


def index_body(axes,link,grid,header_columns=1,header_rows=1):
    result=index_all([(axes,link,grid,header_columns,header_rows)])
    require(result is not None,'use a separate headerless control for an empty label registry')
    return result


def coordinates(rows,cols,hc,hr=1):
    return ([(row,col) for row in range(hr) for col in range(hc,cols)]+
            [(row,col) for row in range(hr,rows) for col in range(hc)])


def slots(d):
    """Only use positively identified table owners in the synthetic Blank family."""
    by_table={r.body.rid(11):r for r in d.of_kind(4008) if r.body.rid(11)}
    attachments={r.body.rid(1):r.oid for r in d.of_kind(2003)}
    items=sorted(d.of_kind(6000),key=lambda r:r.oid)
    require(0<len(items)==len(by_table)==len(d.of_kind(6001))<=8,'unsupported grid family')
    result=[]
    from .table_style import normalized_name
    names=set()
    for r in items:
        model=r.body.rid(2)
        m=d.body(model,6001)
        root=by_table.get(r.oid)
        ns=UUID(m.string(1)).bytes
        name=normalized_name(m.string(8))
        require(name not in names and root and root.body.get(3)==1 and r.oid in attachments and
                root.body.get(1)==field(1,int.from_bytes(ns[:8],'little'))+field(2,int.from_bytes(ns[8:],'little')),
                'table name, namespace or attachment changed')
        names.add(name)
        result.append((r.oid,model,root.oid,attachments[r.oid]))
    return result


def set_bounds(root,nr,nc,hr,hc,fr):
    for n in (7,8):
        for k in (2,3):
            values=(0,0,nc-1,nr-1) if k==2 else (hc,hr,nc-1,nr-1-fr)
            bounds=root.sub(n,k)
            for idx,v in enumerate(values,1):bounds=bounds.put(idx,v)
            root=root.within((n,),lambda x:x.put(k,bounds))
    return root


def set_bands(model,hr,hc,fr,repeat):
    for n,value in ((9,hr),(10,hc),(11,fr),(29,int(repeat))):
        model=model.replace(n,[value] if value else [])
    return model.replace(13,[0] if hc else [])


def register(tx,slot,model,grid,bands):
    """Stage one grid's axes and ranges. Commit the shared registries once, after all grids."""
    require(tx.created,'grid resize is for new documents only')
    _,mid,extent,_=slot
    nr,nc=len(grid),len(grid[0])
    hr,hc,fr,repeat=bands
    ns=UUID(model.string(1))
    aid,rid=model.rid(46),model.rid(49)
    axes=tx.d.body(aid,6267)
    axes=resize_axis(resize_axis(axes,1,nc,ns),4,nr,ns)
    tx.update(aid,axes)
    tx.update(rid,tx.d.body(rid,6305).put(2,nc).put(3,nr))
    tx.update(extent,set_bounds(tx.d.body(extent,4008),nr,nc,hr,hc,fr))
    tx.table_specs.append((mid,extent,grid,hr,hc))
    return set_bands(model,hr,hc,fr,repeat).put(6,nr).put(7,nc).replace(52,[])


def header_references(labels,nr,nc,header_columns,header_rows=1,*,start=0,root=None):
    proto=Message(labels.all(3)[0])
    table_id=5
    if root is not None:
        uuid=root.sub(1)
        words=[v for n in (1,2) for v in (uuid.get(n)&0xffffffff,uuid.get(n)>>32)]
        name=b''.join(field(j,v) for j,v in enumerate(words,2))
        proto=proto.within((1,1,28),lambda x:x.put(1,name))
        table_id=root.get(2)
    links=[]
    nodes=[]
    for sequence,(row,column) in enumerate(coordinates(nr,nc,header_columns,header_rows),start):
        cell=proto.within((1,1,26),lambda x:x.put(1,2*column))
        cell=cell.within((1,1,27),lambda x:x.put(1,2*row))
        links.append(cell.put(2,sequence))
        nodes.append(ref(sequence)+field(2,0)+field(6,field(3,row)+field(4,column)+field(5,table_id)))
    return links,nodes


def shared(d,plans,get):
    """Reconstruct all labels and the header dependencies from current logical cells."""
    from .graph import source_records
    # The same pinned primitive encodes every table UUID with four little-endian words.
    proto=source_records('03-values.pages')[CELLS].body
    lookup=d.body(LOOKUP,6366)
    current={x.get(1):x for x in map(Message,lookup.all(3))}
    require(len(current)==len(plans)==len(lookup.all(3)),'unexpected header lookup owner count')
    entries=[]
    links=[]
    nodes=[]
    for mid,eid,grid,hr,hc in plans:
        axes=get(get(mid).body.rid(46)).body
        root=get(eid).body
        name=root.get(1)
        require(name in current,'missing table in header index')
        rows,cols=members(axes,hr,hc)
        link=current[name].replace(5,rows).replace(6,cols)
        current[name]=link
        entries.append((axes,link,grid,hc,hr))
        a,b=header_references(proto,len(grid),len(grid[0]),hc,hr,start=len(links),root=root)
        links.extend(a)
        nodes.extend(b)
    return lookup.replace(3,current.values()),index_all(entries),links,nodes


def write_references(tx,links,nodes):
    """4009 partitions the sequence on 32-entry boundaries, including across grids."""
    from .cell_edit import sole_owner
    d=tx.d
    dep=d.objects[DEPENDENCIES]
    buckets=dep.body.sub(13).refs(1)
    require(len(links)==len(nodes)>0 and buckets and buckets[0]==BUCKET
            and dep.infos[0].packed(5)==buckets and dep.body.sub(13).raw==b''.join(field(1,ref(i)) for i in buckets),
            'nonstandard header dependency map')
    n=(len(nodes)+31)//32
    proto=d.objects[BUCKET]
    for i,oid in enumerate(buckets):
        sole_owner(d,oid,DEPENDENCIES)
        m=d.body(oid,4009)
        require(m.replace(4,[]).raw==proto.body.replace(4,[]).put(2,i*32).raw
                and not d.objects[oid].infos[0].packed(5) and not d.objects[oid].infos[0].packed(6)
                and d.location[oid]==d.location[DEPENDENCIES] and len(d.objects[oid].payloads)==1,
                'nonstandard header bucket')
        if i>=n:
            require(not any(Message(k).get(1)==oid for c in tx.parts.values() for k in c.all(11))
                    and not any(Message(k).get(2)==oid for c in tx.parts.values() for k in c.all(6)),
                    'bucket referenced from elsewhere')
            tx.consumed.add(oid)
    buckets=buckets[:n]
    for i in range(n):
        part=nodes[32*i:32*i+32]
        if i>=len(buckets):
            oid=tx.add(4009,proto.body.put(2,32*i).replace(4,part),component=DEPENDENCIES,proto=proto)
            buckets.append(oid)
        else:
            oid=buckets[i]
            tx.update(oid,d.body(oid).replace(4,part))
    tx.update(CELLS,d.body(CELLS,4004).replace(3,links))
    body=dep.body.within((4,),lambda x:x.replace(1,nodes)).within((13,),lambda x:x.replace(1,map(ref,buckets)))
    tx.update(DEPENDENCIES,body,refs=buckets)


def commit(tx,plans):
    lookup,labels,links,nodes=shared(tx.d,plans,tx.current)
    tx.update(LOOKUP,lookup)
    if labels is None:
        require(not nodes and not lookup.all(4) and not tx.d.of_kind(6365),'missing text labels')
        return
    require(lookup.refs(4)==[LABELS],'wrong label registry')
    tx.update(LABELS,labels)
    write_references(tx,links,nodes)


def scalar_grid(table):
    nr,nc=table['rows'],table['columns']
    require(2<=nr<=LIMIT[0] and 2<=nc<=LIMIT[1] and 'cells' in table,'unsupported table dimensions')
    grid=[[None]*nc for _ in range(nr)]
    for cell in table['cells']:
        require('value' in cell,'unmodeled table value')
        grid[cell['row']-1][cell['column']-1]=cell['value']
    return grid


def reindex(tx,mid,grid):
    """Rebuild only from a validated registry, keeping every other table's labels."""
    from .read import table
    plans=[]
    for _,model,eid,_ in slots(tx.d):
        m=tx.current(model).body
        values=grid if model==mid else scalar_grid(table(tx.d,model))
        plans.append((model,eid,values,m.get(9,0),m.get(10,0)))
    commit(tx,plans)


def validate_index(d,table):
    from .read import table as read_table
    group=slots(d)
    require(table['model_id'] in [slot[1] for slot in group],'unexpected grid identity')
    plans=[]
    for _,mid,eid,_ in group:
        t=table if table['model_id']==mid else read_table(d,mid)
        grid=scalar_grid(t)
        nr,nc=len(grid),len(grid[0])
        hr,hc,fr,repeat=settings(t,nr,nc)
        plans.append((mid,eid,grid,hr,hc))
        model=d.body(mid,6001)
        require(not model.get(52) and model.raw==set_bands(model,hr,hc,fr,repeat).raw,
                'unexpected table import cache or header roles')
        root=d.body(eid,4008)
        require(root.raw==set_bounds(root,nr,nc,hr,hc,fr).raw,'inconsistent table ranges')
        region=d.body(model.rid(49),6305)
        require((region.get(2),region.get(3))==(nc,nr),'invalid table extent')
        store=model.sub(4)
        for oid,items in [(store.sub(1).rid(2),grid),(store.rid(2),zip(*grid))]:
            rows=d.body(oid,6006).all(2)
            want=[sum(v is not None for v in row) for row in items]
            require([(r.get(1),r.get(4))for r in map(Message,rows)]==list(enumerate(want)),
                    'header bucket counts disagree')
    lookup,labels,links,nodes=shared(d,plans,d.objects.get)
    require(lookup.raw==d.body(LOOKUP).raw,'header identity mismatch')
    if labels is None:
        require(not nodes and not lookup.refs(4) and not d.of_kind(6365) and not
                any(r.body.sub(4).all(1) for r in d.of_kind(4008) if r.body.get(3)==7),
                'unknown headerless table index')
        return
    require(lookup.refs(4)==[LABELS] and labels.raw==d.body(LABELS,6365).raw,
            'header lookup differs from table content')
    require(list(map(bytes,links))==d.body(CELLS,4004).all(3),'incorrect table header references')
    dep=d.body(DEPENDENCIES,4008)
    buckets=dep.sub(13).refs(1)
    require(dep.sub(4).all(1)==nodes and len(buckets)==(len(nodes)+31)//32 and
            d.objects[DEPENDENCIES].infos[0].packed(5)==buckets and buckets[0]==BUCKET,
            'incomplete table header dependencies')
    for i,oid in enumerate(buckets):
        m=d.body(oid,4009)
        require((m.get(1),m.get(2),m.get(3))==(3,i*32,0) and m.all(4)==nodes[i*32:i*32+32],
                'incorrect dependency partition')


def engine_totals(d,current=None):
    """Engine 2.5 counts the active calculation nodes across all referenced 4008 registries."""
    engines=d.of_kind(4000)
    require(len(engines)==1,'use a single calculation engine')
    get=current or d.objects.get
    engine=get(engines[0].oid)
    registry=engine.body.sub(2)
    keys=registry.refs(6)
    require(len(registry.all(5))==1 and len(engine.body.all(2))==1 and len(keys)==len(set(keys))
            and set(keys)=={r.oid for r in d.of_kind(4008)}
            and all(item==ref(k) for k,item in zip(keys,registry.all(6))),'unfamiliar calculation registry')
    count=sum(len(get(k).body.sub(4).all(1)) for k in keys)
    return dict(engine=engine.oid,stored=registry.get(5),computed=count)


def refresh_count(tx):
    """Only called for canonical table operations, before the write is published."""
    sums=engine_totals(tx.d,tx.current)
    oid=sums['engine']
    if sums['stored']!=sums['computed']:
        tx.update(oid,tx.current(oid).body.within((2,),lambda x:x.put(5,sums['computed'])))
    tx.check_table_index=True

