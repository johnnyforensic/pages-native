# SPDX-License-Identifier: MPL-2.0
"""Reuse Pages-rendered adjustments for the identical source picture.

Do not manufacture alternate images or accept stale renders for a new source.
Only the matching thumbnail, parameter block and JPEG pair may cross documents.
"""
from __future__ import annotations
from pathlib import Path
from hashlib import sha256
from collections import Counter

from .archive import Document
from .check import structural
from .masks import adjustments
from .resources import checksum, inspect, existing
from .snapshot import fingerprint
from .util import require, fields, string, num
from .wire import Message, field, ref, scalar


def _id_fields(m):
    return [n for n in (11,12,15,16) if m.get(n)]


def _parameters(m):
    p=m.sub(14)
    require(len({f.n for f in p.fields})==len(p.fields) and p.get(13)==p.get(14)==0,
            'unsupported adjustment flags')
    require(any(1<=x.n<=9 for x in p.fields),'expected picture adjustment values')
    for f in p.fields:
        if f.n in (13,14):
            require(f.wire==0,'unmodeled adjustment flag')
        else:
            require(1<=f.n<=9 and f.wire==5 and -1<=scalar(f.value)<=1,
                    'use Pages for additional or out-of-range settings')
    return adjustments(m)['parameters_sha256']


def _image(r):
    require(r and r.kind==3005 and len(r.payloads)==1,'expected a single still image')
    m=r.body
    require({f.n for f in m.fields}<={1,3,4,5,7,9,11,12,14,15,16,18,19}
            and len({f.n for f in m.fields})==len(m.fields) and not m.get(7) and not m.get(18),
            'unexpected source or unmodeled graphics fields')
    keys=_id_fields(m)
    require(keys==[11,12,15,16] if m.get(14) else keys in ([11],[11,12]),
            'incomplete adjustment metadata')
    require(all(m.rid(n) and bytes(m.sub(n))==ref(m.rid(n)) for n in keys) and
            Counter(r.infos[0].packed(6))==Counter(m.rid(n) for n in keys) and
            len({m.rid(n) for n in keys})==len(keys),'ambiguous image data references')
    return m


def _resource(d,m,k):
    aid=m.rid(k)
    items=[x for x in map(Message,d.body(2).all(4)) if x.get(1)==aid]
    require(len(items)==1,'missing picture resource')
    row=items[0]
    require({f.n for f in row.fields} in ({1,2,3,4,18},{1,2,3,4,10,18})
            and len({f.n for f in row.fields})==len(row.fields)
            and row.string(4) and '/' not in row.string(4),'unrecognized picture metadata')
    if row.get(10):
        aux=row.sub(10,100)
        require(len(row.sub(10).fields)==1 and {f.n for f in aux.fields} in ({3,5,7},{1,3,5,7})
                and all(aux.get(n)==0 for n in (3,5,7)) and
                (not aux.get(1) or {f.n for f in aux.sub(1).fields}=={1,2}),'unmodeled image metadata')
    name='Data/'+row.string(4)
    require(name in d.source and 0<row.get(18,0)<=32*1024**2,'missing or oversized picture data')
    data=d.read(name)
    require(len(data)==row.get(18) and row.get(2)==checksum(data),'picture checksum or size mismatch')
    im=inspect(data)
    size=tuple(scalar(m.sub(9).get(i)) for i in (1,2))
    require(im.size==size if k in (11,15) else
            max(im.size)<=1024 and abs(im.width*size[1]-im.height*size[0])<=max(size),
            'picture dimensions diverge')
    require(k not in (15,16) or im.extension=='jpg','use Pages for non-JPEG adjustment renders')
    return row,im


def donor(tx,bindings,source,spec):
    keys={'asset','object','source_sha256','parameters_sha256'}
    fields(spec,keys,keys)
    name=string(spec['asset'],limit=64)
    require(name in bindings,'adjustments need a verified local --asset NAME=SOURCE.pages')
    path=Path(bindings[name])
    require(path.suffix.lower()=='.pages' and not path.is_symlink(),'choose a local Pages image donor')
    before=fingerprint(path)
    require(before['sha256']==spec['source_sha256'],'adjusted donor fingerprint changed')
    with Document(path) as d:
        require(not structural(d)['warnings'],'choose a self-contained reviewed adjustment donor')
        m=_image(d.objects.get(num(spec['object'],1,2**63-1,integer=True)))
        require(_parameters(m)==spec['parameters_sha256'],'adjustment parameters changed')
        base=_resource(d,m,11)[1]
        require(base.digest==source.digest and base.blob==source.blob,'adjustments require the identical original image')
        selected={k:_resource(d,m,k) for k in (12,15,16)}
        require(selected[12][1].size==selected[16][1].size,'thumbnail sizes differ')
        params=m.get(14)
    require(before==fingerprint(path),'donor changed during image inspection')
    tx.used_assets.add(name)
    return params,selected


