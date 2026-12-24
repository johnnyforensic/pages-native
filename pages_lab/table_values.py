# SPDX-License-Identifier: MPL-2.0
"""Insert, remove or populate explicit scalar cells in a checked single-tile grid."""
from __future__ import annotations
from decimal import Decimal
from struct import pack
from uuid import uuid5,UUID
from .wire import Message
from . import grid as reg
from . import cell_formats as fmt
from .table_writer import decimal_bytes,FORMATS
from .table_edit import AXES,set_frame,tile_row,nominal,descriptors
from .formulas import parse_address
from .util import fields,require,string,num,enum
from .graph import source_records
from .tables import _decimal


def expected(sheet,p,old):
    """Prove the full scalar is a plain automatic literal before consuming it."""
    if p not in sheet.parts:
        require(old is None,'expected an empty source cell')
        return
    header,v=sheet.select(p)
    typ=header[1]
    require(typ in (2,3,6) and bytes(header)==bytes((5,typ))+bytes(6)
            and set(v)=={fmt.SLOT[typ][0],12,{2:0,3:3,6:1}[typ]}
            and sheet.formats.raw[fmt.get_slot(v,fmt.SLOT[typ][0])]==default(typ),
            'preserve this styled or nonstandard cell in Pages')
    if typ==2:
        require(type(old) in (int,float) and Decimal(str(old))==Decimal(_decimal(v[0])),
                'stored number differs')
    if typ==3:
        require(type(old) is str and sheet.strings.raw[fmt.get_slot(v,3)]==old.encode('utf-8'),
                'stored text differs')
    if typ==6:
        require(type(old) is bool and pack('<d',int(old))==v[1],'stored Boolean differs')


def default(typ):
    src=source_records('03-values.pages')[FORMATS].body
    return next(r.get(6) for r in map(Message,src.all(3)) if r.get(1)=={2:2,3:3,6:4}[typ])


def literal(sheet,v):
    if v is None:return None
    if type(v) is str:
        typ=3
        parts={}
        fmt.put_slot(parts,3,sheet.strings.intern(string(v,limit=1024).encode('utf-8')))
    elif type(v) is bool:
        typ=6
        parts={1:pack('<d',int(v))}
    else:
        require(type(v) in (int,float),'use text, a number, a Boolean or null')
        typ=2
        parts={0:decimal_bytes(v)}
    bit,_,_,category=fmt.SLOT[typ]
    fmt.put_slot(parts,12,category)
    fmt.put_slot(parts,bit,sheet.formats.intern(default(typ)))
    return fmt.pack_cell(bytes((5,typ))+bytes(6),parts)


def axis_change(sheet,which,at,insert):
    """Keep surviving native IDs. Allocate no IDs for a removed coordinate."""
    tx=sheet.tx
    axes=tx.d.body(sheet.aid)
    f=AXES[which][2]
    values=reg.axis(axes,f)
    require(all(x.wire==0 for x in axes.fields if x.n in (f+1,f+2)),'unmodeled axis encoding')
    if insert:
        key=uuid5(UUID(tx.d.body(2).sub(2).string(2)),f'axis-{f}-{at}').int
        v=Message().put(1,key&((1<<64)-1)).put(2,key>>64).raw
        require(v not in axes.all(1)+axes.all(4),'duplicate table identity')
        values.insert(at,v)
    else:values.pop(at)
    order=sorted(range(len(values)),key=lambda i:reg.pair(values[i]))
    inverse=[order.index(i) for i in range(len(values))]
    axes=axes.replace(f,[values[i] for i in order]).replace(f+1,order).replace(f+2,inverse)
    require(reg.axis(axes,f)==values,'grid axis update failed')
    return axes


def registry(sheet,axes,nr,nc):
    tx=sheet.tx
    d=tx.d
    tx.update(sheet.aid,axes)
    tx.update(sheet.mid,sheet.model.put(6,nr).put(7,nc))
    tx.update(sheet.rid,d.body(sheet.rid).put(2,nc).put(3,nr))
    tx.update(sheet.eid,reg.set_bounds(d.body(sheet.eid),nr,nc,sheet.hr,sheet.hc,sheet.fr))


