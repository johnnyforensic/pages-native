# SPDX-License-Identifier: MPL-2.0
"""Guarded one-record personalization. No contacts, connections or delivery."""
from uuid import UUID

from .fields import TAGS,DONOR,describe
from .graph import source_records
from .text import spans,units,plain,runs_for,utf16slice,reference_table,compact,refs_for
from .util import require,fields,enum,string,num


def uuid(value):
    require(isinstance(value,str) and str(UUID(value)).upper()==value,'unfamiliar field identity')


def donor(r,key):
    m=r.body
    if key=='placeholder':
        proto=source_records('155-template-placeholder.pages')[1733555]
        require(r.kind==2031 and m.get(2) in (0,1),'choose a standard text placeholder')
        uuid(m.sub(1).string(1))
        rebuilt=proto.body.within((1,),lambda v:v.put(1,m.sub(1).string(1))).put(2,m.get(2))
    else:
        proto=source_records(DONOR)[TAGS[enum(key,TAGS)][0]]
        require(r.kind==2036,'choose a standard recipient field')
        uuid(m.sub(1,1).string(1))
        uuid(m.string(8))
        rebuilt=proto.body.within((1,1),lambda v:v.put(1,m.sub(1,1).string(1))).put(8,m.string(8))
    require(bytes(rebuilt)==bytes(m),'field key mismatch or extended metadata')
    return proto


def value(key,raw):
    """An address may consist of several lines within a single paragraph."""
    if isinstance(raw,list):
        require(key in ('home_address','work_address') and 1<=len(raw)<=6,
                'provide 1 to 6 address lines or a single text value')
        return '\u2028'.join(string(line,limit=1024) for line in raw)
    return string(raw)


def fill_field(editor,op):
    """Replace only an entire ordinary field in a single attribute run."""
    from .edit import change_text,locate
    keys={'op','storage','at','key','old','new'}
    fields(op,keys,keys)
    sid,m=editor.storage(op)
    require(m.get(1,3) in (0,3),'use a body paragraph or single text box')
    at=num(op['at'],0,units(plain(m)),integer=True)
    old=string(op['old'])
    new=value(op['key'],op['new'])
    pairs=runs_for(m,11)
    require(m.get(11)==bytes(reference_table(pairs)),'unsupported field range metadata')
    oid=dict(pairs).get(at)
    require(oid and sum(k==oid for _,k in pairs)==1,'select one complete field by start offset')
    end=next((p for p,_ in pairs if p>at),units(plain(m)))
    require(utf16slice(plain(m),at,end)==old,'the expected field value differs')
    tx=editor.tx
    proto=donor(tx.current(oid),op['key'])
    if old==new:
        locate(m,old,at)
        out=m
    else:out=change_text(m,{**op,'new':new})
    rows=compact((p,None if k==oid else k) for p,k in runs_for(out,11))
    out=out.put(11,reference_table(rows)) if any(k for p,k in rows) else out.replace(11,[])
    tx.consume_field(oid,sid,proto)
    tx.update(sid,out,refs=refs_for(out))


def personalize(editor,op):
    """Fill all recipient fields in the main story using a local explicit data object."""
    keys={'op','values','count'}
    fields(op,keys,keys)
    values=fields(op['values'],TAGS)
    count=num(op['count'],1,250,integer=True)
    sid,m=editor.storage({'storage':'body'})
    require(len(editor.d.of_kind(2036))==count,'document recipient field count differs')
    text=plain(m)
    plan=[]
    for start,end,oid in spans(m,11,units(text)):
        field=editor.tx.current(oid)
        if field.kind!=2036:continue
        key=describe(field)['key']
        require(key in values and utf16slice(text,start,end)==TAGS[key][1],
                'missing recipient value or unrecognized field display')
        plan.append(dict(op='fill_field',storage=sid,at=start,key=key,
                         old=TAGS[key][1],new=values[key]))
    require(len(plan)==count and values.keys()=={p['key'] for p in plan},
            'fill all recipient fields exactly and supply only requested properties')
    for step in reversed(plan):fill_field(editor,step)


