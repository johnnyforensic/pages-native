# SPDX-License-Identifier: MPL-2.0
"""Attach or retire ordinary single-range Pages links. Never open a URL."""
from uuid import UUID
from .fields import DONOR
from .graph import fresh_uuid,source_records,prototype
from .story import put_story,url_string
from .text import compact,entries,plain,reference_table,runs_for,spans,units
from .util import fields,require,num,string
from .wire import field,Message


def targets(d):
    """Map a simple, unique bookmark in the active body to its native address."""
    main=d.body(d.body(1).rid(4),2001)
    identifiers={}
    for k,_,oid in spans(main,15,units(plain(main))):
        if d.objects[oid].kind!=2035:continue
        address='#'+d.body(oid).sub(1).string(1,'')
        require(address!='#' and oid not in identifiers and address not in identifiers.values(),
                'duplicate or missing bookmark target')
        identifiers[oid]=address
    return identifiers


def validate(d):
    """Return only aggregate counts. Leave unusual destinations for native inspection."""
    book=targets(d)
    actual=[r.body.string(2) for r in d.of_kind(2039)]
    known=set(book.values())
    return {'bookmarks':len(book),'links':len(actual),'broken':sum(v not in known for v in actual),
            'unplaced':sum(r.oid not in book for r in d.of_kind(2035))}


def address(d,oid):
    num(oid,1,2**63-1,integer=True)
    uid=targets(d).get(oid)
    require(uid and str(UUID(uid[1:])).upper()==uid[1:],'choose a placed body bookmark by object ID')
    return uid


def rewrite(m,n,start,end,value):
    # Only overwrite canonical two-field tables. Never drop unknown per-run data.
    for row in entries(m,n):
        require([x.n for x in row.fields] in ([1],[1,2]) and
                (row.get(2) is None or [x.n for x in row.sub(2).fields]==[1]),
                'unrecognized run metadata')
    old=runs_for(m,n) or [(0,None)]
    from .edit import active
    after=active(m,n,end)
    pairs=[(p,v) for p,v in old if p<start or p>end]+[(start,value)]
    if end<units(plain(m)) or any(p==end for p,_ in old):pairs.append((end,after))
    pairs=compact(sorted(pairs))
    if not any(v for _,v in pairs):return m.replace(n,[])
    return m.put(n,reference_table(pairs))


def style(tx):
    result=[r.oid for r in tx.d.of_kind(2021) if r.body.sub(1).string(2)=='character-style-hyperlink'
            and r.body.sub(1).rid(5)==tx.sheet]
    require(len(result)==1,'no unique built-in hyperlink style')
    return result[0]


def unique(d,m,n,at):
    oid=dict(runs_for(m,n)).get(at)
    require(oid and sum(v==oid for kind in (2001,2005) for r in d.of_kind(kind)
                        for _,v in runs_for(r.body,n))==1,
            'expected a single-use field at this exact start')
    return d.objects[oid]


def change(editor,op):
    from .edit import active,locate
    from .object_edit import recent
    tx=editor.tx
    recent(tx)
    kind=op['op']
    base={'op','storage','at','old'}
    if kind=='link_range':
        fields(op,base|{'url','target'},base)
        require(('url' in op)^('target' in op),'choose url or a bookmark target')
    elif kind=='retarget':fields(op,base|{'from','to'},base|{'from','to'})
    elif kind=='bookmark':fields(op,base,base)
    else:fields(op,base|{'object'},base|{'object'})
    sid,m=editor.storage(op)
    require(sid==tx.root and m.get(1)==0,'choose the main flowing body story')
    label=string(op['old'],limit=1024)
    require(label.strip(),'select visible text')
    at=num(op['at'],0,units(plain(m)),integer=True)
    start,end,_=locate(m,label,at)
    require(not active(m,28,start),'use a range without a drop cap')
    donor=source_records(DONOR)
    if kind in ('bookmark','link_range'):
        require(all(active(m,n,start) is None for n in (11,15)),
                'choose text outside an existing field or bookmark')
        uid=field(1,fresh_uuid())
        if kind=='bookmark':
            proto=donor[1732760]
            key=tx.add(2035,proto.body.put(1,uid),proto=proto)
            m=rewrite(m,15,start,end,key)
        else:
            require(not active(m,8,start),'use a plain range for the built-in link style')
            if 'url' in op:
                key=tx.add(2032,Message().put(1,uid).put(2,url_string(op['url'])))
            else:
                proto=donor[1732801]
                obj=proto.body.put(1,field(1,uid)).put(2,address(tx.d,op['target']))
                key=tx.add(2039,obj,proto=proto)
            m=rewrite(m,11,start,end,key)
            m=rewrite(m,8,start,end,style(tx))
    else:
        n=15 if kind=='remove_bookmark' else 11
        r=unique(tx.d,m,n,start)
        require((start,end,r.oid) in spans(m,n,units(plain(m))),'match the complete displayed field')
        if kind=='retarget':
            dest=address(tx.d,op['to'])
            require(r.kind==2039 and r.body.string(2)==address(tx.d,op['from'])
                    and r.body.string(2)!=dest,'internal target mismatch or no change')
            tx.update(r.oid,r.body.put(2,dest))
            return
        require(r.oid==num(op['object'],1,2**63-1,integer=True),'unexpected field object ID')
        if kind=='remove_bookmark':
            target=address(tx.d,r.oid)
            require(not any(q.body.string(2)==target for q in tx.d.of_kind(2039)),
                    'retarget or unlink all inbound links first')
            proto=donor[1732760]
            expect=proto.body.put(1,field(1,target[1:]))
        else:
            require(r.kind in (2032,2039) and active(m,8,start)==style(tx),
                    'choose an ordinary hyperlink with its built-in style')
            proto=prototype(2032) if r.kind==2032 else donor[1732801]
            uid=r.body.sub(*((1,) if r.kind==2032 else (1,1))).string(1)
            require(uid and str(UUID(uid)).upper()==uid,'unsupported hyperlink identifier')
            path=field(1,uid)
            expect=proto.body.put(1,path if r.kind==2032 else field(1,path)).put(2,r.body.string(2))
            m=rewrite(m,8,start,end,None)
        require(bytes(expect)==bytes(r.body),'unmodeled field data would be lost')
        tx.consume_field(r.oid,sid,proto)
        m=rewrite(m,n,start,end,None)
    put_story(tx,m,sid)