def flush(sheet,raw,axes,extents,axis,old_indices):
    from .grid_edit import scalar_parts
    tx=sheet.tx
    nr,nc=len(raw),len(raw[0])
    require(all(any(r) for r in raw),'at least one value per row is required')
    sheet.parts={(r,c):scalar_parts(v,styles=True) for r,row in enumerate(raw) for c,v in enumerate(row) if v}
    labels=[[None]*nc for _ in range(nr)]
    for r,c,_ in reg.header_keys(labels,sheet.hc,sheet.hr):
        parts=sheet.parts.get((r,c))
        require(parts and 3 in parts,'keep a text value in every header')
        labels[r][c]=sheet.strings.raw[fmt.get_slot(parts,3)].decode('utf-8')
    reg.reindex(tx,sheet.mid,labels)
    strings,formats=sheet.counts()
    sheet.strings.save(strings)
    sheet.formats.save(formats)
    rows=[]
    for i,row in enumerate(raw):
        source=old_indices[i] if axis==0 else i
        base=sheet.rows[source if source is not None else 0]
        lo=[65535]*255
        hi=[65535]*255
        buf=bytearray()
        count=0
        for j,v in enumerate(row):
            if v is None:continue
            lo[j],hi[j]=12*count,len(buf)
            count+=1
            buf.extend(v)
        require(len(buf)<65535,'tile row too long')
        rows.append(base.put(1,i).put(2,count).put(3,(b'\x04'+bytes(11))*count).put(4,pack('<255H',*lo))
                    .put(6,bytes(buf)).put(7,pack('<255H',*hi)))
    tile=sheet.tile.put(4,nr).replace(5,rows)
    require(tile.raw!=sheet.tile.raw or sheet.strings.count!=strings or sheet.formats.count!=formats,
            'unchanged raw table values')
    tx.update(sheet.tid,tile)
    for a,(label,oid,_,_,_) in enumerate(descriptors(sheet)):
        bucket=tx.d.body(oid)
        seq=list(map(Message,bucket.all(2)))
        entries=[]
        for i,line in enumerate(raw if a==0 else zip(*raw)):
            source=old_indices[i] if axis==a else i
            item=seq[source if source is not None else 0].put(1,i).put(4,sum(v is not None for v in line))
            if axis==a:item=item.put(2,extents[label][i]-.35/len(extents[label]),5)
            entries.append(item)
        new=bucket.replace(2,entries)
        if new.raw!=bucket.raw:tx.update(oid,new)


def edit(editor,op,sheet,obj):
    nr,nc=sheet.shape
    tx=sheet.tx
    raw=[[sheet.original.get((r,c)) for c in range(nc)] for r in range(nr)]
    for i,m in enumerate(sheet.rows):
        cells={j:v for j,v in enumerate(raw[i]) if v is not None}
        require(len(m.get(4,b''))==510 and tile_row(m,i,range(nc),cells).raw==m.raw,'noncanonical tile row')
    sizes=nominal(obj['table'],obj['box'])
    if op['op']=='cell_content':
        fields(op,{'op','object','items'},{'items'})
        seen=set()
        require(isinstance(op['items'],list) and 1<=len(op['items'])<=nr*nc,'choose a set of cell addresses')
        for item in op['items']:
            keys={'cell','old','new'}
            fields(item,keys,keys)
            p=parse_address(string(item['cell'],limit=8))
            r,c=p
            require(sheet.hr<=r<nr and sheet.hc<=c<nc and p not in seen,'choose distinct body cells')
            seen.add(p)
            expected(sheet,p,item['old'])
            value=literal(sheet,item['new'])
            require(raw[r][c]!=value,'the requested cell is unchanged')
            raw[r][c]=value
        flush(sheet,raw,tx.d.body(sheet.aid),sizes,None,[])
        return
    insert=op['op']=='table_insert'
    keys={'op','object','axis','at','values'}|({'size'} if insert else set())
    fields(op,keys,keys)
    label=enum(op['axis'],('rows','columns'))
    axis=int(label=='columns')
    n=sheet.shape[axis]
    start,end=(sheet.hr,n-sheet.fr) if axis==0 else (sheet.hc,n)
    at=num(op['at'],start+1,end+int(insert),integer=True)-1
    require(insert or end-start>1,'a grid needs a body row and a body column')
    require(2<=n+(1 if insert else -1)<=reg.LIMIT[axis],
            'use 2–30 rows and 2–10 columns after the change')
    require(isinstance(op['values'],list) and len(op['values'])==sheet.shape[1-axis],
            'give all values in the row or column including its heading')
    indices=list(range(n))
    if insert:
        _,_,_,lo,hi=AXES[axis]
        sizes[label].insert(at,num(op['size'],lo,hi))
        indices.insert(at,None)
        cells=[literal(sheet,v) for v in op['values']]
        if axis==0:raw.insert(at,cells)
        else:
            for row,cell in zip(raw,cells,strict=True):row.insert(at,cell)
    else:
        sizes[label].pop(at)
        indices.pop(at)
        for k,v in enumerate(op['values']):expected(sheet,(at,k) if axis==0 else (k,at),v)
        if axis==0:raw.pop(at)
        else:
            for row in raw:row.pop(at)
    axes=axis_change(sheet,axis,at,insert)
    registry(sheet,axes,len(raw),len(raw[0]))
    flush(sheet,raw,axes,sizes,axis,indices)
    w,h=obj['box'][2:]
    set_frame(editor,obj,sum(sizes['columns']) if axis==1 else w,sum(sizes['rows']) if axis==0 else h)
