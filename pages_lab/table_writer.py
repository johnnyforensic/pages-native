# SPDX-License-Identifier: MPL-2.0
"""Author a scalar Pages table from the isolated native grid control.

Only for new compositions. The existing grid identities, style graph and
calculation engine are reused. The text import cache is explicitly discarded.
"""
from __future__ import annotations
from collections import Counter
from decimal import Decimal
import struct

from .wire import Message, field, ref
from .drawing import point
from .util import fields, require, string, num, paint
from .grid import register, LIMIT, header_keys, slots, settings, BANDS
from .graph import source_records
from .util import flag
from . import table_style
from .story import shape_story, put_story
from .text import refs_for

DRAWABLE=1734844
ATTACHMENT=1736323
MODEL=1734877
TILE=1734827
COLUMN_HEADER=1734882
ROW_HEADER=1734879
STRINGS=1734820
FORMATS=1734814


def decimal_bytes(value):
    decimal=Decimal(str(value))
    require(decimal.is_finite() and abs(decimal)<=Decimal('1e100'),'unsupported table number')
    sign,digits,exponent=decimal.as_tuple()
    require(-100<=exponent<=100 and len(digits)<=34,'unsupported precision or exponent')
    coefficient=int(''.join(map(str,digits)))
    return ((sign<<127)|((exponent+6176)<<113)|coefficient).to_bytes(16,'little')


def validate(grid,header_columns=1,header_rows=1):
    require(isinstance(grid,list) and 2<=len(grid)<=LIMIT[0] and isinstance(grid[0],list)
            and 2<=len(grid[0])<=LIMIT[1] and all(isinstance(row,list) and len(row)==len(grid[0]) for row in grid),
            'use a rectangular table with 2 to 30 rows and 2 to 10 columns including the headings')
    require(all(isinstance(text,str) and text and text==text.strip() for _,_,text in header_keys(grid,header_columns,header_rows)),
            'provide a text heading for each header cell, or set header_columns to zero for numeric first columns')
    for row in grid:
        require(any(x is not None for x in row),'each row needs a value')
        for x in row:
            if isinstance(x,dict):
                fields(x,{'date','duration','format'})
                require(('date'in x)^('duration'in x),'choose exactly one temporal type')
            elif isinstance(x,str):string(x,limit=1024)
            elif type(x) in (int,float,Decimal):decimal_bytes(x)
            else:require(x is None or type(x) is bool,'cells accept text, numbers, booleans or null')


def theme(styles,model,spec,mid=MODEL):
    tx=styles.tx
    refs=tx.d.objects[mid].infos[0].packed(5)
    if 'preset' in spec:model,refs=table_style.apply_preset(tx,model,refs,spec['preset'])
    for name,number,kind,path in [('header_fill',19,6004,(11,1)),('label_fill',20,6004,(11,1)),
                                  ('footer_fill',21,6004,(11,1)),('stripe_fill',3,6003,(11,2))]:
        if name not in spec:continue
        base=tx.d.objects[model.rid(number)]
        require(base.kind==kind and not base.infos[0].packed(5),'unsupported table style graph')
        ident='pages-lab-table-'+('' if mid==MODEL else str(mid)+'-')+name
        m=base.body.within((1,),lambda x:x.put(2,ident))
        m=m.within(path,lambda x:x.put(1,paint(spec[name])))
        oid=tx.add_style(kind,m,[],proto=base,identifier=ident)
        refs=[oid if i==base.oid else i for i in refs]
        model=model.put(number,ref(oid))
    for name,number in [('cell_style',24),('header_style',25),('label_style',26),('footer_style',27)]:
        if name not in spec:continue
        oid=styles.paragraph(spec[name])
        prev=model.rid(number)
        model=model.put(number,ref(oid))
        if not any(x.wire==2 and x.value==ref(prev) for x in model.fields):
            refs=[i for i in refs if i!=prev]
        if oid not in refs:refs.append(oid)
    # Legacy stripe_fill creates an independent named style. A sparse local
    # override inherits its color when only gridlines or visibility change.
    extra={k:v for k,v in spec.items() if k in table_style.OPTIONS}
    model,refs=table_style.apply(tx,mid,model,refs,extra)
    tx.update(mid,model,refs=refs)


