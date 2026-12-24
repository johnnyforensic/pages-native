# SPDX-License-Identifier: MPL-2.0
"""Pages linked text boxes. Thread order and paint order are distinct.

A thread owns one story. Only its first member points at the shared text.
Every member retains its own *empty* storage and a weak link to the thread.
Keep the latter out of MessageInfo.5 in both directions.
"""
from __future__ import annotations
from .wire import Message,ref
from .util import require,fields,num,flag
from .graph import source_records,packed
from .story import shape_story,put_story
from .groups import check_ids

SEED='327-thread-three.pages'

def describe(d,objects):
    result={}
    for record in d.of_kind(2410):
        m=record.body
        ids=m.refs(2)
        entry=dict(id=record.oid,storage_id=m.rid(1),frames=ids,number=m.get(3))
        result[record.oid]=entry
        for j,k in enumerate(ids,1):
            box=objects.get(k)
            if box and box.get('thread_id')==record.oid:
                box.update(thread_position=j,thread_size=len(ids),thread_storage_id=entry['storage_id'])
    return result


def check(d,m):
    threads=m['threads']
    linked={k for k,o in m['objects'].items() if 'thread_id' in o}
    if not threads and not linked:return
    manager=d.body(1).rid(47)
    registry=d.body(manager,2411)
    ids=registry.refs(1)
    require(set(ids)==set(threads)==set(d.objects[manager].infos[0].packed(5)) and
            len(ids)==len(threads),'thread registry does not match the document')
    seen=set()
    used=set()
    for k,t in threads.items():
        frames=t['frames']
        sid=t['storage_id']
        require(frames and sid in m['stories'] and sid not in used and
                d.objects[k].infos[0].packed(5)==[sid],'missing or shared thread storage')
        used.add(sid)
        previous=0
        locks=set()
        for j,oid in enumerate(frames):
            o=m['objects'].get(oid,{})
            require(oid not in seen and o.get('thread_id')==k and o.get('kind')=='textbox'
                    and o['placement']=='fixed' and len(o['pages'])==1,
                    'invalid thread member or placement')
            seen.add(oid)
            local=o.get('local_storage_id')
            require(local not in used and local in m['stories'] and not m['stories'][local]['text']
                    and o['storage_id']==(sid if j==0 else local),'unexpected linked box story')
            used.add(local)
            require(previous<=o['pages'][0],'thread cannot flow to an earlier page')
            previous=o['pages'][0]
            locks.add(o['locked'])
            strong=d.objects[oid].infos[0].packed(5)
            require(k not in strong and local in strong and (sid in strong)==(j==0),
                    'invalid ownership for linked box')
        require(len(locks)==1,'thread has inconsistent object locks')
    require(seen==linked,'unregistered linked box')


def register(tx,tid,sid,members):
    mid=tx.current(1).body.rid(47)
    manager=tx.current(mid)
    require(manager and manager.kind==2411 and len(manager.payloads)==1,'missing thread registry')
    m=manager.body
    previous=m.refs(1)
    index=m.get(2)
    require({f.n for f in m.fields}<={1,2} and previous==manager.infos[0].packed(5)
            and index==len(previous) and
            [tx.current(i).body.get(3) for i in previous]==list(range(index)),
            'use Pages for a nonsequential thread registry')
    ids=previous+[tid]
    tx.update(mid,m.replace(1,map(ref,ids)).put(2,index+1),refs=ids)
    body=Message().put(1,ref(sid)).replace(2,map(ref,members)).put(3,index)
    tx.add(2410,body,[sid],oid=tid,proto=source_records(SEED)[1733726])


def build(drawings,spec,page_limit):
    fields(spec,{'kind','frames','blocks','text','style','locked'},{'kind','frames'})
    frames=spec['frames']
    require(isinstance(frames,list) and 1<=len(frames)<=256,'use 1 to 256 frames per thread')
    require(('blocks' in spec)^('text' in spec) and ('style' not in spec or 'text' in spec),
            'a thread needs blocks or styled text')
    locked=flag(spec.get('locked',False))
    blocks=spec.get('blocks',[{'text':spec.get('text'),'style':spec.get('style','Body')}])
    tx=drawings.tx
    story=shape_story(drawings.styles,blocks)
    require(story.get(3),'a thread needs nonempty text')
    sid=put_story(tx,story)
    tid=tx.alloc()
    members=[]
    previous=1
    for f in frames:
        fields(f,{'box','page','insets','fill','effects','alt'},{'box'})
        page=num(f.get('page',1),previous,page_limit,integer=True)
        previous=page
        from .util import box_of
        item=dict(f,kind='textbox',text='',locked=locked)
        oid=drawings.shape(item,box_of(f['box'],drawings.canvas),linked=(tid,None if members else sid))
        drawings.fixed[page].append(oid)
        members.append(oid)
    register(tx,tid,sid,members)


def linked_shape(m,refs,tid,shared):
    # Borrow just the linked-box descriptor. Do not transplant any object IDs.
    exemplar=source_records(SEED)[1733006]
    m=m.put(3,ref(tid))
    if shared:m=m.put(2,ref(shared))
    return exemplar,m,refs+([shared] if shared else [])


