# SPDX-License-Identifier: MPL-2.0
"""Change a verified native grid in a new document. Keep identity and scalar bytes."""
from decimal import Decimal
from struct import pack,unpack
from . import grid as reg
from .table_writer import ROW_HEADER,COLUMN_HEADER
from .cell_edit import sole_owner
from .grid_edit import Grid
from .wire import scalar,Message,field,ref
from .util import require,fields,enum,num
from .drawing import point
from .paper import column_width
from .graph import source_records

EDITS=('table_style','table_size','table_bands','table_headers','table_order','table_sort','cell_content','table_insert','table_remove')
AXES=(('rows',ROW_HEADER,4,20,200),('columns',COLUMN_HEADER,1,36,2880))


def nominal(table,box):
    """Reconstruct point extents only for the checked 0.35 pt grid family."""
    result={}
    for label,k in [('rows',3),('columns',2)]:
        values=table.get('row_heights' if label=='rows' else 'column_widths')
        if not values or len(values)!=table[label] or not box or len(box)!=4:return
        if not all(v>0 for v in values) or not abs(sum(values)+.35-box[k])<.002:return
        result[label]=[round(v+.35/len(values),4) for v in values]
    return result


def descriptors(sheet):
    return [(label,oid,n,lo,hi) for (label,_,n,lo,hi),oid in zip(AXES,
            [sheet.store.sub(1).rid(2),sheet.store.rid(2)],strict=True)]


def checked_grid(editor,op):
    from .object_edit import recent
    tx=editor.tx
    recent(tx)
    d=tx.d
    obj=editor.drawable(op['object'],('table',))
    table=obj['table']
    require(not table.get('merges') and obj['placement']=='inline'
            and len(obj['anchors'])==1 and obj['anchors'][0]['storage_id']==tx.root
            and obj.get('angle',0) in (0,None) and not obj.get('title')
            and editor.model['document']['mode']=='flow' and not editor.model['document']['vertical']
            and not editor.model['history'] and len(d.of_kind(4000))==len(d.of_kind(6366))==1,
            'use Pages for a different table layout or history')
    reg.validate_index(d,table)
    sheet=Grid(tx,obj['id'],styles=True,rules=op['op']=='table_size')
    sheet.eid=next(eid for oid,mid,eid,_ in reg.slots(d) if mid==sheet.mid and oid==obj['id'])
    sheet.aid=sheet.model.rid(46)
    sheet.rid=sheet.model.rid(49)
    s=sheet.store
    require(len(s.sub(1).refs(2))==len(s.refs(2))==1,'unsupported header ownership')
    for key in (sheet.aid,sheet.rid,s.sub(1).rid(2),s.rid(2)):
        sole_owner(d,key,sheet.mid)
    for label,oid,_,_,_ in descriptors(sheet):
        src=d.body(oid,6006)
        require([f.n for f in src.fields]==[1]+[2]*table[label] and src.get(1)==1,
                'alternate size registry')
        for entry in map(Message,src.all(2)):
            require([(f.n,f.wire) for f in entry.fields]==[(1,0),(2,5),(3,0),(4,0)]
                    and entry.get(3)==0,'unsupported header flags, hidden item or automatic sizing')
    require(nominal(table,obj['box']),'confirm the table dimensions in Pages')
    return sheet,obj


def set_frame(editor,obj,w,h):
    tx=editor.tx
    doc=editor.model['document']
    mar=doc['margins']
    maxw=column_width(editor.model,doc['size'][0]-mar['left']-mar['right'])
    maxh=doc['size'][1]-mar['top']-mar['bottom']
    require(w<=maxw+.001 and h<=maxh+.001,'table exceeds the body or column dimensions')
    drawable=obj['id']
    original=tx.d.body(drawable,6000)
    base=original.sub(1,1)
    oldw,oldh=obj['box'][2:]
    require(base.all(2)==[bytes(point(oldw,oldh))],'unexpected table frame metadata')
    if abs(w-oldw)+abs(h-oldh)<.0001:return
    tx.update(drawable,original.within((1,1),lambda x:x.put(2,point(w,h))))
    if 'caption' in obj and abs(w-oldw)>.0001:
        cap=obj['caption']['id']
        sole_owner(tx.d,cap,drawable)
        cm=tx.d.body(cap,633)
        require(original.sub(1).rid(11)==cap and cm.sub(1,1,1).rid(2)==drawable,
                'unknown caption association')
        for path in ((1,1,1,1),(1,1,3,5)):
            require(cm.sub(*path).all(2)==[bytes(point(oldw,0))],'review native caption size')
            cm=cm.within(path,lambda x:x.put(2,point(w,0)))
        tx.update(cap,cm)


