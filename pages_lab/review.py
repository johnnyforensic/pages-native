# SPDX-License-Identifier: MPL-2.0
"""Recover review annotations without editing identity, authorship or history."""
from __future__ import annotations
from datetime import datetime,timezone,timedelta
from collections import defaultdict
from .wire import Message,scalar
from .util import require
from .text import spans,units,plain,utf16slice,OBJECT_RUNS


def stamp(m):
    seconds=scalar(m.get(1))
    if seconds is not None and -60_000_000_000<seconds<200_000_000_000:
        return (datetime(2001,1,1,tzinfo=timezone.utc)+timedelta(seconds=seconds)).isoformat()


def identity(m):
    a,b=m.get(1),m.get(2)
    if type(a) is int and type(b) is int:
        return '%016X%016X'%(a,b)


def options(d):
    """The last saved Mac view. The live switch can change before another save."""
    rows=d.of_kind(10133)
    if len(rows)!=1:return dict(paused=None,display='unknown')
    m=rows[0].body
    display={(1,1):'markup',(1,0):'markup-without-deletions',(0,0):'final'}
    return dict(paused=bool(m.get(28)) if m.get(28) in (0,1) else None,
                display=display.get((m.get(26),m.get(27)),'unknown'))


def comments(d):
    result={}
    parents=defaultdict(list)
    for r in d.of_kind(3056):
        m=r.body
        replies=m.refs(4)
        for child in replies:parents[child].append(r.oid)
        row=dict(id=r.oid,text=m.string(1,''),time_utc=stamp(m.sub(2)),author_id=m.rid(3),
                 replies=replies,thread_token=identity(m.sub(5)))
        extra=sorted({f.n for f in m.fields}-{1,2,3,4,5})
        if extra:row['other_fields']=extra
        result[r.oid]=row
    for oid,row in result.items():
        row['parents']=parents[oid]
    parents.clear()
    if result:
        for r in d.objects.values():
            if r.kind==3056:continue
            for info in r.infos:
                for oid in info.packed(5):
                    if oid in result:parents[oid].append(dict(id=r.oid,type=r.kind))
        for oid,row in result.items():row['owners']=parents[oid]
    return result


def conversation(messages,oid):
    """Walk directed replies without assuming a particular display ordering."""
    queue=[(0,oid)]
    seen=set()
    while queue:
        depth,i=queue.pop()
        if i in seen or i not in messages:continue
        row=messages[i]
        seen.add(i)
        yield depth,row
        queue.extend((depth+1,k) for k in reversed(row['replies']))


def annotation(d,oid,row):
    item=d.objects.get(oid)
    if item and item.kind==2013:
        target=item.body.rid(1)
        row['anchor_token']=item.body.string(2)
        if target in d.objects and d.objects[target].kind==3056:
            row['comment_id']=target
            row['comment']=d.body(target).string(1,'')
    elif item and item.kind==2060:
        m=item.body
        change=m.rid(2)
        row.update(change_group=change,change_code=m.get(1),time_utc=stamp(m.sub(3)),
                   change_token=m.string(4))
        if change in d.objects and d.objects[change].kind==2062:
            row['author_id']=d.body(change).rid(2)
    else:row['unmodeled']=True


def ranges(d):
    result=[]
    for r in d.of_kind(2001):
        m=r.body
        if not any(m.get(n) for n in (21,22,23,25)):continue
        text=plain(m)
        length=units(text)
        seen=set()
        def add(n,start,end,oid):
            require(type(start) is int and type(end) is int and 0<=start<=end<=length,
                    'invalid review anchor')
            key=(start,end,oid)
            if n==25 and key in seen:return
            seen.add(key)
            row=dict(storage_id=r.oid,start=start,end=end,ref=oid,table=n,
                     action=OBJECT_RUNS[n] if n!=25 else 'comment',text=utf16slice(text,start,end))
            annotation(d,oid,row)
            result.append(row)
        for n in (21,22,23):
            for start,end,oid in spans(m,n,length):add(n,start,end,oid)
        for entry in map(Message,m.sub(25).all(1)):
            anchor=entry.sub(1)
            start,size=anchor.get(1),anchor.get(2)
            oid=entry.rid(2)
            require(isinstance(start,int) and isinstance(size,int) and oid,
                    'unfamiliar comment anchor table')
            add(25,start,start+size,oid)
    return result


def write_review(model,output,label):
    seen=set()
    def list_thread(i,root=False):
        for depth,m in conversation(model['comments'],i):
            if m['id'] in seen:continue
            seen.add(m['id'])
            if not depth and not root:continue
            role='Reply' if depth else 'Comment'
            output.append('  '*min(depth,4)+label(role,m['id'])+' '+m['text'])
    for row in model['review']:
        output.append(label(row['action'],row['ref'])+' '+row['text']+
                      (' — '+row['comment'] if row.get('comment') else ''))
        if row.get('comment_id'):list_thread(row['comment_id'])
    for m in model['comments'].values():
        if m['id'] not in seen and not m['parents']:list_thread(m['id'],True)
    for k in model['comments']:
        if k not in seen:list_thread(k,True)

