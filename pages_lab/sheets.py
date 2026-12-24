# SPDX-License-Identifier: MPL-2.0
"""Page-layout edits with explicit section identities and separate drawing ownership."""
from .graph import fresh_uuid
from .object_edit import recent
from .read import draw_path
from .story import put_story
from .text import plain,refs_for,reference_table,runs_for
from .util import fields,num,require,string,paint
from .wire import Message,ref,field


def known(message,tags):
    require({f.n for f in message.fields}<=set(tags) and
            len(message.fields)==len({f.n for f in message.fields}),
            'native panel required for extra fields in a cloned item')


def clone_story(tx,oid,role):
    r=tx.current(oid)
    require(r and r.kind==2001 and len(r.payloads)==1 and not r.infos[0].packed(6),
            'choose ordinary text storage')
    m=r.body
    known(m,(1,2,3,5,6,7,8,10,11,14,19,20,24,28))
    require(m.get(1,3)==role and m.get(10)==1 and m.rid(2)==tx.sheet and
            set(refs_for(m))==set(r.infos[0].packed(5)),'unrecognized page storage')
    if role==1:require(not m.get(3) and not m.get(11),'layout page has running content')
    if m.get(11):
        # Refresh each full-range text prompt. Never duplicate a live field UUID.
        pairs=runs_for(m,11)
        require(len(pairs)==1 and pairs[0][0]==0 and
                bytes(m.sub(11))==bytes(reference_table(pairs)),'choose a single full-range placeholder')
        proto=tx.current(pairs[0][1])
        require(proto and proto.kind==2031 and len(proto.payloads)==1 and
                proto.body.get(2)==0 and not proto.infos[0].packed(5) and not proto.infos[0].packed(6)
                and [f.n for f in proto.body.fields]==[1,2] and
                [f.n for f in proto.body.sub(1).fields]==[1],'unsupported text field')
        new=tx.add(2031,proto.body.put(1,field(1,fresh_uuid())),proto=proto)
        m=m.put(11,reference_table([(0,new)]))
    return tx.add(2001,m,refs_for(m),proto=r)


def clone_item(tx,oid,owner=None):
    """Copy independent drawables and labels. Reuse global styles and registered image data."""
    r=tx.current(oid)
    require(r.kind in (2011,3005) and len(r.payloads)==1,'choose a plain text box, shape or image')
    m=r.body
    path=draw_path(r.kind)
    base=m.sub(*path)
    known(base,(1,2,3,5,7,8,10,11,12,13))
    require(base.rid(2)==owner and base.sub(3).get(1)==5 and not base.get(5),
            'choose unlocked fixed objects with no text wrap')
    mapping={}
    for n in (10,11):
        key=base.rid(n)
        child=tx.current(key)
        require(child and child.kind==3097 and key not in mapping and child.payloads==(b'',) and
                not child.infos[0].packed(5) and not child.infos[0].packed(6),
                'choose objects without active titles or captions')
        mapping[key]=tx.add(3097,Message(),proto=child)
    updated=base.replace(2,[]).put(10,ref(mapping[base.rid(10)])).put(11,ref(mapping[base.rid(11)]))
    data=r.infos[0].packed(6)
    if r.kind==2011:
        known(m,(1,2,4,6))
        known(m.sub(1),(1,2,3,6))
        slot=m.rid(2)
        require(slot and slot==m.rid(4) and not data,'choose independent shape text')
        style=m.sub(1).rid(2)
        mapping[slot]=clone_story(tx,slot,3)
        m=m.put(2,ref(mapping[slot])).put(4,ref(mapping[slot]))
    else:
        known(m,(1,3,4,7,9,11,18,19))
        require(data==[m.rid(11)] and tx.d.media().get(data[0],{}).get('available'),
                'choose a single locally embedded image')
        style=m.rid(3)
    require(style and tx.current(style).kind in (2025,3016) and
            set(r.infos[0].packed(5))==set(mapping)|{style},'unexpected drawing owners')
    m=m.within(path,lambda _:updated)
    ids=[mapping.get(i,i) for i in r.infos[0].packed(5)]
    return tx.add(r.kind,m,ids,data=data,proto=r)


