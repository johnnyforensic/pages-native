# SPDX-License-Identifier: MPL-2.0
"""Insert, replace or retire one gallery item with exact resource and caption ownership."""
from types import SimpleNamespace
from .drawing import point
from .gallery import unique,descriptor,thumb,caption,SEED
from .graph import source_records,record
from .resources import Assets,inspect,data_for,retire_ownership
from .styles import Styles
from .text import plain,reference_table,refs_for
from .util import fields,require,num,string
from .wire import Message,ref,field


def known(r,proto):
    """Retiring a caption or item also retires its header. Match the whole descriptor."""
    candidate=record(proto,r.body,oid=r.oid,refs=r.infos[0].packed(5),data=r.infos[0].packed(6))
    return bytes(candidate.header)==bytes(r.header)


def bound(tx,bindings,key):
    assets=Assets(tx,bindings)
    aid,im=assets.get(key)
    require(max(im.size)>256,'use gallery art larger than a thumbnail')
    minor=thumb(assets,im)
    require(aid!=minor,'a slide needs an independent thumbnail')
    return [aid,minor]


def detach(tx,oid,slide,expected,model):
    """A caption must be exactly the expected simple story, optionally Apple's Caption prompt."""
    from uuid import UUID
    keys={'id','caption','alt','sha256'}
    fields(expected,keys,keys)
    rid,sid=slide['id'],slide['caption_id']
    story=tx.current(sid)
    m=story.body
    require(num(expected['id'],1,2**63-1,integer=True)==rid and expected['caption']==plain(m) and
            expected['alt']==slide['description'] and
            expected['sha256']==model['media'][slide['assets']['image']]['sha256'],
            'slide identity, caption, description or image changed')
    require(story.kind==2001 and known(story,source_records(SEED)[1732757]) and len(story.payloads)==1 and not story.infos[0].packed(6) and
            m.rid(2)==tx.sheet and {f.n for f in m.fields}<={2,3,5,6,7,10,11,14,19,24,28} and
            len(set(f.n for f in m.fields))==len(m.fields) and
            story.infos[0].packed(5)==refs_for(m),'preserve complex gallery caption data in Pages')
    default=source_records(SEED)[1732757].body
    from .story import shape_story
    basic=shape_story(Styles(tx,{}),[plain(m)],'Object Caption').put(24,default.sub(24))
    if m.get(19):
        lang=m.sub(19,1)
        require(lang.get(1)==0 and lang.string(2) and len(lang.string(2))<=24 and
                m.get(19)==field(1,ref(0)+field(2,lang.string(2))),'unrecognized caption language metadata')
        basic=basic.put(19,m.get(19))
    if m.get(11):
        marker=m.sub(11,1).rid(2)
        field_r=tx.current(marker)
        require(field_r and field_r.kind==2031 and plain(m)=='Caption' and
                field_r.body.get(2)==0 and [f.n for f in field_r.body.fields]==[1,2] and
                [f.n for f in field_r.body.sub(1).fields]==[1] and
                str(UUID(field_r.body.sub(1).string(1))).upper()==field_r.body.sub(1).string(1),
                'unrecognized gallery prompt')
        basic=basic.put(11,reference_table([(0,marker)]))
        tx.consume_field(marker,sid,source_records('155-template-placeholder.pages')[1733555])
    require(len(m.fields)==len(basic.fields) and all(basic.all(f.n)==m.all(f.n) for f in m.fields),'this caption has additional formatting or properties')
    retiring={rid,sid}
    for key,owner in [(rid,oid),(sid,rid)]:
        require(tx.d.location[key]==tx.document and
                [r.oid for r in tx.d.objects.values() if any(key in v.packed(5) for v in r.infos)]==[owner]
                and not any(v.get(2) in retiring for comp in tx.parts.values() for v in map(Message,comp.all(6))),
                'the caption or slide is shared')
    part=tx.parts[1]
    remaining=[]
    seen=set()
    for row in map(Message,part.all(11)):
        k=row.get(1)
        if k not in retiring:remaining.append(row)
        else:
            require(k not in seen and [f.n for f in row.fields]==[1,2] and
                    [f.n for f in row.sub(2).fields]==[1,2],'unrecognized slide identity')
            seen.add(k)
    require(seen==retiring,'missing slide identity')
    tx.parts[1]=part.replace(11,remaining)
    tx.consumed.update(retiring)


