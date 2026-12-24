# SPDX-License-Identifier: MPL-2.0
"""Insert, move and retire independently owned native note anchors."""
from .edit import active
from .graph import prototype,record
from .graphemes import boundary
from .object_edit import recent
from .story import make_note,put_story
from .styles import Styles
from .text import (RUNS,plain,units,utf16slice,starts,reference_table,refs_for,
                   entries,runs_for,compact,offsets,SPECIAL)
from .util import fields,require,num,string
from .wire import Message,ref,field


def family(tx):
    for k,kind,identifier in ((1731539,2021,'character-style-null'),(1731522,2022,'text-31-paragraphstyle'),
                              (1731481,2023,'text-0-liststyle-None')):
        root=tx.d.body(k,kind).sub(1)
        require(root.rid(5)==tx.sheet and root.string(2,'').startswith(identifier),
                'select a Blank-family document with standard note and body styles')
    require(not tx.d.of_kind(2005) and tx.d.location[tx.root]==tx.document,
            'use Pages for alternate body storage')


def marker_style(tx):
    m=Message().put(1,field(3,ref(1731539))+field(4,1)+field(5,ref(tx.sheet)))
    return m.put(10,1).put(11,field(10,1))


def styles(tx):
    instance=Styles(tx,{})
    target=marker_style(tx)
    known=tx.d.body(tx.sheet).refs(1)
    for r in tx.d.of_kind(2021):
        if (r.oid in known and len(r.payloads)==1 and bytes(r.body)==bytes(target)
                and r.infos[0].packed(5)==[1731539] and not r.infos[0].packed(6)):
            instance.overrides[bytes(target.sub(11))]=r.oid
            break
    return instance


def verify_markers(m):
    text=plain(m)
    marker=[pos for pos,c in offsets(text) if c=='\x0e']
    refs=runs_for(m,16)
    require(marker==[pos for pos,_ in refs] and len(set(k for _,k in refs))==len(refs)
            and all(k for _,k in refs) and [pos for pos,_ in runs_for(m,5)]==starts(text),
            'nonstandard note or paragraph boundaries')
    for n in (8,16):
        require(bytes(m.sub(n))==bytes(reference_table(runs_for(m,n))),
                'character or note extensions require native editing')


def shift(m,pos,delta):
    for n in RUNS:
        if n in (8,16) or not m.get(n):continue
        adjusted=[]
        for row in entries(m,n):
            old=row.get(1)
            require(old!=pos,'choose a point away from other run boundaries')
            if old>pos:row=row.put(1,old+delta)
            adjusted.append(row)
        m=m.put(n,m.sub(n).replace(1,adjusted))
    return m


def runs(m,n,items):
    if not items or (n==8 and items==[(0,None)]):return m.replace(n,[])
    return m.put(n,reference_table(items))


def insert(m,pos,after,oid,style):
    text=plain(m)
    length=units(text)
    num(pos,1,length,integer=True)
    prefix=utf16slice(text,0,pos)
    left=len(prefix)
    require(prefix.endswith(string(after,limit=400)) and prefix[-1] not in SPECIAL+'\n\u2028\u2029\t'
            and boundary(text,left) and length<2_000_000,'choose an exact preceding phrase ending at a character boundary')
    require(all(not active(m,n,where) for n in (8,11,15,18,28) for where in (pos-1,pos))
            and all(offset!=pos for n in (8,16) for offset,_ in runs_for(m,n)),
            'position the note within plain text outside formatting and field boundaries')
    changed=shift(m,pos,1).put(3,prefix+'\x0e'+text[left:])
    chars=[(p+int(p>=pos),k) for p,k in runs_for(m,8)] or [(0,None)]
    chars.append((pos,style))
    if pos!=length:chars.append((pos+1,None))
    changed=runs(changed,8,sorted(chars))
    notes=[(p+int(p>=pos),k) for p,k in runs_for(m,16)]+[(pos,oid)]
    return runs(changed,16,sorted(notes))


def detach(tx,m,pos,oid):
    text=plain(m)
    num(pos,1,units(text)-1,integer=True)
    notes=runs_for(m,16)
    require((pos,oid) in notes and utf16slice(text,pos,pos+1)=='\x0e','note anchor differs')
    chars=runs_for(m,8)
    style=active(m,8,pos)
    require(style and (pos,style) in chars and not active(m,8,pos-1) and
            bytes(tx.d.body(style,2021))==bytes(marker_style(tx)) and
            (pos+1==units(text) or (pos+1,None) in chars),
            'move or remove an isolated standard note marker')
    prefix=utf16slice(text,0,pos)
    updated=prefix+utf16slice(text,pos+1)
    require(boundary(updated,len(prefix)) and prefix[-1] not in SPECIAL+'\n\u2028\u2029\t',
            'note removal may merge characters or markers')
    changed=shift(m,pos,-1).put(3,updated)
    remaining=[(p-int(p>pos),k) for p,k in chars if p not in (pos,pos+1)]
    require(remaining==compact(remaining),'unexpected character boundaries after detaching')
    changed=runs(changed,8,remaining)
    changed=runs(changed,16,[(p-int(p>pos),k) for p,k in notes if k!=oid])
    return changed,style