def copy_section(tx,source,uid,background,name):
    # Each page needs its own section, three independent variants, eighteen slot
    # stories and a private section layer. Never reuse a page UUID.
    proto=tx.current(source)
    m=proto.body
    known(m,(17,18,19,20,21,22,23,24,25,26,28,29,30))
    require(len(proto.payloads)==1 and not proto.infos[0].packed(6) and
            [m.get(k) for k in (17,18,19,20,21,22,28)]==[1,0,0,0,0,1,0] and
            set(proto.infos[0].packed(5))=={m.rid(k) for k in (23,24,25,29)},
            'use a page with ordinary section defaults')
    layer=tx.d.body(m.rid(29),10016)
    require(all(item.n==1 and tx.d.objects[Message(item.value).rid(2)].kind==3047 and
                not tx.d.body(Message(item.value).rid(2)).fields for item in layer.fields),
            'section layout contains objects')
    for n in (23,24,25):
        holder=tx.current(m.rid(n))
        b=holder.body
        old=b.refs(1)+b.refs(2)
        require(holder.kind==10143 and len(holder.payloads)==1 and len(b.all(1))==len(b.all(2))==3
                and len(set(old))==6 and set(holder.infos[0].packed(5))==set(old)
                and not holder.infos[0].packed(6) and
                all(x.n in (1,2) or (x.n==4 and n==23) for x in b.fields) and
                all(raw==ref(v) for k in (1,2) for raw,v in zip(b.all(k),b.refs(k))),
                'unrecognized running slots on a layout page')
        slots=[clone_story(tx,i,1) for i in old]
        b=b.replace(1,map(ref,slots[:3])).replace(2,map(ref,slots[3:]))
        if n==23:b=b.put(4,field(1,uid))
        m=m.put(n,ref(tx.add(10143,b,slots,proto=holder)))
    helper=tx.add(3047,Message())
    layer=tx.add(10016,Message().put(1,ref(0)+field(2,ref(helper))),[helper])
    m=m.put(29,ref(layer)).put(26,string(name,limit=120))
    m=m.replace(30,[background] if background else [])
    return tx.add(10011,m,[m.rid(k) for k in (23,24,25,29)],proto=proto)


def blank_or_copy(editor,op,sections):
    from .masters import assignments
    tx=editor.tx
    ids=[s['id'] for s in sections]
    after=num(op['after'],0,2**63-1,integer=True)
    require(after==0 or after in ids,'choose a section ID to insert after, or 0 to prepend')
    index=0 if not after else ids.index(after)+1
    masters=editor.model['masters']
    tags={}
    if op['op']=='layout_insert':
        fields(op,{'op','after','template','name','background'},{'op','after','template','name'})
        master=num(op['template'],1,2**63-1,integer=True)
        choice=next((m for m in masters if m['id']==master),None)
        require(choice and not choice.get('unmodeled_fill'),'choose a known template')
        items=sorted(choice['objects'],key=lambda x:x['order'])
        require([v['order'] for v in items]==list(range(len(items))) and
                len({v['tag'] for v in items})==len(items),'unexpected template order or duplicate tag')
        objects=[v['id'] for v in items]
        tags={v['id']:v['tag'] for v in items}
        background=field(1,paint(op['background'])) if 'background' in op else tx.d.body(master).get(6)
        owner=master
        source=ids[0]
    else:
        keys={'op','after','section','name'}
        fields(op,keys,keys)
        source=num(op['section'],1,2**63-1,integer=True)
        require(source in ids,'unknown layout section')
        page=ids.index(source)+1
        master=sections[page-1].get('template_id')
        objects=editor.model['fixed_pages'].get(page,[])
        tags={i:editor.model['objects'][i]['template_tag'] for i in objects
              if 'template_tag' in editor.model['objects'][i]}
        owner=None
        background=tx.d.body(source).get(30)
    require(len(objects)<=200 and len(set(objects))==len(objects),'choose up to 200 unique items per page')
    refs=assignments(tx.d,editor.model['document']['masters'])
    uids=[k for k,v in refs.items() if v==master and v]
    require(len(uids)==1 and uids[0],'expected a unique page template identity')
    new=copy_section(tx,source,uids[0],background,op['name'])
    copies=[clone_item(tx,key,owner) for key in objects]
    labels=[field(1,string(tags[k],limit=64))+field(2,ref(v))
            for k,v in zip(objects,copies) if k in tags]
    ids.insert(index,new)
    return ids,new,copies,labels


