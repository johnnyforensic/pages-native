# SPDX-License-Identifier: MPL-2.0
"""Copy-on-write typography over a checked character range or several rich runs."""
from __future__ import annotations
from .styles import CHAR_OPTIONS,character
from .paragraphs import count
from .graph import source_records
from .drawing import FONTS
from .wire import Message,field,ref
from .util import fields,require,num,string
from .text import plain,runs_for,refs_for,units,entries,compact,reference_table,utf16slice
from .links import rewrite
from .object_edit import recent
from .graphemes import boundaries


def name(tx,style,*,allow_null=False):
    num(style,1,2**63-1,integer=True)
    record=tx.d.objects.get(style)
    require(record and record.kind==2021 and style in tx.d.body(tx.sheet,401).refs(1),
            'choose a registered character style')
    root=record.body.sub(1)
    require(root.rid(5)==tx.sheet and root.string(1) and root.string(2) and not root.rid(3)
            and root.string(2)!='character-style-hyperlink'
            and (allow_null or root.string(2)!='character-style-null'),'use a named non-link character style')
    return style


def validate_fallback(r):
    """Accept only the measured extra color/width message. Never drop a different one."""
    if len(r.payloads)==1:
        require(not r.infos[0].get(4) and not r.body.sub(11).get(44),'unknown character fallback')
        return
    template=source_records('80-two-letters.pages')[1733294]
    outline=r.body.sub(11,44)
    require(outline.get(1) and outline.get(2),'missing outline fields')
    expected=Message(template.payloads[1]).put(7,outline.get(1)).put(19,outline.get(2),5)
    require(len(r.payloads)==2 and r.payloads[1]==expected.raw and
            r.infos[0].all(4)==template.infos[0].all(4) and
            r.infos[1].raw==template.infos[1].put(3,len(expected.raw)).raw and r.header.get(3) in (None,1),
            'unsupported extra character-style message')


def layer(tx,origin,attrs):
    require(fields(attrs,CHAR_OPTIONS),'choose at least one character property')
    props=Message()
    if origin is None:
        parents=[r.oid for r in tx.d.of_kind(2021) if r.body.sub(1).string(2)=='character-style-null'
                 and r.body.sub(1).rid(5)==tx.sheet]
        require(len(parents)==1,'unknown default character parent')
        parent=name(tx,parents[0],allow_null=True)
    else:
        rec=tx.d.objects[origin]
        require(rec.kind==2021,'use a character style')
        root=rec.body.sub(1)
        if root.string(1):
            parent=name(tx,origin)
        else:
            parent=name(tx,root.rid(3),allow_null=True)
            props=rec.body.sub(11)
            require(root.raw==field(3,ref(parent))+field(4,1)+field(5,ref(tx.sheet))
                    and [f.n for f in rec.body.fields]==[1,10,11]
                    and rec.body.get(10) in (count(props,Message()),len(props.fields))
                    and not rec.infos[0].packed(6) and rec.infos[0].packed(5)==[parent]
                    and len({f.n for f in props.fields})==len(props.fields),
                    'unsupported local overrides, fill or style parent')
            validate_fallback(rec)
    if 'bold' in attrs or 'italic' in attrs:
        require(not props.get(5) or 'font' in attrs or
                any(props.string(5) in faces for faces in FONTS.values()),'choose a tested font for this face')
    new=character(props,attrs,base=props if props.get(5) else None)
    if 'caps' in attrs or 'uppercase' in attrs:
        if attrs.get('caps')!='title':new=new.replace(41,[])
    new=Message(b''.join(x.raw for x in sorted(new.fields,key=lambda x:x.n)))
    require({f.n:f.raw for f in props.fields}!={f.n:f.raw for f in new.fields},
            'no local formatting change')
    root=field(3,ref(parent))+field(4,1)+field(5,ref(tx.sheet))
    payload=Message().put(1,root).put(10,count(new,Message())).put(11,new)
    return tx.add_style(2021,payload,[parent],parent=parent)


