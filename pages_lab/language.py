# SPDX-License-Identifier: MPL-2.0
"""Guarded locale, vertical flow, reading and initial-letter changes."""
import re
from .graphemes import boundary
from uuid import UUID
from .util import fields,require,num,string,flag
from .text import plain,units,starts,reference_table,refs_for,spans,runs_for,utf16slice
from .wire import field
from .graph import source_records,fresh_uuid
from .object_edit import recent
from .links import rewrite,unique

VERTICAL=('ja_JP','ja_US','zh_Hans_CN','zh_Hant_TW','ko_KR')


def locale_id(value):
    tag=string(value,limit=16)
    require(re.fullmatch(r'[a-z]{2,3}(?:_[A-Z][a-z]{3})?_[A-Z]{2}',tag),'use a locale such as ja_JP')
    return tag


def settings(editor,op):
    recent(editor.tx)
    keys={'op','from','to'}
    fields(op,keys,keys)
    old=fields(op['from'],{'locale','vertical'})
    new=fields(op['to'],old,old)
    doc=editor.model['document']
    tx=editor.tx
    top=tx.d.body(1)
    oid=top.rid(7)
    opts=tx.d.body(oid,10012)
    require(old and old!=new and len(top.all(39))==len(opts.all(22))==1 and top.get(39) in (0,1) and
            not editor.model['history'] and doc['mode']=='flow'
            and not any(tx.d.of_kind(k) for k in (6000,5021,2034,2036)),
            'use Pages for different document types, data, date fields, mail merge or history')
    if 'locale' in old:
        require(type(old['locale']) is str and old['locale']==doc['locale'],'current locale differs')
        tag=new['locale']
        if tag!='':locale_id(tag)
        tx.update(oid,opts.put(22,tag))
    if 'vertical' in old:
        require(flag(old['vertical'])==doc['vertical'] and not editor.model['objects']
                and not tx.d.of_kind(2008) and len(editor.model['sections'])==1
                and not doc['header_enabled'] and not doc['footer_enabled'],
                'use Pages for complex vertical layouts or a different starting orientation')
        from .read import resolve_style
        m=tx.d.body(tx.root)
        require(not any(v for _,v in runs_for(m,28))
                and all(resolve_style(editor.model['styles'],v).get('columns')==1 for _,v in runs_for(m,12)),
                'use Pages for multiple columns or initial capitals in vertical text')
        tx.update(1,top.put(39,int(flag(new['vertical']))))
    if new.get('vertical',doc['vertical']):
        require(new.get('locale',doc['locale']) in VERTICAL,'vertical writing needs an East Asian locale')


def reading(item):
    value=string(item,limit=128)
    require(value.strip()==value and '\t' not in value,'use one phonetic guide')
    return value


def add_reading(tx,value):
    proto=source_records('94-vertical.pages')[1732687]
    data=proto.body.put(1,field(1,fresh_uuid())).put(2,reading(value))
    return tx.add(2042,data,proto=proto)


def ruby(editor,op):
    from .edit import locate,active
    keys={'op','storage','at','old','from','to'}
    fields(op,keys,keys)
    tx=editor.tx
    recent(tx)
    sid,m=editor.storage(op)
    require(sid==tx.root and op['from']!=op['to'] and not editor.model['history'],
            'change one guide in an untracked flow body')
    text=string(op['old'],limit=64)
    require('\t' not in text and text.strip()==text,'choose the exact base text without outer spaces')
    num(op['at'],0,units(plain(m)),integer=True)
    a,b,_=locate(m,text,op['at'])
    require(not active(m,11,a) and not active(m,28,a),'choose text outside a field or drop cap')
    if op['from'] is None:
        require(not active(m,18,a),'a guide exists at this offset')
        new=add_reading(tx,op['to'])
    else:
        source=unique(tx.d,m,18,a)
        item=source.body
        uid=item.sub(1).string(1)
        proto=source_records('94-vertical.pages')[1732687]
        require((a,b,source.oid) in spans(m,18,units(plain(m))) and source.kind==2042
                and isinstance(uid,str) and str(UUID(uid)).upper()==uid and
                item.raw==proto.body.put(1,field(1,uid)).put(2,reading(op['from'])).raw
                and source.encode()==proto.changed(item,source.oid).encode(),
                'guide range, reading or native structure differs')
        require([r.oid for r in tx.d.objects.values() if any(source.oid in i.packed(5) for i in r.infos)]==[sid],
                'shared guide')
        if op['to'] is not None:
            tx.update(source.oid,item.put(2,reading(op['to'])))
            return
        tx.consume_field(source.oid,sid,proto)
        new=None
    out=rewrite(m,18,a,b,new)
    tx.update(sid,out,refs=refs_for(out))


def initial(value,n):
    part=value[:n]
    require(len(part)==n and all(ch.isalpha() and ord(ch)<65536 for ch in part)
            and boundary(value,n),
            'choose whole initial letters')


def cap(editor,op):
    from .edit import active
    from .styles import Styles
    keys={'op','storage','at','from','to'}
    fields(op,keys,keys)
    tx=editor.tx
    recent(tx)
    sid,m=editor.storage(op)
    text=plain(m)
    a=num(op['at'],0,units(text),integer=True)
    beginnings=starts(text)
    require(sid==tx.root and a in beginnings and not editor.model['document']['vertical']
            and all(p in beginnings for p,v in runs_for(m,28)),
            'use an exact horizontal body paragraph start')
    b=next((p for p in beginnings if p>a),units(text))
    prior=active(m,28,a)
    if op['from'] is not None:num(op['from'],1,2**63-1,integer=True)
    require(prior==op['from'] and b>a,'current initial style or paragraph differs')
    if prior is not None:
        r=tx.d.body(prior,10024)
        require(r.sub(1).rid(5)==tx.sheet,'unknown drop-cap style')
    new=None
    if op['to'] is not None:
        list_id=active(m,7,a)
        require(list_id==1731481 and not active(m,8,a) and not active(m,11,a)
                and bool(runs_for(m,12)),'choose a simple unformatted first word outside a list')
        new,n=Styles(tx,{}).drop_cap(op['to'])
        initial(utf16slice(text,a,b),n)
        require(not any(a<i<a+n for k in (8,11,15) for i,_ in runs_for(m,k)),
                'the initial crosses a style or field boundary')
    require(prior!=new and not (prior and new and tx.current(new).body.raw==tx.d.body(prior).raw),
            'no change to the initial style')
    out=rewrite(m,28,a,b,new)
    if not out.get(28):out=out.put(28,reference_table([(0,None)]))
    tx.update(sid,out,refs=refs_for(out))