def _add(tx,k,resource):
    row,im=resource
    seen=existing(tx,im.blob)
    if seen is not None:return seen
    tx.next_data+=1
    aid=tx.next_data
    stem={12:'Preview',15:'Adjusted',16:'Adjusted-small'}[k]
    suffix='jpeg' if im.extension=='jpg' else im.extension
    filename=f'{stem}-{aid}.{suffix}'
    name='Data/'+filename
    require(name not in tx.extra and name not in tx.d.source,'unexpected image filename collision')
    require(len(im.blob)+sum(len(v) for k,v in tx.extra.items() if k.startswith('Data/'))<=200*1024**2,
            'total embedded resources exceed the adjustment limit')
    tx.extra[name]=im.blob
    tx.new_data.append(bytes(row.put(1,aid).put(3,stem+'.'+suffix).put(4,filename)))
    return aid


def _set(tx,m,params,selected):
    require(not any(m.get(n) for n in (14,15,16)),'remove previous adjusted copies first')
    values={14:params}
    for k,item in selected.items():
        if not m.get(k):
            values[k]=ref(_add(tx,k,item))
    # Keep existing fields in the same order, inserting new fields before 18.
    require([x.n for x in m.fields]==sorted(x.n for x in m.fields),'unrecognized image field order')
    return Message(b''.join([x.raw for x in m.fields if x.n<12]+
                            ([x.raw for x in m.fields if x.n==12] if m.get(12) else [])+
                            [field(k,values[k]) for k in sorted(values)]+
                            [x.raw for x in m.fields if x.n>16]))


def create(tx,bindings,m,source,spec):
    params,selected=donor(tx,bindings,source,spec)
    # A newly authored mask or temporary style field may have been appended.
    m=Message(b''.join(f.raw for f in sorted(m.fields,key=lambda f:f.n)))
    m=_set(tx,m,params,selected)
    return m,[m.rid(n) for n in _id_fields(m)]


def _discard(editor,oid,m):
    """Retire these two derived assets only when every owner and descriptor is known."""
    tx=editor.tx
    ids={m.rid(15),m.rid(16)}
    for k in (15,16):
        aid=m.rid(k)
        row,_=_resource(tx.d,m,k)
        item=editor.model['media'][aid]
        require(item['owners']==[oid] and aid not in editor.touched_assets and
                sum(x['member']==item['member'] for x in editor.model['media'].values())==1,
                'shared or previously changed adjusted rendition')
        owners=[(c,x) for c,part in tx.parts.items() for x in map(Message,part.all(7)) if x.get(1)==aid]
        require(len(owners)==1 and owners[0][0]==1 and
                bytes(owners[0][1])==ref(aid)+field(2,ref(oid)+field(2,1)),
                'unrecognized package rendition owner')
        require([raw for raw in tx.meta.all(4) if Message(raw).get(1)==aid]==[bytes(row)],
                'rendition already changed')
        editor.touched_assets.add(aid)
        tx.omit.add(item['member'])
    tx.meta=tx.meta.replace(4,[v for v in tx.meta.all(4) if Message(v).get(1) not in ids])
    tx.parts[1]=tx.parts[1].replace(7,[v for v in tx.parts[1].all(7) if Message(v).get(1) not in ids])
    return Message(b''.join(x.raw for x in m.fields if x.n not in (14,15,16)))


def change(editor,op):
    from .object_edit import recent
    keys={'op','object','from','to'}
    fields(op,keys,keys)
    oid=op['object']
    tx=editor.tx
    recent(tx)
    editor.drawable(oid,('image',))
    require(oid not in tx.changed and tx.d.location[oid]==tx.document,'adjust the picture before other changes')
    m=_image(tx.current(oid))
    require(m.rid(11) not in editor.touched_assets,'original picture changed')
    previous=_parameters(m) if m.get(14) else None
    require(previous==op['from'],'picture adjustment hash differs')
    if previous:m=_discard(editor,oid,m)
    if op['to']=='reset':
        require(previous,'picture is already unadjusted')
    else:
        source=_resource(tx.d,m,11)[1]
        params,selected=donor(tx,editor.assets,source,op['to'])
        retained={m.rid(k) for k in _id_fields(m)}
        require(sha256(params).hexdigest()!=previous,'adjustment settings unchanged')
        if m.rid(12):
            require(_resource(tx.d,m,12)[1].size==selected[12][1].size,'incompatible existing thumbnail')
        m=_set(tx,m,params,selected)
        for k in (12,15,16):
            if m.rid(k) not in retained:
                tx.data_owners[1][m.rid(k)].append(oid)
    tx.update(oid,m,data=[m.rid(n) for n in _id_fields(m)])