def editable(editor,oid):
    obj=editor.model['objects'][oid]
    require(obj.get('thread_id') in editor.model['threads'] and
            'thread_position' in obj,'unresolved thread')
    t=editor.model['threads'][obj['thread_id']]
    for i in t['frames']:
        box=editor.model['objects'][i]
        require(box['placement']=='fixed' and not box.get('parent') and
                not editor.tx.current(i).body.sub(1,1).get(5),
                'choose an unlocked thread of page-fixed boxes')
    return t


def write_member(tx,oid,tid,local,shared):
    r=tx.current(oid)
    m=r.body
    info=r.infos[0]
    donor=source_records(SEED)[1733006]
    from .graph import prototype
    simple=prototype(2011,1737943).infos[0].all(4)
    linked=donor.infos[0].all(4)
    require(info.all(4)==(linked if m.rid(3) else simple) and
            {f.n for f in m.fields}<=set((1,2,3,4,6)) and m.get(6)==1,
            'use Pages for nonstandard textbox metadata')
    old_refs=[m.sub(1,1).rid(11),m.sub(1,1).rid(10),m.sub(1).rid(2)]
    require(set(info.packed(5))==set(old_refs+[m.rid(4),m.rid(2)]),
            'unmodeled textbox references')
    new=packed(info.replace(4,linked if tid else simple),5,old_refs+[local,shared or local])
    body=m.put(4,ref(local)).put(2,ref(shared or local)).replace(3,[ref(tid)] if tid else [])
    tx.changed[oid]=r.changed(body,info=new)


def change(editor,op):
    """Build, reorder, extend, shorten or lock a thread without dropping storage."""
    from .object_edit import recent
    from .text import plain
    tx=editor.tx
    recent(tx)
    keys={'op','thread','from','to','storage'}
    fields(op,keys,keys)
    tid=op['thread']
    sid=num(op['storage'],1,2**63-1,integer=True)
    old=check_ids(op['from'])
    if tid is None:
        require(not old and op['op']=='thread','expected an empty prior order for a new thread')
    else:
        t=editor.model['threads'].get(num(tid,1,2**63-1,integer=True))
        require(t and old==t['frames'] and sid==t['storage_id'],'thread order or story changed')
        editable(editor,old[0])
    if op['op']=='thread_lock':
        require(op['to'] is True,'lock the entire thread or use Unlock in Pages')
        for oid in old:
            r=tx.current(oid)
            tx.update(oid,r.body.within((1,1),lambda x:x.put(5,1)))
        return
    ids=check_ids(op['to'])
    require(1<=len(ids)<=256 and ids!=old,'supply a new reading order. Unlink the last box in Pages')
    require(not old or set(old)&set(ids),'keep at least one original frame')
    previous=1
    local={}
    for oid in dict.fromkeys(ids+old):
        o=editor.drawable(oid,('textbox',),fixed=True)
        require(not o.get('angle') and o.get('flags')==3 and not o.get('title') and not o.get('caption')
                and not o.get('template_id') and not o.get('template_tag'),
                'choose plain, unrotated text frames')
        if oid in ids:
            page=o['pages'][0]
            require(page>=previous,'keep page order in a thread')
            previous=page
        if oid in old:
            local[oid]=o['local_storage_id']
            continue
        r=tx.current(oid)
        active=r.body.rid(2)
        require(not r.body.rid(3) and active==r.body.rid(4) and editor.owners[active]==[oid],
                'only attach independent text boxes')
        _,text=editor.storage({'storage':active})
        if not old and oid==ids[0]:
            require(active==sid and plain(text),'first frame must contain the supplied story')
            # Allocate a private empty local story; retain the original, styled text verbatim.
            from .text import reference_table,data_table
            para=text.sub(5).all(1)
            require(para and Message(para[0]).rid(2),'missing first paragraph style')
            blank=Message().put(2,ref(tx.sheet)).put(5,reference_table([(0,Message(para[0]).rid(2))]))
            for n in (6,14,24):blank=blank.put(n,data_table([(0,0,0)]))
            blank=blank.put(7,reference_table([(0,1731481)])).put(10,1).put(28,reference_table([(0,None)]))
            require(1731481 in tx.d.objects and tx.d.objects[1731481].kind==2023 and
                    tx.d.body(1731481).sub(1).string(1)=='None','choose a tested text stylesheet')
            local[oid]=put_story(tx,blank)
        else:
            require(not plain(text) and not any(text.get(n) for n in (8,9,11,15,16)),
                    'merge populated frames or clear placeholders explicitly in Pages')
            local[oid]=active
    if not old:
        tid=tx.alloc()
        register(tx,tid,sid,ids)
    else:
        r=tx.current(tid)
        require({f.n for f in r.body.fields}=={1,2,3} and r.body.all(2)==list(map(ref,old)),
                'unmodeled thread data')
        tx.update(tid,r.body.replace(2,map(ref,ids)))
    for oid in local:
        write_member(tx,oid,tid if oid in ids else None,local[oid],sid if oid==ids[0] else None)