def safe_member(tx,k):
    r=tx.current(k)
    m=r.body
    ids=[m.rid(3),m.rid(4)]
    require(r.kind==623 and tx.d.location[k]==tx.document and len(r.payloads)==1 and
            [f.n for f in m.fields] in ([3,4,8],[3,4,8,9]) and all(ids) and ids[0]!=ids[1] and
            r.infos[0].packed(6)==ids and r.infos[0].packed(5)==[m.rid(8)] and
            all(m.get(k)==ref(m.rid(k)) for k in (3,4,8)) and
            [f.n for f in r.infos[0].fields]==[1,2,3,5,6] and known(r,source_records(SEED)[1732801]),
            'a gallery item has unknown dependencies, masks, extensions or no thumbnail')
    return ids


def change(editor,op):
    kind=op['op']
    keys={'op','object','order','position'}|{'gallery_insert':{'item'},'gallery_remove':{'expected'},
                                            'gallery_image':{'id','sha256','asset'}}[kind]
    fields(op,keys,keys)
    tx=editor.tx
    oid=num(op['object'],1,2**63-1,integer=True)
    obj=unique(editor,oid)
    r=tx.current(oid)
    m=r.body
    g=m.sub(200)
    ids=g.refs(1)
    old=ids.copy()
    add=kind=='gallery_insert'
    require(type(op['order']) is list and all(type(k) is int for k in op['order']) and old==op['order']
            and 1<=len(ids)<=24 and not (add and len(ids)==24),'give the complete current gallery order, up to 24 items')
    pos=num(op['position'],1,len(ids)+int(add),integer=True)-1
    shared=g.rid(3)
    refs=[m.sub(1).rid(11),m.sub(1).rid(10)]
    require(known(r,descriptor(source_records(SEED)[1732754],ids,shared)) and
            g.get(3)==ref(shared) and len(g.all(2))==1 and m.get(11)==ref(m.rid(11)) and
            m.get(12)==ref(m.rid(12)) and [f.n for f in m.fields]==[1,3,4,9,11,12,200] and
            [f.n for f in g.fields]==[1]*len(ids)+[2,3] and g.all(1)==[ref(i) for i in ids] and
            r.infos[0].packed(5)==[*refs,*ids,shared,m.rid(3)] and
            tx.d.body(1732134,2022).sub(1).string(2)=='captions-0-paragraphstyle-Caption Text' and
            tx.d.body(1731481,2023).sub(1).string(2)=='text-0-liststyle-None',
            'use a simple native gallery with retained caption styles')
    previous={k:safe_member(tx,k) for k in ids}
    require(r.infos[0].packed(6)==previous[ids[0]],'unexpected front slide references')
    updates={}
    if add:
        item=fields(op['item'],{'asset','caption','alt'},{'asset','caption'})
        data_ids=bound(tx,editor.assets,item['asset'])
        story=caption(SimpleNamespace(styles=Styles(tx,{}),tx=tx),string(item['caption'],limit=2048))
        insert=Message().put(3,ref(data_ids[0])).put(4,ref(data_ids[1])).put(8,ref(story))
        if 'alt' in item:insert=insert.put(9,string(item['alt'],limit=2048))
        uid=tx.add(623,insert,[story],data=data_ids,proto=source_records(SEED)[1732801])
        ids.insert(pos,uid)
    elif kind=='gallery_remove':
        require(len(ids)>1,'a gallery must keep at least one slide')
        slide=obj['gallery']['slides'][pos]
        detach(tx,oid,slide,op['expected'],editor.model)
        updates[ids[pos]]=previous[ids[pos]],[]
        ids.pop(pos)
    else:
        key=ids[pos]
        require(key==num(op['id'],1,2**63-1,integer=True) and
                op['sha256']==editor.model['media'][previous[key][0]]['sha256'] and
                [a.oid for a in tx.d.objects.values() if any(key in i.packed(5) for i in a.infos)]==[oid],
                'shared item or unexpected original slide')
        data_ids=bound(tx,editor.assets,op['asset'])
        require(data_ids[0]!=previous[key][0],'unchanged slide image')
        updates[key]=previous[key],data_ids
        item=tx.current(key).body.put(3,ref(data_ids[0])).put(4,ref(data_ids[1]))
        tx.update(key,item,data=data_ids)
    first=tx.current(ids[0]).body
    cached=[first.rid(3),first.rid(4)]
    if cached!=previous[old[0]]:
        updates[oid]=previous[old[0]],cached
        size=inspect(data_for(tx,cached[0])[1]).size
        m=m.put(4,point(*size)).put(9,point(*size)).put(11,ref(cached[0])).put(12,ref(cached[1]))
    retire_ownership(tx,editor.model,updates)
    group=g.replace(1,map(ref,ids))
    tx.changed[oid]=descriptor(r,ids,shared)
    tx.update(oid,m.put(200,group),refs=[*refs,*ids,shared,m.rid(3)],data=cached)

