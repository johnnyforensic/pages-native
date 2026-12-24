# SPDX-License-Identifier: MPL-2.0
"""Typed scalar and checked formula changes in copies of a small native grid."""
from __future__ import annotations
from collections import Counter
from decimal import Decimal
import struct

from .wire import Message,field,ref
from .util import fields,require,num,string
from .table_writer import decimal_bytes
from .tables import scalar_cell
from .grid import LIMIT, header_keys, index_body


def sole_owner(d,item,owner):
    require([r.oid for r in d.objects.values() if any(item in i.packed(5) for i in r.infos)]==[owner],
            'shared table components require native editing')


def recalculate(tx,oid,store,slots,grid,hc,rows,target,op,sheet):
    """Validate every dependency, result and use count before updating a copy."""
    from .expressions import decoded,encoded,parse,structures,evaluate_all,lookup_rows
    from .cell_formats import get_slot,put_slot,pack_cell
    fid=store.rid(6)
    lookup=tx.current(fid).body if fid else Message()
    if not slots:
        require(not lookup.all(3) and op['op']=='cell','missing or unsupported formula cells')
        return
    require(fid and tx.current(fid).kind==6005 and len(tx.d.of_kind(4000))==1,
            'unknown formula lookup or calculation engine')
    sole_owner(tx.d,fid,tx.d.body(oid).rid(2))
    roots=[r.oid for r in tx.d.of_kind(4008) if r.body.rid(11)==oid]
    require(len(roots)==1,'no unique calculation table')
    rid=roots[0]
    root=tx.current(rid).body
    bucket=root.sub(13).rid(1)
    dep=root.sub(15).rid(1)
    require(bucket in tx.d.objects and root.get(2)==5 and tx.current(bucket).kind==4009
            and len(root.all(13))==len(root.all(15))==1 and root.get(13)==field(1,ref(bucket))
            and root.get(15)==(field(1,ref(dep)) if dep else b''),'unsupported dependency family')
    sole_owner(tx.d,bucket,rid)
    if dep:
        require(dep in tx.d.objects and tx.current(dep).kind==4010,'unknown range family')
        sole_owner(tx.d,dep,rid)
    def data(items,n):
        return b''.join(field(n,item) for item in items)
    recipes=lookup.all(3)
    source={m.get(1):m.sub(5) for m in map(Message,recipes)}
    next_id=lookup.get(2)
    require(isinstance(next_id,int) and 1<next_id<2**31 and
            set(v[1] for v in slots.values())==source.keys() and
            all(1<=k<next_id for k in source) and
            lookup.raw==ref(3)+field(2,next_id)+data(recipes,3),'invalid formula catalog')
    entries={pos:(k,decoded(source[k],pos)) for pos,(_,k) in slots.items()}
    require(lookup_rows(entries)==recipes,'formula records or use counts differ')
    nodes={p:node for p,(_,node) in entries.items()}
    cells,specs,links=structures(nodes)
    require(root.get(4)==data(cells,1) and root.get(5)==data(specs,2)
            and bool(links)==bool(dep) and (not dep or tx.current(dep).body.raw==ref(5)+data(links,2))
            and tx.current(bucket).body.all(4)==cells,'dependency map does not match the programs')
    for (r,c),result in evaluate_all(grid,hc,nodes).items():
        require(type(grid[r][c])==type(result) and grid[r][c]==result,'stale calculated value')
    r,c=target
    if op['op']=='formula':
        require(target in nodes and op['old']=='='+nodes[target].display(),
                'use the exact current expression including =')
        text=string(op['new'],limit=385)
        require(text.startswith('='),'a formula replacement needs =')
        node=parse(text)
        program=encoded(node,target)
        nodes[target]=node
        k=entries[target][0]
        require(program!=source[k].raw,'formula unchanged')
        if sum(v[0]==k for v in entries.values())>1:
            # Editing one repeated expression must not affect its other users.
            k=next_id
            next_id+=1
            put_slot(sheet.parts[target],9,k)
        entries[target]=(k,node)
        newcells,newspecs,newlinks=structures(nodes)
        require(bool(links)==bool(newlinks),'use Pages to add or remove the last range registry')
        tx.update(fid,lookup.put(2,next_id).replace(3,lookup_rows(entries)))
        if cells!=newcells:
            tx.update(bucket,tx.current(bucket).body.replace(4,newcells))
        if cells!=newcells or specs!=newspecs:
            tx.update(rid,root.put(4,data(newcells,1)).put(5,data(newspecs,2)))
        if links!=newlinks:tx.update(dep,Message(ref(5)+data(newlinks,2)))
    else:
        require(target not in nodes,'use formula to change a formula cell')
        if type(grid[r][c]) is Decimal:
            require(type(op['new']) in (float,int),'numeric input requires a number')
            grid[r][c]=Decimal(str(op['new']))
    changed_text=False
    for pos,result in evaluate_all(grid,hc,nodes).items():
        r,c=pos
        previous=grid[r][c]
        require(type(previous)==type(result),'use Pages to change the result type')
        parts=sheet.parts[pos]
        if previous!=result or type(result) is Decimal and previous.as_tuple()!=result.as_tuple():
            if type(result) is Decimal:parts[0]=decimal_bytes(result)
            elif type(result) is bool:parts[1]=struct.pack('<d',int(result))
            else:
                put_slot(parts,3,sheet.strings.intern(result.encode('utf8')))
                changed_text=True
        new=pack_cell(sheet.headers[pos],parts)
        old=sheet.original[pos]
        require(len(new)==len(old),'cell size changed')
        if new!=old:
            start=slots[pos][0]-12
            raw=bytearray(rows[r].get(6))
            require(raw[start:start+len(old)]==old,'wrong formula offset')
            raw[start:start+len(old)]=new
            rows[r]=rows[r].put(6,bytes(raw))
    if changed_text:sheet.strings.save(sheet.counts()[0])