def exclusive(tx,oid,owner,kind,expected,refs):
    d=tx.d
    r=d.objects[oid]
    require(r.kind==kind and d.location[oid]==tx.document and len(r.payloads)==1 and
            r.encode()==record(prototype(kind),expected,oid=oid,refs=refs).encode(),
            'nonstandard note content or metadata requires Pages')
    require([v.oid for v in d.objects.values() if any(oid in i.packed(5) for i in v.infos)]==[owner],
            'note record has a second owner')
    require(not any(Message(e).get(2,Message(e).get(1))==oid for part in tx.parts.values() for e in part.all(6)),
            'note has an external component reference')


def retire(tx,oid,style,old):
    """Remove the three named records only after checking their complete content."""
    from .text import data_table
    reference=tx.d.body(oid,2008)
    sid=reference.rid(2)
    exclusive(tx,oid,tx.root,2008,Message().put(1,b'').put(2,ref(sid)),[sid])
    story=tx.d.body(sid,2001)
    points=runs_for(story,9)
    require(len(points)==1 and points[0][0]==0,'expected a single note label')
    label=points[0][1]
    exclusive(tx,label,sid,2004,Message().put(1,b'').put(2,2),[])
    text='\ufffc '+string(old,limit=12000)
    require(text==plain(story),'the entire plain note text must match')
    zero=data_table([(0,0,0)])
    expected=(Message().put(1,2).put(2,ref(tx.sheet)).put(3,text)
              .put(5,reference_table([(0,1731522)])).put(6,zero)
              .put(7,reference_table([(0,1731481)])).put(8,reference_table([(0,style),(1,None)]))
              .put(9,reference_table([(0,label)])).put(10,1).put(14,zero))
    for key in (19,20):
        if story.get(key):
            require(all(f.n==1 for f in story.sub(key).fields) and
                    all([f.n for f in e.fields] in ([1],[1,2]) and len(e.string(2,''))<64
                        for e in entries(story,key)),'unusual language metadata')
            expected=expected.put(key,story.sub(key))
    expected=expected.put(24,zero)
    exclusive(tx,sid,oid,2001,expected,refs_for(expected))
    ids={oid,sid,label}
    pairs=[(part,Message(row)) for part,p in tx.parts.items() for row in p.all(11) if Message(row).get(1) in ids]
    require(len(pairs)==1 and pairs[0][0]==1 and pairs[0][1].get(1)==sid and
            [f.n for f in pairs[0][1].fields]==[1,2] and [f.n for f in pairs[0][1].sub(2).fields]==[1,2],
            'ambiguous note identity')
    main=tx.parts[1]
    tx.parts[1]=main.replace(11,[row for row in main.all(11) if Message(row).get(1)!=sid])
    tx.consumed.update(ids)


def change(editor,op):
    tx=editor.tx
    recent(tx)
    family(tx)
    action=op['op']
    keys={'op','storage','at'}|{'add_note':{'after','text'},'remove_note':{'note','old'},
                               'move_note':{'note','to','after'}}[action]
    fields(op,keys,keys)
    sid,m=editor.storage(op)
    doc=editor.model['document']
    require(sid==tx.root and m.get(1)==0 and not doc.get('vertical') and doc['notes'].get('placement') in
            ('footnote','section','document'),'choose a standard horizontal word-processing body')
    verify_markers(m)
    pos=op['at']
    if action=='add_note':
        st=styles(tx)
        mark=st.character(superscript=True)
        oid=make_note(st,mark,op['text'])
        out=insert(m,pos,op['after'],oid,mark)
    else:
        oid=num(op['note'],1,2**63-1,integer=True)
        out,mark=detach(tx,m,pos,oid)
        target=tx.d.body(oid,2008).rid(2)
        require(tx.d.body(target,2001).get(1)==2,'unknown note type')
        if action=='remove_note':
            require(doc['notes']['placement']!='document' or len(runs_for(m,16))>1,
                    'remove the last document endnote and terminal section together in Pages')
            retire(tx,oid,mark,op['old'])
        else:
            dest=num(op['to'],1,units(plain(m)),integer=True)
            require(dest not in (pos,pos+1),'note position unchanged')
            out=insert(out,dest-int(dest>pos),op['after'],oid,mark)
    verify_markers(out)
    require(plain(m).replace('\x0e','')==plain(out).replace('\x0e',''),'body text drift')
    put_story(tx,out,sid)