def attach_caption(styles,draw,width,value):
    """Replace a proven empty table-caption marker with an independent native caption.

    The pinned native 04-caption control establishes the object, story and
    helper structure. Keep them in the owning table's calculation component,
    not the document component used by ordinary picture captions.
    """
    tx=styles.tx
    d=tx.d
    r=tx.current(draw)
    table=r.body
    empty=table.sub(1).rid(11)
    marker=d.objects[empty]
    require(marker.kind==3097 and marker.payloads==(b'',) and len(marker.infos)==1
            and not marker.infos[0].packed(5) and not marker.infos[0].packed(6)
            and d.location[empty]==d.location[draw] and empty not in tx.consumed,
            'unsupported or shared table-caption marker')
    require([q.oid for q in d.objects.values() if any(empty in i.packed(5) for i in q.infos)]==[draw],
            'table caption marker has more than one owner')
    candidates=[k for k,m in tx.parts.items() if d.location.get(k)==d.location[draw]
                and any(Message(row).get(1)==empty for row in m.all(11))]
    require(len(candidates)==1,'table caption marker has no unique component identity')
    component=candidates[0]
    part=tx.parts[component]
    uuid=[Message(row) for row in part.all(11) if Message(row).get(1)==empty]
    require(len(uuid)==1 and [f.n for f in uuid[0].fields]==[1,2]
            and [f.n for f in uuid[0].sub(2).fields]==[1,2],'unexpected table-caption identity')
    require(not any(Message(row).get(2)==empty for p in tx.parts.values() for row in p.all(6)),
            'external dependency on empty caption marker')
    donor=source_records('04-caption.pages')
    proto=donor[1737592]
    source=proto.body
    require(proto.kind==633 and source.get(3)==1,'unexpected native caption prototype')
    story=shape_story(styles,[value],'Object Caption')
    sid=tx.add(2001,story,refs_for(story),component=component,proto=donor[source.sub(1).rid(2)])
    helper=donor[source.rid(2)]
    hid=tx.add(634,helper.body,component=component,proto=helper)
    cm=source.sub(1).put(2,ref(sid)).put(4,ref(sid))
    cm=cm.within((1,1),lambda g:g.put(2,ref(draw)).within((1,),lambda x:x.put(1,point(0,0)).put(2,point(width,0))))
    cm=cm.within((1,3,5),lambda p:p.put(2,point(width,0)))
    caption=tx.add(633,source.put(1,cm).put(2,ref(hid)),
                   [cm.sub(1).rid(2),sid,hid],component=component,proto=proto)
    refs=r.infos[0].packed(5)
    require(refs.count(empty)==1,'unmodeled caption reference')
    tx.update(draw,table.within((1,),lambda g:g.put(11,ref(caption))),
              refs=[caption if old==empty else old for old in refs])
    tx.parts[component]=part.replace(11,[row for row in part.all(11) if Message(row).get(1)!=empty])
    tx.consumed.add(empty)