def change_cell(tx,op):
    keys={'op','object','row','column','old','new'}
    fields(op,keys,keys)
    row=num(op['row'],1,LIMIT[0],integer=True)-1
    col=num(op['column'],1,LIMIT[1],integer=True)-1
    oid=op['object']
    d=tx.d
    mid=d.body(oid,6000).rid(2)
    model=d.body(mid,6001)
    store=model.sub(4)
    require(not model.sub(47,2).all(3),'use Pages for merged cells')
    nrows,ncols,hc=model.get(6),model.get(7),model.get(10,0)
    hr=model.get(9,0)
    multiple=len(d.of_kind(6001))>1
    require(2<=nrows<=LIMIT[0] and 2<=ncols<=LIMIT[1] and 0<=row<nrows and 0<=col<ncols
            and not model.get(52) and len(store.sub(3).all(1))==1,
            'select a cell in a single tile without cached import data')
    if multiple or hr!=1 or hc>1:
        from .grid import validate_index
        from .read import table
        require(not d.of_kind(4010) and all(not d.body(v.body.sub(4).rid(6)).get(3)
                for v in d.of_kind(6001)),'use Pages for cross-table dependencies')
        validate_index(d,table(d,mid))
        tx.check_table_index=True
    grid=[[None]*ncols for _ in range(nrows)]
    tid=store.sub(3,1).rid(2)
    sid=store.rid(4)
    for target,owner in [(mid,oid),(tid,mid),(sid,mid)]:sole_owner(d,target,owner)
    from .grid_edit import Grid
    # Verify scalar layouts, owners and retained format references together.
    format_grid=Grid(tx,oid,styles=True,rules=True)
    tile=tx.current(tid).body
    strings=tx.current(sid).body
    require(tile.get(6)==5 and strings.get(1)==1,'unexpected table storage')
    items=list(map(Message,strings.all(3)))
    lookup={m.get(1):m.string(3) for m in items}
    require(len(lookup)==len(items) and all(set(x.n for x in m.fields)=={1,2,3} for m in items),
            'unsupported shared string structure')
    rows=list(map(Message,tile.all(5)))
    require([m.get(1) for m in rows]==list(range(nrows)),'nonstandard tile rows')
    old,new=op['old'],op['new']
    require(old!=new,'value unchanged')
    position=None
    uses=Counter()
    slots={}
    for m in rows:
        require(m.get(5)==5 and not m.get(8) and len(m.get(7))==510,'unrecognized row encoding')
        buf=m.get(6)
        cols=[(j,p) for j,p in enumerate(struct.unpack('<255H',m.get(7))) if p!=65535]
        require(len(cols)==m.get(2),'stored cell count differs')
        for k,(j,p) in enumerate(cols):
            end=cols[k+1][1] if k+1<len(cols) else len(buf)
            chunk=buf[p:end]
            require(j<ncols and len(chunk)>=12,'invalid cell layout')
            typ=chunk[1]
            pos=m.get(1),j
            require(format_grid.original.get(pos)==chunk,'noncanonical cell contents')
            format_grid.active(pos)
            if 9 in format_grid.parts[pos]:
                from .cell_formats import get_slot
                slots[m.get(1),j]=(p+12,get_slot(format_grid.parts[pos],9))
            if typ==3:uses[struct.unpack_from('<I',chunk,12)[0]]+=1
            entry=scalar_cell(chunk,lookup)
            require('value' in entry,'unrecognized table value')
            grid[m.get(1)][j]=Decimal(entry['value']) if entry['kind']=='decimal' else entry['value']
            if (m.get(1),j)==(row,col):
                position=p+12,entry
    require(position is not None,'choose an existing nonempty cell')
    require(uses==Counter({m.get(1):m.get(2) for m in items}),'shared string counts differ')
    recalculate(tx,oid,store,slots,grid,hc,rows,(row,col),op,format_grid)
    if op['op']=='formula':
        if tile.all(5)!=list(map(bytes,rows)):tx.update(tid,tile.replace(5,rows))
        return
    start,cell=position
    kind=cell['kind']
    data=bytearray(rows[row].get(6))
    if kind=='decimal':
        require(type(old) in (float,int) and type(new) in (float,int)
                and Decimal(str(old))==Decimal(cell['value']),'numeric precondition or type mismatch')
        data[start:start+16]=decimal_bytes(new)
    elif kind in ('date','duration'):
        from .cell_formats import date_number,duration_number,encode,decode
        convert=date_number if kind=='date' else duration_number
        require(convert(old)==struct.unpack_from('<d',data,start)[0] and convert(old)!=convert(new),
                'stored date or duration differs, or request has no effect')
        if kind=='duration':
            fmt=format_grid.active((row,col))
            if fmt=='automatic' or fmt.get('automatic'):
                # An automatic duration may change both ends of its unit range.
                require(fmt!='automatic','choose an explicit duration format first')
                newfmt=decode(encode(dict(kind='duration',style=fmt['style']),new))
                require(fmt==newfmt,'change to a fixed duration range before altering units')
        data[start:start+8]=struct.pack('<d',convert(new))
    elif kind=='boolean':
        require(type(new) is bool and old is cell['value'],'boolean precondition or type mismatch')
        data[start:start+8]=struct.pack('<d',int(new))
    else:
        require(kind=='string' and cell['value']==old,'text precondition or cell type mismatch')
        string(new,limit=1024)
        key=struct.unpack_from('<I',data,start)[0]
        if uses[key]==1:
            items=[m.put(3,new) if m.get(1)==key else m for m in items]
        else:
            target=strings.get(2)
            require(max(lookup)<target<2**31,'invalid next shared string ID')
            items=[m.put(2,uses[key]-1) if m.get(1)==key else m for m in items]
            items.append(Message(ref(target)+field(2,1)+field(3,new)))
            data[start:start+4]=struct.pack('<I',target)
            strings=strings.put(2,target+1)
        tx.update(sid,strings.replace(3,items))
    if (row<hr or col<hc) and multiple:
        from .grid import shared,slots as group,scalar_grid
        from .read import table
        require(kind=='string' and new==new.strip(),'use a nonempty trimmed heading')
        if not tx.table_specs:
            tx.table_specs=[(j,eid,scalar_grid(table(d,j)),d.body(j).get(9,0),d.body(j).get(10,0))
                            for _,j,eid,_ in group(d)]
        lid=d.body(1732642).rid(4)
        require(shared(d,tx.table_specs,tx.current)[1].raw==tx.current(lid).body.raw,
                'unknown labels in the shared registry')
        labels=next(values for j,_,values,_,_ in tx.table_specs if j==mid)
        require(labels[row][col]==old,'stale header label')
        labels[row][col]=new
        tx.update(lid,shared(d,tx.table_specs,tx.current)[1])
    elif row<hr or col<hc:
        # Header edits require an exactly reproducible registry. Do not remove
        # unknown aliases or an older native revision's retained lookup state.
        require(len(d.of_kind(6366))==1 and len(d.of_kind(6365))==1 and
                all(isinstance(v,str) and v for _,_,v in header_keys(grid,hc,hr)),
                'use Pages for a nonstandard header registry')
        indexes=d.of_kind(6366)[0].body
        require(len(indexes.all(3))==len(indexes.all(4))==1,'unsupported header registry')
        lid=indexes.rid(4)
        axes=d.body(model.rid(46),6267)
        link=indexes.sub(3)
        require(bytes(index_body(axes,link,grid,hc,hr))==bytes(tx.current(lid).body),
                'header index has extra information, use Pages')
        grid[row][col]=new
        tx.update(lid,index_body(axes,link,grid,hc,hr))
    if data!=rows[row].get(6):
        rows[row]=rows[row].put(6,bytes(data))
    if format_grid.rules:
        from .highlights import update_cache
        update_cache(format_grid,(row,col),rows,new)
    if tile.all(5)!=list(map(bytes,rows)):tx.update(tid,tile.replace(5,rows))

