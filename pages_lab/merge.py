# SPDX-License-Identifier: MPL-2.0
"""A single native body merge in a checked grid, with lossless unmerge.

The model, pseudo-cell, two private calculation records and engine map have
to agree. A merge does not join values. Unmerge leaves the survivor alone.
"""
from .grid import validate_index,scalar_grid,EXTENTS
from .table_writer import MODEL,DRAWABLE
from .util import require,fields,num
from .wire import Message,field,ref
from .formulas import check_merge,calc_link,extent
from .graph import source_records,record

TAG=1736314
ENGINE=1732636


def pieces(bounds,k):
    """Construct and also recognize the exact five linked representations."""
    d=source_records('57-merge-horizontal.pages')
    a,b,i,j=bounds
    r=d[MODEL].body.sub(47)
    cols=ref(b)+(field(2,j) if j>b else b'')
    rows=ref(a)+(field(2,i) if i>a else b'')
    tokens=list(map(Message,r.sub(2,3,2,1).all(1)))
    tokens[0]=tokens[0].within((40,),lambda x:x.put(3,cols).put(4,rows))
    r=r.within((2,3,2,1),lambda x:x.replace(1,tokens))
    r=r.within((2,),lambda x:x.put(2,k+1).within((3,),lambda y:y.put(1,k)))
    cell,spec,link=calc_link(k,0,bounds)
    root=d[TAG].body
    src=d[root.sub(13).rid(1)]
    dep=d[root.sub(15).rid(1)]
    root=root.put(4,field(1,cell)).put(5,field(2,spec))
    root=root.within((14,1,2,1),lambda x:x.put(1,k))
    amap=d[ENGINE].body.sub(7).within((1,3,1,2,1),lambda x:x.put(1,k))
    children=[(src,src.body.replace(4,[cell])),(dep,dep.body.replace(2,[link]))]
    return r,root,amap,children


def empty(rect,root,k):
    body=rect.put(2,field(2,k))
    for n in (4,5,13,14,15):root=root.put(n,b'')
    return body,root


def link_ids(root,ids):
    return root.put(13,field(1,ref(ids[0]))).put(15,field(1,ref(ids[1])))


def install(tx,model,bounds):
    k=num(model.sub(47,2).get(2),0,32765,integer=True)
    rect,root,amap,children=pieces(bounds,k)
    pre,zero=empty(rect,root,k)
    original=tx.d.body(ENGINE,4000)
    require(model.get(47)==pre.raw and tx.d.body(TAG,4008).raw==zero.raw
            and tx.d.body(EXTENTS,4008).get(1)==root.get(12)
            and tx.d.objects[TAG].infos[0].packed(5)==[] and original.all(7)==[b'']
            and TAG in tx.d.objects[ENGINE].infos[0].packed(5),'unexpected merge registry')
    ids=[tx.add(src.kind,body,component=ENGINE,proto=src) for src,body in children]
    tx.update(TAG,link_ids(root,ids),refs=ids)
    tx.update(ENGINE,original.put(7,amap))
    return model.put(47,rect)


def uninstall(tx,model,bounds):
    from .cell_edit import sole_owner
    k=num(model.sub(47,2,3).get(1),0,32765,integer=True)
    rect,root,amap,children=pieces(bounds,k)
    pre,zero=empty(rect,root,k+1)
    current=tx.d.body(TAG,4008)
    ids=[current.sub(n).rid(1) for n in (13,15)]
    original=tx.d.body(ENGINE,4000)
    require(model.all(47)==[rect.raw] and original.all(7)==[amap.raw]
            and tx.d.body(EXTENTS,4008).get(1)==root.get(12)
            and TAG in tx.d.objects[ENGINE].infos[0].packed(5) and all(ids)
            and current.raw==link_ids(root,ids).raw
            and tx.d.objects[TAG].infos[0].packed(5)==ids,'unexpected existing merge registry')
    for oid,(prototype,body) in zip(ids,children,strict=True):
        actual=tx.d.objects[oid]
        sole_owner(tx.d,oid,TAG)
        require(actual.encode()==record(prototype,body,oid=oid).encode()
                and tx.d.location[oid]==tx.d.location[TAG]==tx.d.location[ENGINE]
                and not any(Message(v).get(1)==oid for c in tx.parts.values() for v in c.all(11))
                and not any(Message(v).get(2)==oid for c in tx.parts.values() for v in c.all(6)),
                'retained identity or unknown merge record')
        tx.consumed.add(oid)
    tx.update(TAG,zero,refs=[])
    tx.update(ENGINE,original.put(7,b''))
    return model.put(47,pre)


def edit(editor,op):
    from .grid_edit import Grid
    keys={'op','object','range','label'}
    fields(op,keys,keys)
    oid=op['object']
    table=editor.drawable(oid,('table',))['table']
    tx=editor.tx
    undo=op['op']=='unmerge'
    require(oid==DRAWABLE and table['model_id']==MODEL and not table['formula_cells']
            and len(tx.d.of_kind(4000))==len(tx.d.of_kind(6001))==1
            and table['header_rows']==1 and table['header_columns']<=1 and not table['footer_rows'],
            'use Pages for this table or calculation graph')
    validate_index(tx.d,table)
    sheet=Grid(tx,oid,styles=True,merges=undo)
    data=scalar_grid(table)
    bounds=check_merge(op['range'],data,sheet.hc,{})
    a,b,_,_=bounds
    require(table['merges']==([extent(bounds)] if undo else [])
            and (a,b) in sheet.parts and 3 in sheet.parts[a,b]
            and op['label']==data[a][b] and bool(op['label']),
            'choose the entire body range and its exact nonempty top-left text')
    model=(uninstall if undo else install)(tx,sheet.model,bounds)
    tx.update(sheet.mid,model)