def size(editor,op,sheet,obj):
    fields(op,{'op','object','from','to'},{'from','to'})
    src=fields(op['from'],{'rows','columns'})
    dst=fields(op['to'],src,src)
    sizes=nominal(obj['table'],obj['box'])
    changed=False
    for label,oid,_,lo,hi in descriptors(sheet):
        if label not in src:continue
        origin=src[label]
        values=sizes[label]
        n=len(values)
        require(isinstance(origin,list) and len(origin)==n
                and all(abs(num(a,1,10000)-b)<=.0002 for a,b in zip(origin,values)),
                'size precondition differs, use the full nominal point array')
        target=dst[label] if isinstance(dst[label],list) else [dst[label]]*n
        require(len(target)==n,'provide a uniform extent or the whole axis')
        desired=[num(v,lo,hi) for v in target]
        if all(abs(a-b)<.0002 for a,b in zip(desired,values)):continue
        bucket=editor.d.body(oid)
        entries=[row.put(2,value-.35/n,5) for row,value in zip(map(Message,bucket.all(2)),desired,strict=True)]
        editor.tx.update(oid,bucket.replace(2,entries))
        sizes[label]=desired
        changed=True
    require(changed,'no dimension changed')
    w,h=obj['box'][2:]
    set_frame(editor,obj,sum(sizes['columns']) if 'columns' in dst else w,
              sum(sizes['rows']) if 'rows' in dst else h)


def private_index(sheet):
    """Require a complete reproducible header graph and no hidden dependencies."""
    d=sheet.tx.d
    require(not d.body(1732636).get(7) and not d.of_kind(4010) and not d.of_kind(5021)
            and not any(9 in v for v in sheet.parts.values()),
            'use Pages to rearrange tables with calculations, charts or shared dependencies')
    for _,mid,eid,_ in reg.slots(d):
        sole_owner(d,eid,1732636)
        m=d.body(mid)
        r=d.body(eid)
        require(not d.body(m.sub(4).rid(6),6005).all(3) and not r.get(4) and not r.get(5) and
                not r.get(15) and not m.sub(47,2).all(3),'existing calculations or merge dependencies')
    sole_owner(d,reg.LOOKUP,1732636)
    if not d.body(reg.LOOKUP).refs(4):return
    for oid,owner in [(reg.LABELS,reg.LOOKUP),(reg.CELLS,1732716),(reg.DEPENDENCIES,1732636)]:
        sole_owner(d,oid,owner)
    base=source_records('03-values.pages')
    require(d.body(reg.CELLS).replace(3,[]).raw==base[reg.CELLS].body.replace(3,[]).raw
            and not d.body(reg.DEPENDENCIES).sub(4).replace(1,[]).raw,
            'extra metadata or noncanonical header references')


def bands(editor,op,sheet,obj):
    fields(op,{'op','object','from','to'},{'from','to'})
    table=obj['table']
    before={k:table[k] for k in reg.BANDS}
    if op['op']=='table_headers':
        old={'header_columns':num(op['from'],0,1,integer=True)}
        new={'header_columns':num(op['to'],0,1,integer=True)}
    else:
        old=fields(op['from'],reg.BANDS)
        new=fields(op['to'],old,old)
    require(old and old!=new and all(type(v)==type(before[k]) and v==before[k] for k,v in old.items()),
            'supply existing header or footer settings and their changed values')
    hr,hc,fr,repeat=reg.settings({**before,**new},*sheet.shape)
    require(hr or hc or sheet.hr==sheet.hc==0 or len(editor.d.of_kind(6001))>1,
            'use Pages to detach the last header registry')
    require(hr or 'repeat_headers' not in new,'repeat applies to table header rows')
    values=reg.scalar_grid(table)
    require(all(isinstance(x,str) and x.strip()==x and x for _,_,x in reg.header_keys(values,hc,hr))
            and all(c['kind']=='string' and 'formula' not in c for c in table['cells']
                    if c['row']<=hr or c['column']<=hc),'a header needs literal, trimmed text')
    tx=editor.tx
    model=reg.set_bands(sheet.model,hr,hc,fr,repeat)
    for pos,parts in sheet.parts.items():
        from .cell_styles import origin
        for slot in (5,6):
            require(slot not in parts or origin(sheet.model,pos,slot)==origin(model,pos,slot),
                    'this change would detach a local cell style')
    tx.update(sheet.mid,model)
    if (hr,hc,fr)!=(sheet.hr,sheet.hc,sheet.fr):
        tx.update(sheet.eid,reg.set_bounds(tx.d.body(sheet.eid),*sheet.shape,hr,hc,fr))
    if (hr,hc)!=(sheet.hr,sheet.hc):reg.reindex(tx,sheet.mid,values)


