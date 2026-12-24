# SPDX-License-Identifier: MPL-2.0
"""Read scalar values in the observed TST version-5 storage layout.

Report individual unsupported records instead of inferring display strings. A decimal
is an exact JSON string. Values are stored values and can be cached formula results.
"""
from decimal import Decimal
from struct import unpack_from, iter_unpack
from .wire import FormatError, Message
from .text import plain

def _decimal(payload):
    n=int.from_bytes(payload,'little')
    coefficient=n & ((1<<113)-1)
    exponent=((n>>113)&0x3fff)-6176
    if exponent < -6176 or exponent > 6111 or coefficient>=10**34:
        raise FormatError("non-canonical or special decimal")
    digits=tuple(int(i) for i in str(coefficient))
    return str(Decimal((n>>127,digits,exponent)))

def scalar_cell(buf,strings):
    if not buf:
        return {'kind':'empty'}
    if len(buf)<12 or buf[0]!=5:
        return {'kind':'unmodeled','reason':'cell version'}
    typ=buf[1]
    flags=unpack_from('<I',buf,8)[0]
    value_flags=flags&31
    if typ==0 and value_flags==0:
        return {'kind':'empty'}
    if typ==3 and value_flags==8 and len(buf)>=16:
        key=unpack_from('<I',buf,12)[0]
        if key in strings:
            return {'kind':'string','value':strings[key]}
    if typ in (2,10) and value_flags==1 and len(buf)>=28:
        try:
            return {'kind':'decimal','value':_decimal(buf[12:28])}
        except FormatError:
            pass
    if (typ,value_flags) in ((5,4),(7,2)) and len(buf)>=20:
        from .cell_formats import temporal
        return temporal(typ,buf)
    if typ==6 and value_flags==2 and len(buf)>=20:
        n=unpack_from('<d',buf,12)[0]
        if n in (0,1):
            return {'kind':'boolean','value':bool(n)}
    return {'kind':'unmodeled','cell_type':typ,'value_flags':value_flags}

def table_values(d,model):
    store=model.sub(4)
    tile_store=store.sub(3)
    string_table=d.body(store.rid(4),6005)
    if string_table.get(1)!=1:
        raise FormatError('expected a string table')
    strings={e.get(1):e.string(3) for e in map(Message,string_table.all(3)) if e.get(3) is not None}
    rich={}
    if store.rid(17):
        for m in map(Message,d.body(store.rid(17),6005).all(3)):
            if m.rid(9) in d.objects and d.objects[m.rid(9)].kind==6218:
                sid=d.body(m.rid(9)).rid(1)
                if sid in d.objects and d.objects[sid].kind==2001:
                    rich[m.get(1)]=sid
    from .cell_formats import describe,lookup
    formats=lookup(d,store)
    from .custom_formats import registry
    custom=registry(d)
    from . import highlights,cell_styles
    rules=highlights.lookup(d,model)
    overrides=cell_styles.lookup(d,store)
    formulas={}
    if store.rid(6):
        formulas={x.get(1):x.sub(5) for x in map(Message,d.body(store.rid(6),6005).all(3))}
    nrows,ncols=model.get(6),model.get(7)
    if not 0<nrows<=1000000 or not 0<ncols<=1024:
        raise FormatError('table dimensions exceed limits')
    stride=tile_store.get(2,256)
    if not isinstance(stride,int) or stride<=0:
        raise FormatError('invalid tile stride')
    cells=[]
    seen=set()
    for loc in map(Message,tile_store.all(1)):
        tile=d.body(loc.rid(2),6002)
        if tile.get(6)!=5 or loc.get(1)!=0 or nrows>stride:
            raise FormatError('only single-tile version 5 tables are decoded')
        for raw in tile.all(5):
            row=Message(raw)
            index=row.get(1)
            content,starts=row.get(6),row.get(7)
            if (not isinstance(index,int) or index>=nrows or not isinstance(starts,bytes)
                    or len(starts)%2 or not isinstance(content,bytes)):
                raise FormatError('malformed row data')
            scale=4 if row.get(8) else 1
            offsets=[(c,pos*scale) for c,(pos,) in enumerate(iter_unpack('<H',starts)) if pos!=65535]
            if len(offsets)!=row.get(2):
                raise FormatError('row count does not match nonempty offsets')
            for i,(col,start) in enumerate(offsets):
                end=offsets[i+1][1] if i+1<len(offsets) else len(content)
                if col>=ncols or not 0<=start<end<=len(content) or (index,col) in seen:
                    raise FormatError('invalid cell boundary')
                seen.add((index,col))
                buf=content[start:end]
                item=scalar_cell(buf,strings)
                item.update(describe(buf,formats,custom))
                if len(buf)>=12 and buf[0]==5:
                    flags=unpack_from('<I',buf,8)[0]
                    if buf[1]==9 and flags&31==16 and len(buf)>=16:
                        sid=rich.get(unpack_from('<I',buf,12)[0])
                        if sid:
                            item={'kind':'string','value':plain(d.body(sid)),'storage_id':sid}
                    if buf[1]==10 and item.get('kind')=='decimal':
                        item['currency']=True
                    if flags&512:
                        from .formulas import formula_info
                        place=12+sum(width for bit,width in enumerate((16,8,8,4,4,4,4,4,4)) if flags&(1<<bit))
                        key=unpack_from('<I',buf,place)[0] if place+4<=len(buf) else None
                        item['formula']=(formula_info(formulas[key],key,index,col) if key in formulas else
                                         {'unmodeled':True,'cached':True,'id':key})
                highlights.describe(buf,rules,item)
                cell_styles.read_item(buf,model,overrides,(index,col),item)
                if item['kind']!='empty' or 'formula' in item or 'highlighting' in item:
                    cells.append({'row':index+1,'column':col+1,**item})
                if len(cells)>100000:
                    raise FormatError('table cell limit exceeded')
    return sorted(cells,key=lambda item:(item['row'],item['column']))
