# SPDX-License-Identifier: MPL-2.0
"""Running slot inventory and bounded edits for native page number attachments."""
from collections import defaultdict
import re
from .graph import prototype
from .object_edit import recent
from .pagination import page_field,format_name,FORMATS
from .story import SLOTS,put_story
from .text import plain,offsets,runs_for,units,reference_table,entries,refs_for
from .util import fields,require,num,string,enum,flag
from .wire import Message,ref

TOKENS={'page':'{page}','pages':'{pages}'}
REGIONS={'header':2,'footer':3}


def inspect_slot(m,story):
    text=plain(story)
    require(not any(t in text for t in TOKENS.values()),'ambiguous literal page token')
    refs=runs_for(story,9)
    require(not refs or bytes(story.sub(9))==bytes(reference_table(refs)),'extra attachment attributes')
    require([i for i,ch in offsets(text) if ch=='\ufffc']==[i for i,_ in refs],
            'unrecognized field offsets')
    items=[]
    for pos,oid in refs:
        f=m.objects[oid]
        mode=format_name(f.body)
        total=f.body.sub(1).get(2)
        require(f.kind==2043 and mode in FORMATS and total in (0,1) and
                bytes(page_field(total,mode))==bytes(f.body),'choose text and page-number fields only')
        items.append(dict(at=pos,id=oid,kind='pages' if total else 'page',number_format=mode))
    by_pos={x['at']:TOKENS[x['kind']] for x in items}
    return ''.join(by_pos.get(i,ch) for i,ch in offsets(text)),items


def owners(parts):
    owner=None
    result=defaultdict(list)
    for section in parts:
        if owner is None or not section['pagination']['match_previous']:owner=section['id']
        result[owner].append(section['id'])
    return result


def inspect_drawings(d,story,sid):
    """Read drawing roles independently of editable text and page-field templates."""
    from .read import drawable
    result=[]
    for pos,key in runs_for(story,9):
        f=d.objects.get(key)
        if not f or f.kind!=2003:continue
        oid=f.body.rid(1)
        o=drawable(d,oid)
        if o.get('wrap_code')!=0 or o.get('parent')!=sid:continue
        data={k:o[k] for k in ('kind','box','assets','description','style_id') if k in o}
        result.append(dict(at=pos,attachment=key,object=oid,**data))
    return result


def inventory(d):
    from .read import doc_settings,sections
    settings=doc_settings(d)
    parts=sections(d)
    scopes=owners(parts)
    output=[]
    for part in parts:
        sid=part['id']
        slots=[]
        for variant,v in part['variants'].items():
            for name in REGIONS:
                for slot,oid in zip(SLOTS,v[name]):
                    s=d.body(oid,2001)
                    entry=dict(storage=oid,slot=slot,region=name,variant=int(variant))
                    styles=runs_for(s,5)
                    if len(styles)==1:entry['style']=styles[0][1]
                    try:entry['template'],entry['fields']=inspect_slot(d,s)
                    except (KeyError,ValueError,TypeError):
                        entry['unmodeled']=True
                        try:
                            drawings=inspect_drawings(d,s,oid)
                            if drawings:entry['inline_objects']=drawings
                        except (KeyError,ValueError,TypeError):pass
                    slots.append(entry)
        owner=next(k for k,ids in scopes.items() if sid in ids)
        output.append(dict(id=sid,name=part['name'],owner=owner,scope=scopes.get(sid,[]),
                           pagination=part['pagination'],first_page_variant_code=part['settings']['18'],slots=slots))
    return dict(mode=settings['mode'],enabled={k:settings[k+'_enabled'] for k in REGIONS},sections=output)


def visibility(editor,op):
    keys={'op','from','to'}
    fields(op,keys,keys)
    before=fields(op['from'],REGIONS)
    after=fields(op['to'],REGIONS)
    require(before and before.keys()==after.keys(),'supply matching visibility keys')
    tx=editor.tx
    settings=tx.current(1).body.rid(7)
    props=tx.current(settings).body
    doc=editor.model['document']
    for name,old in before.items():
        key=REGIONS[name]
        target=flag(after[name])
        require(flag(old)!=target and props.get(key)==int(old),'unexpected running matter state')
        if target:
            margins=doc['margins']
            edge='top' if name=='header' else 'bottom'
            require(margins[name]+14<=margins[edge],'make space between the slot and the body first')
        else:
            for s in editor.model['sections']:
                for v in s['variants'].values():
                    for oid in v[name]:
                        m=tx.current(oid).body
                        require(not plain(m) and not m.get(9),'clear every slot first, including hidden variants')
        props=props.put(key,int(target))
    tx.update(settings,props)