def ordering(sheet,table,op):
    nr,nc=sheet.shape
    end=nr-sheet.fr
    start=sheet.hr
    if op['op']=='table_order':
        fields(op,{'op','object','rows','columns'})
        def sequence(key,n,skip,tail=0):
            order=op.get(key,list(range(1,n+1)))
            require(isinstance(order,list) and len(order)==n and
                    sorted(num(i,1,n,integer=True) for i in order)==list(range(1,n+1))
                    and order[:skip]==list(range(1,skip+1))
                    and order[n-tail:]==list(range(n-tail+1,n+1)),
                    'use a full one-based order and keep the header and footer bands fixed')
            return [i-1 for i in order]
        return sequence('rows',nr,start,sheet.fr),sequence('columns',nc,sheet.hc)
    fields(op,{'op','object','column','direction'},{'column','direction'})
    col=num(op['column'],1,nc,integer=True)
    direction=enum(op['direction'],('ascending','descending'))
    cells={x['row']-1:x for x in table['cells'] if x['column']==col and start<x['row']<=end}
    kinds={c['kind'] for c in cells.values()}
    require(len(cells)==end-start and len(kinds)==1 and kinds<={'decimal','string','boolean','date','duration'},
            'sort a complete, single-type body column')
    kind=kinds.pop()
    def key(i):
        value=cells[i]['value']
        if kind=='decimal' or kind=='duration':return Decimal(str(value))
        if kind=='string':
            require(value.isascii() and all(x.isalpha() or x==' ' for x in value),
                    'use Pages for natural, numeric-text or language-specific sorting')
            return value.lower()
        return value
    result=sorted(range(start,end),key=key,reverse=direction=='descending')
    return [*range(start),*result,*range(end,nr)],list(range(nc))


def permutation(axes,n,seq):
    old=reg.axis(axes,n)
    inverse=[axes.packed(n+2)[i] for i in seq]
    order=[inverse.index(i) for i in range(len(seq))]
    require(all(f.wire==0 for f in axes.fields if f.n in (n+1,n+2)),'unknown axis order encoding')
    updated=axes.replace(n+1,order).replace(n+2,inverse)
    require(reg.axis(updated,n)==[old[i] for i in seq],'axis identity mismatch')
    return updated


def tile_row(row,index,cols,cells):
    """Carry the legacy and current representations together, including gaps."""
    require([f.n for f in row.fields]==list(range(1,8)),'unsupported row metadata')
    require(len(row.get(4,b''))==510,'unexpected legacy offsets')
    old=unpack('<255H',row.get(4))
    expected=[65535]*255
    legacy=b'\x04'+b'\0'*11
    for j,c in enumerate(sorted(cells)):expected[c]=12*j
    require(row.get(3)==legacy*len(cells) and tuple(expected)==old,'unsupported legacy cell contents')
    raw=bytearray()
    lo=[65535]*255
    hi=[65535]*255
    count=0
    for j,c in enumerate(cols):
        if c not in cells:continue
        lo[j]=12*count
        hi[j]=len(raw)
        count+=1
        raw.extend(cells[c])
    require(count==row.get(2) and len(raw)==len(row.get(6)),'unrecognized bytes following the last scalar')
    return row.put(1,index).put(4,pack('<255H',*lo)).put(6,bytes(raw)).put(7,pack('<255H',*hi))


def order(editor,op,sheet,obj):
    tx=editor.tx
    table=obj['table']
    rows,cols=ordering(sheet,table,op)
    require(rows!=list(range(len(rows))) or cols!=list(range(len(cols))),'the order is unchanged')
    axes=tx.d.body(sheet.aid)
    for seq,(_,oid,n,_,_) in zip((rows,cols),descriptors(sheet)):
        if seq==list(range(len(seq))):continue
        axes=permutation(axes,n,seq)
        bucket=tx.d.body(oid)
        original=list(map(Message,bucket.all(2)))
        tx.update(oid,bucket.replace(2,[original[i].put(1,j) for j,i in enumerate(seq)]))
    tx.update(sheet.aid,axes)
    data=reg.scalar_grid(table)
    grid=[[data[r][c] for c in cols] for r in rows]
    reg.reindex(tx,sheet.mid,grid)
    by_row=[{c:v for (r,c),v in sheet.original.items() if r==i} for i in range(len(rows))]
    cells=[tile_row(sheet.rows[i],j,cols,by_row[i]) for j,i in enumerate(rows)]
    tx.update(sheet.tid,sheet.tile.replace(5,cells))


def edit(editor,op):
    sheet,obj=checked_grid(editor,op)
    if op['op']=='table_size':
        size(editor,op,sheet,obj)
        return
    private_index(sheet)
    if op['op']=='table_style':
        from .table_style import change
        return change(editor,op,sheet,obj)
    if op['op'] in ('table_insert','table_remove','cell_content'):
        from .table_values import edit as modify
        modify(editor,op,sheet,obj)
    else:(bands if op['op'] in ('table_headers','table_bands') else order)(editor,op,sheet,obj)
