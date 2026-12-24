# SPDX-License-Identifier: MPL-2.0
"""Reconcile one standard live contents object against its source paragraphs.

All offsets are UTF-16. Paragraph indices in 2052 are zero-based. Cached
page numbers are supplied by the caller when no prior entry exists.
"""
from .graph import source_records,record
from .object_edit import recent
from .styles import PARAGRAPH, LISTS, character, paragraph
from .text import (plain,runs_for,units,starts,reference_table,refs_for)
from .util import fields,require,num,string
from .wire import field,ref

ACTIONS=('contents_heading','contents_levels','contents_pages','contents_style')
SOURCE=[PARAGRAPH[s] for s in ('Heading','Heading 2','Heading 3')]
STYLES=[1732144,1732145,1732146]
NONE=LISTS['none']


def settings(proto,levels):
    rules=[field(1,ref(a))+field(2,ref(b))+field(3,1) for a,b in list(zip(SOURCE,STYLES))[:levels]]
    return proto.body.replace(3,rules),[i for pair in list(zip(SOURCE,STYLES))[:levels] for i in pair]


def right_tabs(style,width,leader=None):
    from .wire import scalar
    from .paragraphs import stops
    tabs=style.sub(1,12,25)
    require(len(tabs.all(1))==1 and tabs.sub(1).get(2)==2 and
            {f.n for f in tabs.sub(1).fields}<={1,2,3},'expected one right tab for the page label')
    tab=tabs.sub(1)
    current=scalar(tab.get(1))
    if width is not None and abs(current-width)<.001 and leader is None:return style
    if width is not None:require(abs(current-468)<.001,'custom TOC tab width requires Pages')
    stop=dict(at=width if width is not None else current,align='right',
              leader=leader if leader is not None else tab.string(3,''))
    return style.within((1,12),lambda m:m.put(25,stops([stop])))


def style_change(style,attributes):
    keys={'font','bold','italic','size','color','underline','strike','space_before',
          'space_after','first_indent','left_indent','leader'}
    require(fields(attributes,keys),'give at least one contents style attribute')
    if 'leader' in attributes:
        style=right_tabs(style,None,attributes['leader'])
    base=style.sub(1)
    c,p=base.sub(11),base.sub(12)
    new_char=character(c,attributes,base=c)
    new_para=paragraph(p,attributes)
    require([f.n for f in c.fields]==[f.n for f in new_char.fields] and
            [f.n for f in p.fields]==[f.n for f in new_para.fields],
            'custom style needs additional properties. Use Pages')
    return style.put(1,base.put(11,new_char).put(12,new_para))


def title(value):
    string(value,limit=200)
    require(value.strip()==value and '\t' not in value,'choose a plain heading without tabs or edge spaces')
    return value


def numbers(values,size):
    require(isinstance(values,list) and len(values)==size<=100,'give one page number per resulting entry in document order')
    for page in values:num(page,1,99999,integer=True)
    require(values==sorted(values),'use continuous decimal numbering in page order')
    return values


def headings(m,levels):
    from .edit import active
    value=plain(m)
    offsets=starts(value)
    raw=value.encode("utf-16-le")
    styles=runs_for(m,5)
    require([p for p,_ in styles]==offsets,'nonstandard paragraph index')
    result=[]
    sid=None
    for i,(at,style) in enumerate(styles):
        if style is not None:sid=style
        if sid not in SOURCE[:levels]:continue
        require(len(result)<100,'contents exceeds 100 entries')
        end=offsets[i+1]-1 if i+1<len(offsets) else len(raw)//2
        require(active(m,7,at)==NONE,'use Pages for numbered headings')
        result.append((i,at,sid,title(raw[2*at:2*end].decode("utf-16-le"))))
    require(1<=len(result)<=100,'use 1 to 100 matching headings')
    return result