def change(editor,op):
    tx=editor.tx
    recent(tx)
    model=editor.model
    doc=model['document']
    require(doc['mode']=='flow' or (doc['mode']=='layout' and not doc['facing_pages'] and
            all(s['settings']['18']==0 and not s['pagination']['different_sides']
                and not s['pagination']['hide_first'] for s in model['sections'])),
            'use ordinary layout pages or word processing for running matter')
    if op['op']=='running_enabled':
        visibility(editor,op)
        return
    keys={'op','storage','from','to','scope'}
    fields(op,keys|{'style','number_format'},keys)
    oid,m=editor.storage(op)
    require(m.get(1)==1 and oid not in tx.changed,'edit each header or footer slot only once')
    locations=[(s,v,region) for s in model['sections'] for v,block in s['variants'].items()
               for region in REGIONS if oid in block[region]]
    require(len(locations)==1,'ambiguous running slot')
    part,variant,name=locations[0]
    actual=owners(model['sections']).get(part['id'])
    scope=op['scope']
    require(actual and isinstance(scope,list) and all(type(x) is int for x in scope)
            and scope==actual,'use the owning section and list its complete inherited scope')
    require(variant=='25' or (variant=='24' and doc['facing_pages'] and part['pagination']['different_sides'])
            or (variant=='23' and part['settings']['18']==1 and not part['pagination']['hide_first'] and
                doc['mode']=='flow' and not doc['facing_pages']),
            'choose the ordinary or active first-page or left-side variant')
    require(tx.current(tx.current(1).body.rid(7)).body.get(REGIONS[name])==1,
            'enable the document header or footer first')
    require(all(f.n in (1,2,3,5,6,7,9,10,14,19,24) for f in m.fields) and
            all(len(entries(m,n))==1 and entries(m,n)[0].get(1)==0 for n in (5,6,7,14,24))
            and bytes(m.sub(5))==bytes(reference_table(runs_for(m,5))) and '\n' not in plain(m),
            'edit a plain, single-paragraph running slot with optional page fields')
    old,items=inspect_slot(tx.d,m)
    require(string(op['from'],limit=1024,allow_empty=True)==old,'running template mismatch')
    value=string(op['to'],limit=1024,allow_empty=True)
    if 'style' in op:
        style=num(op['style'],1,2**63-1,integer=True)
        base=tx.d.body(style,2022).sub(1)
        require(base.rid(5)==tx.sheet and base.string(1),'choose a named paragraph style ID')
        m=m.put(5,reference_table([(0,style)]))
    mode=enum(op.get('number_format','decimal'),FORMATS)
    pool=defaultdict(list)
    for item in items:
        uid=item['id']
        require(sum(uid==v for r in tx.d.of_kind(2001) for _,v in runs_for(r.body,9))==1 and
                [r.oid for r in tx.d.objects.values() if any(uid in info.packed(5) for info in r.infos)]==[oid],
                'page field is shared')
        pool[item['kind']].append(item)
    text=''
    attach=[]
    for p in re.split(r'(\{pages?\})',value):
        if p not in TOKENS.values():
            text+=p
            continue
        kind=p[1:-1]
        prop=page_field(kind=='pages',mode)
        if pool[kind]:
            use=pool[kind].pop(0)
            uid=use['id']
            if 'number_format' in op and use['number_format']!=mode:tx.update(uid,prop)
        else:uid=tx.add(2043,prop)
        attach.append((units(text),uid))
        text+='\ufffc'
    require(len(attach)<=16 and (attach or 'number_format' not in op),'apply a number format to actual fields')
    for remaining in pool.values():
        for entry in remaining:tx.consume_field(entry['id'],oid,prototype(2043))
    if old!=value:
        # The automatic language spans for a deleted phrase do not describe
        # replacement text. Only discard simple analysis on an explicitly replaced slot.
        for row in entries(m,19):
            require([x.n for x in row.fields] in ([1],[1,2]),'unknown running language metadata')
        m=m.replace(19,[]).replace(3,[text] if text else []).replace(9,[reference_table(attach)] if attach else [])
    require(bytes(m)!=bytes(tx.current(oid).body) or
            any(row['id'] in tx.changed for row in items),'no running field changed')
    put_story(tx,m,oid)
