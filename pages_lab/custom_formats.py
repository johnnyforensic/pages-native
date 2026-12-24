# SPDX-License-Identifier: MPL-2.0
"""Document-local custom cell formats measured on controls 925–930.

A 222 carries parallel UUID and definition vectors. A table's 6005 entries point
to the UUID, so a change can affect several cells and several tables. Only
measured, single-token/short date patterns have a writer. Preserve every other
definition and its relative position, including dormant definitions.
"""
from __future__ import annotations
import re
from hashlib import sha256
from uuid import UUID, uuid5
from .wire import Message, FormatError, field, ref
from .util import fields, string, require
from .formulas import address

CODES={'custom_number':270,'custom_text':271,'custom_date':272}
TYPE={270:2,271:3,272:5}
BASE={270:'#,###',271:'\ue421',272:'MMM d, y'}
NAMESPACE=UUID('53957bec-5502-5d6a-bd10-78b391f13dad')
STANDARD={'automatic','number','currency','percentage','fraction','numeral system',
          'scientific','text','date & time','duration','create custom format…'}


def recognized(spec):
    return isinstance(spec,dict) and isinstance(spec.get('kind'),str) and spec['kind'] in CODES


def definition(spec):
    keys={'kind','name','suffix'}
    fields(spec,keys,keys)
    require(recognized(spec),'choose a supported custom format kind')
    code=CODES[spec['kind']]
    name=string(spec['name'],limit=48)
    literal=string(spec['suffix'],limit=24)
    require(re.fullmatch(r'[A-Za-z][A-Za-z0-9 ._-]*',name) and name==name.strip() and
            name.casefold() not in STANDARD,'use a distinct simple format name')
    require(re.fullmatch(r' [A-Za-z]+(?: [A-Za-z]+)*',literal),'use a space and a short alphabetic unit or label')
    pattern=BASE[code]+(literal if code==271 else "'"+literal+"'")
    props=ref(code)+field(5,int(code==270))+field(6,0)+field(11,4294967293)
    props+=field(18,pattern)+field(19,1.0,1)+field(20,0)
    props+=b''.join(field(n,0) for n in (27,28,29,30))
    props+=field(31,len(literal) if code!=272 else 0)
    props+=b''.join(field(n,0) for n in (34,35,36))+field(37,int(code!=271))
    return field(1,name)+field(2,code)+field(3,props)+field(5,code)


def describe(raw):
    item=Message(raw)
    code=item.get(2)
    try:
        name=item.string(1)
        pattern=item.sub(3).string(18)
        token=BASE[code]
        require(pattern.startswith(token),'different token')
        tail=pattern[len(token):]
        kind=next(k for k,v in CODES.items() if v==code)
        spec=dict(kind=kind,name=name,suffix=tail if code==271 else tail[1:-1])
        if definition(spec)==raw:return spec
    except (ValueError,TypeError,AttributeError,KeyError,StopIteration):pass
    return dict(kind='unmodeled',code=code if type(code)==int else None,sha256=sha256(raw).hexdigest())


def record(d,tx=None):
    oid=d.body(1).sub(15).rid(12)
    if not oid:return None
    return tx.current(oid) if tx else d.objects.get(oid)


def entries(r):
    require(r and r.kind==222 and len(r.payloads)==1,'missing custom format registry')
    m=r.body
    keys,values=m.all(1),m.all(2)
    require(len(keys)==len(values)==len(set(keys)) and len(keys)<=2048,'bad custom format registry')
    for key in keys:
        u=Message(key)
        require([f.n for f in u.fields]==[1,2] and all(f.wire==0 for f in u.fields)
                and (u.get(1) or u.get(2)),'unexpected custom format identifier')
    return dict(zip(keys,values,strict=True))


def registry(d,tx=None):
    r=record(d,tx)
    if not r:return {}
    try:return {k:describe(v) for k,v in entries(r).items()}
    except (FormatError,KeyError,IndexError,TypeError,ValueError):return {}


def report(d):
    r=record(d)
    if not r or not r.payloads[0]:return []
    specs=registry(d)
    if not specs:return [dict(kind='unmodeled',sha256=sha256(r.payloads[0]).hexdigest())]
    return sorted(specs.values(),key=lambda x:(x.get('name',''),x.get('sha256','')))


def slot(key,code):
    return ref(code)+field(41,key)


def resolve(raw,definitions):
    """Report a modeled definition only with a full byte-for-byte round trip."""
    from .cell_formats import decode
    m=Message(raw)
    if m.get(1) in TYPE and m.get(41) in definitions:
        key=m.get(41)
        fmt=definitions[key]
        if recognized(fmt) and raw==slot(key,CODES[fmt['kind']]):return dict(fmt)
    return decode(raw)


def controlled(tx):
    r=record(tx.d,tx)
    pairs=entries(r)
    require(len(tx.d.of_kind(222))==1 and not r.infos[0].packed(5) and not r.infos[0].packed(6)
            and all(f.n in (1,2) and f.wire==2 for f in r.body.fields),
            'use Pages for a layered custom registry')
    result={}
    for key,raw in pairs.items():
        fmt=describe(raw)
        require(recognized(fmt) and fmt['name'].casefold() not in result,
                'resolve the unmodeled or ambiguous custom format in Pages')
        result[fmt['name'].casefold()]=(key,fmt)
    return r,result