def storage(src,items):
    """Reconstruct the represented fields only for the canonical standard cache."""
    chunks=[]
    para=[]
    attach=[]
    ranges=[]
    pos=0
    prev=None
    for sid,text,aid in items:
        style=STYLES[SOURCE.index(sid)]
        para.append((pos,style if style!=prev else None))
        prev=style
        label=pos+units(text)+1
        attach.append((label,aid))
        ranges.append(field(1,label)+field(2,1))
        pos=label+2
        chunks.append(text+'\t\ufffc')
    out=src.put(3,'\n'.join(chunks)).put(5,reference_table(para)).put(9,reference_table(attach))
    return out,ranges


def same(tx,oid,expected):
    actual=tx.current(oid)
    require(actual and tx.d.location[oid]==tx.document and actual.encode()==expected.encode(),
            'nonstandard or stale contents entry. Rebuild it in Pages')


def change(editor,op):
    from .edit import change_text
    keys={'op','object'}
    k=op['op']
    keys|={'contents_heading':{'paragraph_index','old','new'},'contents_levels':{'from','to'},
           'contents_pages':{'from','to'},'contents_style':{'level','attributes','scope'}}[k]
    fields(op,keys|({'pages'} if k=='contents_levels' else set()),keys)
    tx=editor.tx
    recent(tx)
    d=tx.d
    oid=num(op['object'],1,2**63-1,integer=True)
    obj=editor.drawable(oid,('contents',))
    require(len(d.of_kind(2240))==1 and obj['placement']=='inline' and obj['anchors'][0]['storage_id']==tx.root,
            'select one inline document-wide table of contents')
    bid,body=editor.storage({'storage':'body'})
    require(body.get(1)==0 and not editor.model['document'].get('vertical'),'use horizontal body text')
    src=source_records('46-contents.pages')
    proto=src[1732694]
    number=src[1732697]
    main=d.objects[oid]
    t=main.body
    cid=t.rid(2)
    cfg=d.body(cid,2051)
    sid=t.sub(1).rid(2)
    cache=d.body(sid,2001)
    entries=t.refs(3)
    levels=num(len(cfg.all(3)),1,3,integer=True)
    known,refs=settings(src[1732696],levels)
    require(t.get(5)==1 and t.sub(1).rid(4)==sid and cache.rid(2)==tx.sheet and
            bytes(cfg)==bytes(known) and d.objects[cid].infos[0].packed(5)==refs and
            {x.n for x in t.fields}=={1,2,3,4,5} and len(main.payloads)==1 and
            len(d.objects[sid].payloads)==len(d.objects[cid].payloads)==1 and
            d.location[oid]==d.location[sid]==d.location[cid]==tx.document,
            'choose a Standard TOC with built-in Heading levels')
    require(d.body(NONE,2023).sub(1).string(1)=='None','unsupported list style')
    for j,(a,b) in enumerate(zip(SOURCE,STYLES),1):
        require(d.body(a,2022).sub(1).string(1)==('Heading' if j==1 else f'Heading {j}') and
                d.body(b,2026).sub(1,1).string(1)==f'TOC Heading {j}' and
                d.body(b).sub(1,1).rid(5)==d.body(a).sub(1).rid(5)==tx.sheet,
                'use the standard Heading and TOC Heading styles')
    old=headings(body,levels)
    labels=runs_for(cache,9)
    require(len(entries)==len(old)==len(labels) and len(set(entries))==len(entries)
            and len(set(i for _,i in labels))==len(labels),'incomplete contents cache')
    owned={cid:oid,sid:oid,**{i:oid for i in entries},**{i:sid for _,i in labels}}
    owners={target:[] for target in owned}
    for r in d.objects.values():
        for info in r.infos:
            for target in info.packed(5):
                if target in owners:owners[target].append(r.oid)
    require(len(owned)==2+len(entries)+len(labels) and all(owners[k]==[v] for k,v in owned.items()),
            'shared contents setting, entry or page field')
    prev={}
    before=[]
    prior=[]
    for (i,_,style,text),eid,(_,aid) in zip(old,entries,labels,strict=True):
        page=d.body(eid,2052).get(2)
        entry=proto.body.put(1,i).put(2,page).put(4,text).put(5,ref(style))
        label=number.body.put(2,str(page))
        same(tx,eid,record(proto,entry,oid=eid,refs=[style,NONE]))
        same(tx,aid,record(number,label,oid=aid))
        prev[i]=(eid,aid,page)
        before.append((style,text,aid))
        prior.append(page)
    numbers(prior,len(prior))
    expected,ranges=storage(src[1732685].body,before)
    prior_refs=main.infos[0].packed(5)
    require(bytes(cache)==bytes(expected) and t.all(4)==ranges and
            prior_refs[-len(entries)-1:]==[*entries,cid] and d.objects[sid].infos[0].packed(5)==refs_for(cache),
            'unrecognized contents cache, ranges or dependencies')
    later=None
    target=levels
    if k=='contents_heading':
        j=num(op['paragraph_index'],0,2**31-1,integer=True)
        hit=next((x for x in old if x[0]==j),None)
        require(hit and hit[3]==op['old'],'heading index or title differs')
        body=change_text(body,dict(at=hit[1],old=hit[3],new=title(op['new'])))
        tx.update(bid,body)
    elif k=='contents_style':
        require(op['scope']=='document','a TOC style applies to every entry at this level')
        ident=STYLES[num(op['level'],1,levels,integer=True)-1]
        rec=d.objects[ident]
        require(len(rec.payloads)==1,'unsupported alternate style')
        updated=style_change(rec.body,op['attributes'])
        require(bytes(updated)!=bytes(rec.body),'contents style unchanged')
        tx.update(ident,updated)
        return
    elif k=='contents_pages':
        require(numbers(op['from'],len(prior))==prior and op['to']!=prior,'cached pages differ or unchanged')
        later=numbers(op['to'],len(prior))
    elif k=='contents_levels':
        require(num(op['from'],1,3,integer=True)==levels,'heading levels differ')
        target=num(op['to'],1,3,integer=True)
        require(target!=levels,'heading levels unchanged')
        cfg,refs=settings(src[1732696],target)
        tx.update(cid,cfg,refs=refs)
        if target>levels:
            margin=editor.model['document']['margins']
            width=editor.model['document']['size'][0]-margin['left']-margin['right']
            for style in STYLES[levels:target]:
                base=d.body(style)
                out=right_tabs(base,width)
                if bytes(out)!=bytes(base):tx.update(style,out)
    selected=headings(body,target)
    if 'pages' in op:later=numbers(op['pages'],len(selected))
    require(later or all(i in prev for i,*_ in selected),'supply pages for newly included headings')
    after=[]
    keep=[]
    for at,(i,_,style,text) in enumerate(selected):
        page=later[at] if later else prev[i][2]
        entry=proto.body.put(1,i).put(2,page).put(4,text).put(5,ref(style))
        label=number.body.put(2,str(page))
        if i in prev:
            eid,aid,_=prev.pop(i)
            if bytes(entry)!=bytes(d.body(eid)):tx.update(eid,entry)
            if bytes(label)!=bytes(d.body(aid)):tx.update(aid,label)
        else:
            eid=tx.add(2052,entry,[style,NONE],proto=proto)
            aid=tx.add(2010,label,proto=number)
        keep.append(eid)
        after.append((style,text,aid))
    for eid,aid,_ in prev.values():
        tx.consume_field(eid,oid,record(proto,d.body(eid),refs=d.objects[eid].infos[0].packed(5)))
        tx.consume_field(aid,sid,number)
    out,ranges=storage(cache,after)
    if bytes(out)!=bytes(cache):tx.update(sid,out,refs=refs_for(out))
    updated=t.replace(3,map(ref,keep)).replace(4,ranges)
    if bytes(updated)!=bytes(t):tx.update(oid,updated,refs=prior_refs[:-len(entries)-1]+keep+[cid])