def change_range(editor,op):
    """Insert or clone into plain body text. Removal retires a checked single-use field."""
    from .fields import recipient
    from .edit import active,locate,change_text
    from .links import rewrite
    from .object_edit import recent
    from .util import flag
    tx=editor.tx
    recent(tx)
    action=op['op']
    keys={'op','storage','at','old','key'}
    if action=='copy_merge':keys.add('source')
    elif action=='remove_merge':keys.update(('object','keep_text'))
    fields(op,keys,keys)
    require(op['storage']=='body','use the main body for new recipient ranges')
    sid,m=editor.storage(op)
    key=enum(op['key'],TAGS)
    old=string(op['old'],limit=4096)
    at=num(op['at'],0,units(plain(m)),integer=True)
    start,end,_=locate(m,old,at)
    require(old.strip() and not any(active(m,n,start) for n in (8,15,18,28)),
            'select plain text without an active character style, bookmark or initial')
    if m.get(11):
        require(m.get(11)==reference_table(runs_for(m,11)).raw,'unrecognized field run table')
    if action=='remove_merge':
        oid=num(op['object'],1,2**63-1,integer=True)
        require(oid in tx.d.objects and (at,end,oid) in spans(m,11,units(plain(m))) and old==TAGS[key][1],
                'select the complete original recipient field')
        keep=flag(op['keep_text'])
        fill_field(editor,dict(op='fill_field',storage='body',at=at,key=key,old=old,new=old))
        if not keep:
            out=change_text(tx.current(sid).body,dict(old=old,at=at,new=''))
            tx.update(sid,out,refs=refs_for(out))
        return
    require(active(m,11,start) is None,'use a plain slot away from links and other fields')
    if action=='copy_merge':
        oid=num(op['source'],1,2**63-1,integer=True)
        slot=[(a,b) for a,b,i in spans(m,11,units(plain(m))) if i==oid]
        require(oid in tx.d.objects and len(slot)==1 and oid not in tx.consumed and
                utf16slice(plain(m),*slot[0])==TAGS[key][1],'select a verified source field in this body')
        donor(tx.current(oid),key)
    tag,label=recipient(tx,key)
    if label!=old:m=change_text(m,dict(old=old,new=label,at=at))
    out=rewrite(m,11,at,at+units(label),tag)
    tx.update(sid,out,refs=refs_for(out))


def inventory(d):
    """Identify bound tags by shape. Never query the address book or its values."""
    source=d.body(1).rid(4)
    uses={}
    for item in [*d.of_kind(2001),*d.of_kind(2005)]:
        text=plain(item.body)
        for a,b,oid in spans(item.body,11,units(text)):
            if oid not in d.objects or d.objects[oid].kind!=2036:continue
            key=describe(d.objects[oid])['key']
            standard=key in TAGS and utf16slice(text,a,b)==TAGS[key][1]
            uses.setdefault(oid,[]).append((item.oid,a,b,standard))
    rows=[]
    for r in d.of_kind(2036):
        meta=describe(r)
        key=meta['key']
        targets=uses.get(r.oid,[])
        eligible=False
        if len(targets)==1 and targets[0][0]==source and targets[0][3]:
            try:donor(r,key)
            except (ValueError,TypeError,AttributeError):pass
            else:eligible=True
        rows.append(dict(object=r.oid,key=key,role_code=meta.get('role_code'),
                         template_code=meta.get('template_code'),standard_body_field=eligible,
                         ranges=[dict(storage=i,at=a,end=b) for i,a,b,_ in targets]))
    return dict(count=len(rows),fields=rows,standard_body_count=sum(r['standard_body_field'] for r in rows),
                body_keys=sorted({r['key'] for r in rows if r['standard_body_field']}))