def format_range(editor,op):
    from .edit import locate,active
    recent(editor.tx)
    needed={'op','storage','old','at','from'}
    fields(op,needed|{'to','attributes'},needed)
    require(('to' in op)^('attributes' in op),'supply new attributes or an exact target style')
    sid,m=editor.storage(op)
    num(op['at'],0,units(plain(m)),integer=True)
    a,b,_=locate(m,op['old'],op['at'])
    original=active(m,8,a)
    if op['from'] is not None:num(op['from'],1,2**63-1,integer=True)
    require(original==op['from'] and not any(active(m,k,a) for k in (11,18,28)),
            'current style differs or the selection includes a field or initial')
    tx=editor.tx
    if 'to' in op:
        target=name(tx,op['to']) if op['to'] is not None else None
        require(target!=original,'choose a different style')
    else:target=layer(tx,original,op['attributes'])
    result=rewrite(m,8,a,b,target)
    tx.update(sid,result,refs=refs_for(result))


def exact_runs(m,a,b):
    """Split just the selected characters. Keep fractional first and last runs."""
    from .edit import active
    text=plain(m)
    bounds=[a]+[p for p,_ in runs_for(m,8) if a<p<b]+[b]
    return [dict(text=utf16slice(text,x,y),style=active(m,8,x)) for x,y in zip(bounds,bounds[1:])]


def sequence(raw,new):
    require(isinstance(raw,list) and 1<=len(raw)<=512,'give 1–512 explicit text/style runs')
    for r in raw:
        fields(r,{'text','style','attributes'} if new else {'text','style'},{'text','style'})
        if r['style'] is not None:num(r['style'],1,2**63-1,integer=True)
        string(r['text'],soft=True)
    words=''.join(r['text'] for r in raw)
    require(len(words)<=100000,'rich selection too long')
    return words


def rich_text(editor,op):
    """Replace an explicit sequence in one paragraph. No field, link or initial migration."""
    from .edit import locate,active,change_text
    recent(editor.tx)
    keys={'op','storage','at','from','to'}
    fields(op,keys,keys)
    sid,m=editor.storage(op)
    tx=editor.tx
    text=plain(m)
    a=num(op['at'],0,units(text),integer=True)
    old=sequence(op['from'],False)
    new=sequence(op['to'],True)
    bare=m.put(8,b'')
    _,b,left=locate(bare,old,a)
    require(exact_runs(m,a,b)==op['from'] and not any(active(m,n,a) for n in (11,15,18,28)),
            'select the exact character runs outside a field, initial, bookmark or phonetic guide')
    require(len(m.all(8))<=1 and all(f.n==1 for f in m.sub(8).fields)
            and all([f.n for f in item.fields] in ([1],[1,2]) and
                    (item.get(2) is None or [f.n for f in item.sub(2).fields]==[1])
                    for item in entries(m,8)),'unknown character run data')
    allowed={entry['style'] for entry in op['from'] if entry['style']}
    for style in allowed:
        record=tx.d.objects[style]
        root=record.body.sub(1)
        require(record.kind==2021 and root.rid(5)==tx.sheet and root.string(2)!='character-style-hyperlink',
                'unrecognized or link-specific character style')
    if old!=new:
        bare=change_text(bare,dict(at=a,old=old,new=new))
    dest=plain(bare)
    require(units(dest)<=2_000_000,'story too long')
    result=[(p,s) for p,s in runs_for(m,8) if p<a] or ([(0,None)] if a>0 else [])
    offsets=[left]
    pos=a
    cache={}
    for piece in op['to']:
        style=piece['style']
        if style is not None and style not in allowed:name(tx,style)
        if 'attributes' in piece:
            import json
            key=style,json.dumps(piece['attributes'],sort_keys=True)
            if key not in cache:cache[key]=layer(tx,style,piece['attributes'])
            style=cache[key]
        result.append((pos,style))
        pos+=units(piece['text'])
        offsets.append(offsets[-1]+len(piece['text']))
    require(boundaries(dest,offsets),'the proposed styles split a composed character')
    if b<units(text) or any(p==b for p,_ in runs_for(m,8)):result.append((pos,active(m,8,b)))
    result.extend((p+pos-b,s) for p,s in runs_for(m,8) if p>b)
    result=compact(result)
    out=bare.put(8,reference_table(result)) if any(s for _,s in result) else bare.replace(8,[])
    require(old!=new or exact_runs(m,a,b)!=exact_runs(out,a,pos),'unchanged text and character styles')
    tx.update(sid,out,refs=refs_for(out))