def retire_blank(editor,op,original):
    """Retire one proven empty sheet on the derivative. No hidden drawing or live field."""
    keys={'op','section','name'}
    fields(op,keys,keys)
    tx=editor.tx
    oid=num(op['section'],1,2**63-1,integer=True)
    require(len(original)>1 and oid in original and not editor.model['history'],
            'keep a page and remove only a section without history')
    idx=original.index(oid)
    section=editor.model['sections'][idx]
    m=tx.d.body(oid,10011)
    known(m,(17,18,19,20,21,22,23,24,25,26,28,29))
    require(section['name']==string(op['name'],limit=120) and
            idx+1 not in editor.model['fixed_pages'] and
            any(t['id']==section.get('template_id') and not t['objects'] and
                not t.get('background') and not t.get('unmodeled_fill') for t in editor.model['masters']) and
            [m.get(k) for k in (17,18,19,20,21,22,28)]==[1,0,0,0,0,1,0],
            'expected a named empty page with a blank template and no background')
    layer=m.rid(29)
    children=tx.d.body(layer,10016)
    require([f.n for f in children.fields]==[1] and
            [f.n for f in children.sub(1).fields]==[1,2] and children.sub(1).get(1)==0,
            'unknown section layer')
    helper=children.sub(1).rid(2)
    require(not tx.d.body(helper,3047).fields,'section layer is not empty')
    discard={oid,layer,helper}
    allowed={oid:{layer,*[m.rid(i) for i in (23,24,25)]},layer:{helper},helper:set()}
    for i in (23,24,25):
        block=m.rid(i)
        b=tx.d.body(block,10143)
        require(len(b.all(1))==len(b.all(2))==3 and len(b.all(4))==int(i==23) and
                all(f.n in (1,2,4) for f in b.fields) and
                all(raw==ref(v) for k in (1,2) for raw,v in zip(b.all(k),b.refs(k))),
                'inspect page running metadata in Pages')
        if i==23:require([f.n for f in b.sub(4).fields]==[1] and
                         [f.n for f in b.sub(4,1).fields]==[1,2],'unknown page assignment')
        discard.add(block)
        slots=b.refs(1)+b.refs(2)
        allowed[block]=set(slots)
        for story in slots:
            q=tx.d.body(story,2001)
            known(q,(1,2,5,6,7,10,14,24))
            require(q.get(1)==1 and q.rid(2)==tx.sheet and q.get(10)==1 and
                    all(len(q.sub(n).all(1))==1 for n in (5,6,7,14,24)),
                    'nonempty or unrecognized layout header or footer')
            allowed[story]=set(refs_for(q))
            discard.add(story)
    require(len(discard)==24,'shared page record')
    for key in discard:
        r=tx.current(key)
        require(tx.d.location[key]==tx.document and len(r.payloads)==1 and
                not r.infos[0].packed(6) and set(r.infos[0].packed(5))==allowed[key],
                'unrecognized page dependency')
    for key,r in tx.d.objects.items():
        if key in discard:continue
        for info in r.infos:
            via=discard.intersection(info.packed(5))
            require(not via or key==tx.root and via=={oid},'shared page record')
    require(not any(Message(k).get(2) in discard for c in tx.parts.values() for k in c.all(6)),
            'external reference to page')
    part=tx.parts[1]
    rows=[]
    seen=set()
    for raw in part.all(11):
        v=Message(raw)
        key=v.get(1)
        if key not in discard:
            rows.append(raw)
            continue
        require(key not in seen and [f.n for f in v.fields]==[1,2] and
                [f.n for f in v.sub(2).fields]==[1,2],'unexpected page identity data')
        seen.add(key)
    require(seen==discard-{layer},'unknown page identity set')
    tx.parts[1]=part.replace(11,rows)
    tx.consumed.update(discard)
    return [k for k in original if k!=oid]