def materialize(styles,spec,max_width,max_height):
    fields(spec,{'table','caption','width','row_height','row_heights','style','header_columns','column_widths','formats','highlighting','cell_styles',
                 'header_fill','label_fill','stripe_fill','cell_style','header_style','label_style','merge',
                 'footer_fill','footer_style','split',*BANDS,*table_style.OPTIONS},{'table'})
    grid=spec['table']
    require(isinstance(grid,list) and grid and isinstance(grid[0],list),'use a rectangular table')
    bands=settings(spec,len(grid),len(grid[0]))
    hr,hc,fr,repeat=bands
    require(hr or not ({'header_fill','header_style','repeat_headers'} & spec.keys()),'there are no header rows')
    require(fr or not ({'footer_fill','footer_style'} & spec.keys()),'there are no footer rows')
    require(hc or not ({'label_fill','label_style'} & spec.keys()),'the label column is disabled')
    from .formulas import prepare, install, check_merge
    grid,formulas=prepare(grid,hc)
    validate(grid,hc,hr)
    tx=styles.tx
    d=tx.d
    group=slots(d)
    slot=group[len(tx.table_specs)]
    draw,mid,_,aid=slot
    if formulas or 'merge' in spec:
        require(mid==MODEL and hr==1 and hc<=1 and len(group)==1 and (not fr or 'merge' not in spec),
                'use one table with a single heading row for calculations or merging')
    if 'highlighting' in spec:
        require(len(group)==1 and hr==1 and hc<=1 and not fr,'use standard bands for highlighting')
    merge=check_merge(spec['merge'],grid,hc,formulas) if 'merge' in spec else None
    nrows,ncols=len(grid),len(grid[0])
    if 'column_widths' in spec:
        raw=spec['column_widths']
        require('width' not in spec and isinstance(raw,list) and len(raw)==ncols,
                'provide one width per column instead of the overall width')
        widths=[num(v,36,max_width) for v in raw]
        w=num(sum(widths),ncols*36,max_width+.001)
    else:
        w=num(spec.get('width',max_width),ncols*36,max_width)
        widths=[w/ncols]*ncols
    if 'row_heights' in spec:
        raw=spec['row_heights']
        require('row_height' not in spec and isinstance(raw,list) and len(raw)==nrows,
                'use exactly one height per row or use row_height')
        heights=[num(v,20,200) for v in raw]
    else:heights=[num(spec.get('row_height',24),20,200)]*nrows
    h=sum(heights)
    split=flag(spec.get('split',False))
    require(h<=max_height or split and 'merge' not in spec and
            sum(heights[:hr])+max(heights[hr:])+sum(heights[nrows-fr:])<=max_height,
            'table exceeds a page, use split for a flowing unmerged grid')
    require(tx.created,'table construction needs its own authoring control')
    table=d.body(draw,6000)
    model=d.body(mid,6001)
    store=model.sub(4)
    tid,sid,fid=store.sub(3,1).rid(2),store.rid(4),store.rid(22)
    tile=d.body(tid,6002)
    strings=d.body(sid,6005)
    formats=source_records('03-values.pages')[FORMATS].body
    require(table.sub(1).rid(2)==tx.root and table.rid(2)==mid and len(store.sub(3).all(1))==1
            and d.body(fid,6005).get(1)==2 and (model.get(6),model.get(7))==(5,4),
            'unexpected table graph')
    labels={}
    uses=Counter()
    usage=Counter()
    def cell(x,formula):
        if isinstance(x,dict):x=0  # Replaced by typed records below before save.
        if isinstance(x,str):
            index=labels.setdefault(x,len(labels)+1)
            uses[index]+=1
            typ,flags,data,style,fmt=3,0x21008,struct.pack('<I',index),5,3
        elif type(x) is bool:
            typ,flags,data,style,fmt=6,0x41002,struct.pack('<d',int(x)),6,4
        else:
            typ,flags,data,style,fmt=2,0x3001,decimal_bytes(x),1,2
        if formula:
            require(typ in (2,3,6),'choose a scalar formula result')
            flags|=0x200
            data+=struct.pack('<I',formula[0])
        usage[fmt]+=1
        return struct.pack('<BBHII',5,typ,0,0,flags)+data+struct.pack('<II',style,fmt)
    rows=[]
    for i,values in enumerate(grid):
        row=Message(tile.all(5)[0]).put(1,i)
        require(row.get(1)==i and row.get(5)==5 and not row.get(8),'unexpected table row layout')
        legacy=bytearray()
        actual=bytearray()
        low=[65535]*255
        high=[65535]*255
        count=0
        for j,value in enumerate(values):
            if value is None:continue
            low[j],high[j]=len(legacy),len(actual)
            legacy.extend(b'\x04'+b'\x00'*11)
            actual.extend(cell(value,formulas.get((i,j))))
            count+=1
        rows.append(row.put(2,count).put(3,bytes(legacy)).put(4,struct.pack('<255H',*low))
                       .put(6,bytes(actual)).put(7,struct.pack('<255H',*high)))
    tx.update(tid,tile.put(4,nrows).replace(5,rows))
    tx.update(sid,strings.put(2,len(labels)+1).replace(3,[
        ref(index)+field(2,uses[index])+field(3,label) for label,index in labels.items()]))
    tx.update(fid,formats.replace(3,[
        e.put(2,usage[e.get(1)]) for e in map(Message,formats.all(3)) if usage[e.get(1)]]))
    for oid,data,sizes in [(store.sub(1).rid(2),grid,heights),(store.rid(2),zip(*grid),widths)]:
        header=d.body(oid,6006)
        counts=[sum(v is not None for v in row) for row in data]
        parts=[Message(header.all(2)[0]).put(1,j).put(2,extent-.35/len(sizes),5).put(4,count)
               for j,(count,extent) in enumerate(zip(counts,sizes,strict=True))]
        tx.update(oid,header.replace(2,parts))
    model=register(tx,slot,model,grid,bands)
    theme(styles,install(tx,model,formulas,merge),spec,mid)
    from .grid_edit import author
    author(tx,draw,grid,spec.get('formats',{}))
    if 'highlighting' in spec:
        from .highlights import install
        install(tx,draw,spec['highlighting'])
    if 'cell_styles' in spec:
        from .cell_styles import install as install_overrides
        install_overrides(tx,draw,spec['cell_styles'])
    tx.update(draw,table.within((1,1),lambda g:g.put(1,point(0,0)).put(2,point(w,h))))
    if 'caption' in spec:
        value=string(spec['caption'],limit=2048,soft=True)
        cap=table.sub(1).rid(11)
        if d.objects[cap].kind==3097:
            attach_caption(styles,draw,w,value)
        else:
            cm=d.body(cap,633)
            sid=cm.sub(1).rid(2)
            put_story(tx,shape_story(styles,[value],'Object Caption'),sid)
            cm=cm.within((1,1,1,1),lambda g:g.put(2,point(w,0)))
            tx.update(cap,cm.within((1,1,3,5),lambda p:p.put(2,point(w,0))))
    return aid