def encode(tx,spec,create=False):
    body=definition(spec)
    r,result=controlled(tx)
    name=spec['name'].casefold()
    if name in result:
        key,old=result[name]
        require(old==spec,'that name already has a different definition, use custom_format for a shared change')
    else:
        require(create and len(result)<128,'missing custom format or catalog is full')
        # Document-local deterministic IDs allow independent replay.
        uid=uuid5(NAMESPACE,body.hex()).bytes
        key=ref(int.from_bytes(uid[:8],'little'))+field(2,int.from_bytes(uid[8:],'little'))
        require(key not in r.body.all(1),'identifier collision')
        m=r.body.replace(1,[*r.body.all(1),key]).replace(2,[*r.body.all(2),body])
        tx.update(r.oid,m)
    return slot(key,CODES[spec['kind']])


def eligible(sheet,key,typ,spec):
    h,parts=sheet.select(key)
    require(key[0]>=sheet.hr and key[1]>=sheet.hc and key[0]<sheet.shape[0]-sheet.fr
            and typ==TYPE[CODES[spec['kind']]] and h[4] in (0,2) and 9 not in parts
            and len(parts.keys()&{13,14,15,16,17,18})==1,
            'custom formats need simple body literals with no retained formats')


def users(editor,key,old):
    """List every affected visible cell and reject hidden or unverified users."""
    from .grid_edit import Grid
    from . import cell_formats as fmt
    tx=editor.tx
    allow={record(tx.d,tx).oid}
    ids=[r.oid for r in tx.d.of_kind(6000)]
    require(ids and len(ids)==len(tx.d.of_kind(6001))<=8,'check all table owners in Pages')
    uses={}
    for oid in ids:
        sheet=Grid(tx,oid,styles=True,rules=True)
        records={k for k,v in sheet.formats.raw.items() if key in v}
        if not records:continue
        editor.drawable(oid,('table',))
        allow.add(sheet.formats.oid)
        require(len(records)==1 and sheet.formats.raw[next(iter(records))]==slot(key,CODES[old['kind']]),
                'ambiguous or unmodeled use of a custom format')
        cells=[]
        for pos,parts in sorted(sheet.parts.items()):
            for bit in parts.keys()&fmt.BIT_NAMES.keys():
                if fmt.get_slot(parts,bit) in records:
                    typ=sheet.headers[pos][1]
                    eligible(sheet,pos,typ,old)
                    require(sheet.headers[pos][4]==2 and bit==fmt.SLOT[typ][0] and sheet.active(pos)==old,
                            'a dormant or unverified format uses this definition')
                    cells.append(address(*pos))
        require(len(cells)==sheet.formats.count[next(iter(records))],'incomplete cell use list')
        uses[str(oid)]=cells
    require(not any(key in data for r in tx.d.objects.values() if r.oid not in allow
                             for data in r.payloads),'unverified external use of a custom format')
    return uses


def remove(editor,op):
    from .grid_edit import Grid
    from . import cell_formats as fmt
    from .cell_formats import rectangle
    names={'op','from','uses'}
    fields(op,names,names)
    tx=editor.tx
    old=op['from']
    definition(old)
    r,registry=controlled(tx)
    key,current=registry.get(old['name'].casefold(),(None,None))
    require(current==old,'prior definition changed')
    targets=users(editor,key,old)
    require(targets==op['uses'],'list all linked cells before removing a definition')
    require(not targets or old['kind']=='custom_number','detach date and text displays first')
    for oid,addresses in targets.items():
        sheet=Grid(tx,int(oid),styles=True,rules=True)
        for label in addresses:
            pos,=rectangle(label,sheet.shape)
            sheet.apply(pos,'automatic',old)
            # Control 934. Pages retains grouping on an implicit numeric type.
            fmt.put_slot(sheet.parts[pos],13,sheet.formats.intern(
                fmt.encode(dict(kind='number',thousands=True))))
        sheet.save()
    pairs=entries(r)
    del pairs[key]
    tx.update(r.oid,r.body.replace(1,pairs.keys()).replace(2,pairs.values()))


def change(editor,op):
    if op['op']=='remove_custom_format':return remove(editor,op)
    fields(op,{'op','from','to','uses'},{'op','from','to','uses'})
    tx=editor.tx
    old,new=op['from'],op['to']
    definition(old)
    replacement=definition(new)
    require(old['kind']==new['kind'] and old!=new,'change one name or suffix without a type conversion')
    r,registry=controlled(tx)
    key,current=registry.get(old['name'].casefold(),(None,None))
    require(current==old,'prior definition changed')
    require(old['name'].casefold()==new['name'].casefold() or new['name'].casefold() not in registry,
            'format name already in use')
    require(op['uses']==users(editor,key,old),'list every affected table and cell in row order')
    index=r.body.all(1).index(key)
    values=r.body.all(2)
    values[index]=replacement
    tx.update(r.oid,r.body.replace(2,values))