def operation(editor,op):
    recent(editor.tx)
    tx=editor.tx
    model=editor.model
    doc=model['document']
    require(doc['mode']=='layout' and not doc['header_enabled'] and not doc['footer_enabled']
            and not model['threads'] and not doc['facing_pages'],
            'use independent layout pages without linked frames, running text or spreads')
    sections=model['sections']
    original=[s['id'] for s in sections]
    count=len(sections)
    require(count==len(set(original)) and count<=300 and all(k<=count for k in model['fixed_pages']),
            'unknown layout page map')
    body=tx.current(tx.root)
    m=body.body
    known(m,(1,2,3,5,6,7,10,12,14,17,24,28))
    require(plain(m)=='\x04'*(count-1) and m.get(1)==0 and m.rid(2)==tx.sheet and
            len(body.payloads)==1 and set(refs_for(m))==set(body.infos[0].packed(5)) and
            all(len(m.sub(n).all(1))<=1 for n in (6,7,12,14,24,28)) and
            bytes(m.sub(17))==bytes(reference_table(enumerate(original))),
            'unsupported structural layout story')
    style=runs_for(m,5)[0][1]
    def paragraphs(n):return reference_table((i,None if i else style) for i in range(n))
    require(style and bytes(m.sub(5))==bytes(paragraphs(count)),'unfamiliar layout paragraph markers')
    layer=tx.d.body(1).rid(3)
    stack=tx.d.body(1).rid(20)
    record=tx.current(layer)
    contents=record.body
    items={original[x.get(1)]:x for x in map(Message,contents.all(1))}
    require(record.kind==10010 and len(record.payloads)==1 and len(items)==len(contents.all(1))
            and all([f.n for f in x.fields].count(1)==1 and all(f.n in (1,4) for f in x.fields)
                    for x in items.values()),'unrecognized page layer')
    record_ids=None
    if op['op']=='layout_remove_blank':
        ids=retire_blank(editor,op,original)
        m=m.replace(3,['\x04'*(len(ids)-1)] if len(ids)>1 else []).put(5,paragraphs(len(ids)))
    elif op['op']=='page_order':
        keys={'op','from','to'}
        fields(op,keys,keys)
        ids=op['to']
        require(isinstance(ids,list) and isinstance(op['from'],list) and
                all(type(k) is int for k in ids+op['from']) and original==op['from'] and
                sorted(ids)==sorted(original) and ids!=original,'supply all current IDs and a changed permutation')
    else:
        ids,added,objects,tags=blank_or_copy(editor,op,sections)
        m=m.put(3,'\x04'*(len(ids)-1)).put(5,paragraphs(len(ids)))
        if tags:
            table=contents.sub(2)
            contents=contents.put(2,table.replace(1,table.all(1)+tags))
        if objects:
            items[added]=Message(ref(0)+b''.join(field(4,field(1,ref(k))) for k in objects))
            order=tx.current(stack)
            old=order.body.refs(1)
            require(order.kind==10015 and len(order.payloads)==1 and
                    set(old)==set(order.infos[0].packed(5)) and len(old)==len(set(old)),
                    'unsupported layer order')
            tx.update(stack,order.body.replace(1,order.body.all(1)+list(map(ref,objects))),refs=old+objects)
            record_ids=record.infos[0].packed(5)+objects
    rows=[items[k].put(1,i) for i,k in enumerate(ids) if k in items]
    final=contents.replace(1,rows)
    if bytes(final)!=bytes(record.body):
        tx.update(layer,final,refs=record_ids)
    put_story(tx,m.put(17,reference_table(enumerate(ids))),tx.root)
