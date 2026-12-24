# SPDX-License-Identifier: MPL-2.0
"""Native Pages list styles, paragraph-level numbering and menu registration.

Keep UTF-16 offsets, paragraph depth and restart runs distinct. Do not put
markers into the stored text. Rendered numbers are a native layout result.
"""
from __future__ import annotations
from collections import Counter
from .wire import Message,ref,scalar
from .util import fields,flag,num,string,enum,require,paint
from .text import entries,starts,plain,compact,reference_table,data_table,refs_for,units
from .styles import LISTS

NUMBERS=('decimal','upper-roman','lower-roman','upper-alpha','lower-alpha')
FORMS=tuple(prefix+suffix for prefix in NUMBERS for suffix in ('','-parentheses','-right'))
KINDS={0:'none',1:'image',2:'text',3:'number'}
OPTIONS={'indent','gap','scale','offset','format','tiered','symbol','image'}
BASIC={11:0,12:5,13:5,14:2,15:0,16:2,17:2,25:0}
MENU={2023:1,2021:6,2022:7}


def palette(d):
    theme=d.body(1).rid(6)
    if not theme or theme not in d.objects or d.objects[theme].kind!=10001:return {}
    entries=d.body(theme).sub(1,110)
    return {k:entries.refs(n) for k,n in (('list',1),('character',6),('paragraph',7))}


def install(tx,oid,after=None):
    """Expose a named style in the document's native picker as well as its sheet."""
    r=tx.current(oid)
    theme=tx.current(1).body.rid(6)
    record=tx.current(theme)
    require(record and record.kind==10001 and r and r.kind in MENU and r.body.sub(1).string(1)
            and r.body.sub(1).rid(5)==tx.sheet,'unsupported style menu')
    menu=record.body.sub(1,110)
    slot=MENU[r.kind]
    order=menu.refs(slot)
    links=record.infos[0].packed(5)
    require(order and oid not in order and oid not in links and all(k in links for k in order)
            and menu.all(slot)==list(map(ref,order)) and (after is None or after in order),
            'check style picker entries and target name')
    if after is None:after=order[-1]
    order.insert(order.index(after)+1,oid)
    links.insert(links.index(after)+1,oid)
    tx.update(theme,record.body.within((1,110),lambda m:m.replace(slot,map(ref,order))),refs=links)


def shape(m):
    """Expose presence, including zero-valued native overrides."""
    from .read import color
    out=dict(label_types=m.packed(11),number_types=m.packed(15))
    if m.get(12) is not None:out['gaps_em']=[scalar(v) for v in m.all(12)]
    if m.get(13) is not None:out['indents']=[scalar(v) for v in m.all(13)]
    if m.get(14) is not None:
        out['markers']=[dict(scale=scalar(v.get(1)),offset=scalar(v.get(2)),flag=v.get(3))
                        for v in map(Message,m.all(14))]
    if m.get(16) is not None:out['symbols']=[v.decode('utf8') for v in m.all(16)]
    if m.get(17) is not None:out['picture_ids']=[Message(v).rid(3) for v in m.all(17)]
    if m.get(21) is not None:out['marker_color']=color(m.sub(21))
    if m.get(20) is not None:out['auto_color']=bool(m.get(20))
    if m.get(25) is not None:out['tiered']=[bool(v) for v in m.packed(25)]
    return out


def effective(model,sid):
    values={}
    visited=set()
    while sid:
        require(sid not in visited and len(visited)<64,'list parent cycle')
        visited.add(sid)
        row=model['styles'].get(sid,{})
        if row.get('type')!=2023:break
        for k,v in row.items():
            if k in ('marker_color','auto_color') and ('marker_color' in values or 'auto_color' in values):continue
            if v is not None and v!=[]:values.setdefault(k,v)
        sid=row.get('parent')
    return values


def level_view(style,j):
    out={}
    for n,key in (('label_types','label'),('number_types','code'),('tiered','tiered'),
                  ('symbols','symbol'),('picture_ids','image_id'),('indents','indent'),
                  ('gaps_em','gap'),('markers','marker')):
        arr=style.get(n,[])
        if 0<=j<len(arr):out[key]=arr[j]
    out['type']=KINDS.get(out.get('label'),'unknown')
    if out['type']=='number' and 'code' in out and out['code']<len(FORMS):
        out['format']=FORMS[out['code']]
    if style.get('marker_color'):out['color']=style['marker_color']
    return out


def display(code,n):
    from .pagination import number
    if not 0<=code<len(FORMS):return None
    value=number(n,NUMBERS[code//3])
    return (value+'.','('+value+')',value+')')[code%3]


def rows(model,story):
    """Emit native list state. Predict only explicit simple contiguous starts."""
    data=story['runs']
    props={}
    for key in ('list','paragraph_data','list_start'):
        for item in data.get(key,[]):
            props.setdefault(item['offset'],{})[key]=item.get('ref' if key=='list' else 'first')
    cache={}
    active={'paragraph_data':0,'list_start':0}
    labels=[]
    sequence=[]
    i=0
    locations=sorted(props)
    for at in starts(story['text']):
        while i<len(locations) and locations[i]<=at:
            active.update(props[locations[i]])
            i+=1
        k=active.get('list')
        j=active.get('paragraph_data')
        start=active.get('list_start')
        if k not in cache:cache[k]=effective(model,k)
        value=cache[k]
        fmt=level_view(value,j if type(j)is int else -1)
        row=dict(at=at,style=k,level=j,start=start,name=value.get('name'),**fmt)
        if fmt['type']=='number' and 'format' in fmt and type(j)is int and j<=8:
            sequence=sequence[:j+1]
            while len(sequence)<=j:sequence.append(None)
            current=sequence[j]
            n=start or (current[0]+1 if current else 1 if j and sequence[j-1] else None)
            if n and n<=3999:
                name=display(fmt['code'],n)
                sequence[j]=(n,name)
                if not fmt.get('tiered') or all(sequence):
                    row['predicted_marker']=''.join(x[1] for x in sequence) if fmt.get('tiered') else name
            else:sequence[j]=None
        else:
            sequence=[]
            if fmt['type']=='text' and fmt.get('symbol'):row['predicted_marker']=fmt['symbol']
        labels.append(row)
    return labels


def inventory(d):
    from .read import project
    m=project(d)
    result={}
    for k,v in m['stories'].items():
        if not v['text'] or 'list' not in v['runs']:continue
        result[k]=rows(m,v)
    return dict(menus=palette(d),stories=result,
                note='Predicted markers are estimates. Check continuation, mixed formats and images with a native PDF.')


def fill_color(value):
    if isinstance(value,list):
        require(len(value)==3,'provide three sRGB components')
        m=paint('#000000')
        for i,v in enumerate(value,3):m=m.put(i,num(v,0.,1.),5)
        return m
    return paint(value)


def validated(base):
    m=base.body
    require(base.kind==2023 and len(base.payloads)==1 and m.sub(1).string(1) and
            not m.sub(1).rid(3) and not base.infos[0].packed(5) and
            {f.n for f in m.fields}<={1,10,20,21,22,*BASIC} and
            all(len(m.all(n))==9 for n in (11,12,13,14)) and
            all(f.wire==BASIC[f.n] for f in m.fields if f.n in BASIC)
            and m.get(10)==len({f.n for f in m.fields if f.n>10}),'choose a standard named list style')
    for n in BASIC:
        require(len(m.all(n)) in (0,9),'unsupported level array')
    return m


def format_body(base,spec,assets,*,name=None,identifier=None):
    """Create a nine-level named definition or an anonymous override."""
    src=validated(base)
    fields(spec,{'levels','all','color'})
    defaults=fields(spec.get('all',{}),OPTIONS)
    levels=spec.get('levels',[])
    require(isinstance(levels,list) and len(levels)<=9,'choose one to nine level definitions')
    require(defaults or any(levels) or 'color' in spec,'empty list formatting')
    changed={}
    for j in range(9):
        opts={**defaults,**(fields(levels[j],OPTIONS) if j<len(levels) else {})}
        if not opts:continue
        kind=KINDS.get(src.all(11)[j])
        require(kind in ('number','image','text'),'unsupported marker family')
        def put(n,value):
            require(len(src.all(n))==9,'invalid property for this marker family')
            if n not in changed:changed[n]=src.all(n)
            changed[n][j]=value
        if 'indent' in opts:put(13,num(opts['indent'],0,400))
        if 'gap' in opts:put(12,num(opts['gap'],.05,24))
        if 'scale' in opts or 'offset' in opts:
            label=Message(src.all(14)[j])
            require({f.n for f in label.fields}=={1,2,3} and label.get(3)==1,'unknown label size flags')
            if 'scale' in opts:label=label.put(1,num(opts['scale'],.1,4),5)
            if 'offset' in opts:
                require(kind!='number','offset is for bullet markers')
                label=label.put(2,num(opts['offset'],-100,100),5)
            put(14,label)
        if 'format' in opts:
            require(kind=='number','format needs number markers')
            put(15,FORMS.index(enum(opts['format'],FORMS)))
        if 'tiered' in opts:
            require(kind=='number','tiering needs numbers')
            put(25,int(flag(opts['tiered'])))
        if 'symbol' in opts:
            v=string(opts['symbol'],limit=8)
            require(kind=='text' and v.strip()==v and v.isprintable(),'use a visible, short text marker')
            put(16,v)
        if 'image' in opts:
            require(kind=='image' and assets is not None,'bind an image for a picture bullet')
            aid,_=assets.get(opts['image'])
            entry=Message(src.all(17)[j])
            require({f.n for f in entry.fields}=={3},'unrecognized picture bullet')
            put(17,entry.put(3,ref(aid)))
    if name:
        root=src.sub(1).put(1,name).put(2,identifier)
        out=src.put(1,root)
    else:
        root=Message().put(3,ref(base.oid)).put(4,1).put(5,ref(src.sub(1).rid(5)))
        out=Message().put(1,root)
    if 'color' in spec:
        require(1 not in src.packed(11),'picture bullets use the image color')
        if spec['color']=='auto':out=out.replace(21,[]).put(20,1)
        else:out=out.replace(20,[]).put(21,fill_color(spec['color']))
    for n,vals in changed.items():out=out.replace(n,vals,BASIC[n])
    count=len({x.n for x in out.fields if x.n>10})
    require(count,'no list properties changed')
    out=out.put(10,count)
    return Message(b''.join(f.raw for f in sorted(out.fields,key=lambda v:v.n)))


def add(tx,base,formatting,assets,name=None):
    require(base.body.sub(1).rid(5)==tx.sheet,'wrong style sheet')
    ident='pages-lab-list-'+str(tx.high+1) if name else None
    m=format_body(base,formatting,assets,name=name,identifier=ident)
    # The descriptor contains one asset reference for every level that owns it.
    assets=[Message(x).rid(3) for x in reversed(m.all(17)) if Message(x).rid(3)]
    parent=None if name else base.oid
    return tx.add_style(2023,m,[] if name else [base.oid],identifier=ident,parent=parent,
                        proto=base,data=assets)


def define(tx,assets,styles,known):
    require(isinstance(styles,dict) and len(styles)<=64,'use at most 64 custom list styles')
    taken={tx.current(i).body.sub(1).string(1,'').casefold() for i in
           [*tx.d.objects.keys(),*tx.by_id.keys()] if tx.current(i).kind==2023}
    for name,spec in styles.items():
        string(name,limit=80)
        require(name.strip()==name and name.casefold() not in taken and name.casefold() not in LISTS,
                'choose a distinct list style name')
        fields(spec,{'base','color','all','levels'},{'base'})
        key=enum(spec['base'],('numbered','lettered','bullet','bullet_big','dash','image'))
        base=tx.current(LISTS[key])
        require(base and base.kind==2023 and base.body.sub(1).string(1)==key.replace('_',' ').title(),
                'base list style differs from the Blank family')
        oid=add(tx,base,{k:v for k,v in spec.items() if k!='base'},assets,name)
        install(tx,oid)
        known[name]=oid
        taken.add(name.casefold())


def named(editor,op):
    """Document-wide edits of registered custom definitions. Keep the stable ID."""
    from .object_edit import recent
    tx=editor.tx
    recent(tx)
    keys={'op','scope','name','id','rename','attributes'}
    fields(op,keys,keys-{'rename','attributes'})
    require(op['scope']=='document','a named list update affects every use')
    require('rename' in op or 'attributes' in op,'choose a new name or attributes')
    oid=num(op['id'],1,2**63-1,integer=True)
    require(oid in palette(tx.d).get('list',[]) and oid in tx.current(tx.sheet).body.refs(1),
            'list missing from the native picker or style sheet')
    src=tx.current(oid)
    m=validated(src)
    root=m.sub(1)
    name=string(op['name'],limit=80)
    ident=root.string(2,'')
    import re
    require(root.string(1)==name and root.rid(5)==tx.sheet and
            re.fullmatch(r'pages-lab-list-[0-9]+|text-[0-9]+-liststyle',ident),
            'select a registered custom list by its current name and identifier')
    if 'attributes' in op:
        m=format_body(src,op['attributes'],None,name=name,identifier=ident)
        require(m.all(17)==src.body.all(17),'keep picture data unchanged')
    if 'rename' in op:
        new=string(op['rename'],limit=80)
        require(new.strip()==new and new.casefold() not in LISTS and
                all(tx.current(k.oid).body.sub(1).string(1,'').casefold()!=new.casefold()
                    for k in tx.d.of_kind(2023)),'duplicate list style')
        m=m.within((1,),lambda x:x.put(1,new))
    require(bytes(m)!=bytes(src.body),'list definition unchanged')
    tx.update(oid,m)


def validate_pictures(d,created):
    """For authored picture styles, check owner multiplicity as well as existence."""
    if not any(r.body.get(17) for r in d.of_kind(2023)):return
    meta=next((row for row in map(Message,d.body(2).all(3)) if row.get(1)==d.body(1).rid(2)),None)
    if not meta:
        require(not any(r.body.sub(1).string(2,'').startswith('pages-lab-list-') and r.body.get(17)
                        for r in d.of_kind(2023)),'missing picture list style component')
        return
    owners={}
    for row in map(Message,meta.all(7)):
        for use in map(Message,row.all(2)):
            owners[(row.get(1),use.get(1))]=use.get(2)
    for style in d.of_kind(2023):
        if not style.body.sub(1).string(2,'').startswith('pages-lab-list-'):continue
        expected=Counter(x.rid(3) for x in map(Message,style.body.all(17)) if x.rid(3))
        require(Counter(style.infos[0].packed(6))==expected and all(
                owners.get((aid,style.oid))==count for aid,count in expected.items()),
                'picture list descriptor or owner multiplicity mismatch')


def by_paragraph(m,n):
    """Return starts and values only for the observed exact run schema."""
    positions=starts(plain(m))
    allowed=set(positions)
    want=[1,2] if n==7 else [1,2,3]
    require(len(m.all(n))==1 and all(f.n==1 and f.wire==2 for f in m.sub(n).fields),
            'unexpected list table extension')
    pairs={}
    prev=-1
    for e in entries(m,n):
        at=e.get(1)
        require(type(at)is int and at in allowed and at>prev and [f.n for f in e.fields]==want
                and [f.wire for f in e.fields]==([0,2] if n==7 else [0,0,0]),
                'unmodeled list boundary or extension')
        prev=at
        if n==7:
            require(e.rid(2) and e.get(2)==ref(e.rid(2)),'unmodeled list style reference')
            pairs[at]=e.rid(2)
        else:
            require(type(e.get(2))is int and e.get(3)==0,'unmodeled list paragraph data')
            pairs[at]=e.get(2)
    require(0 in pairs,'missing initial list run')
    result={}
    for pos in positions:
        if pos in pairs:v=pairs[pos]
        result[pos]=v
    return result


def edit(editor,op):
    """Change exact list paragraphs with full old style, depth and start guards."""
    from .resources import Assets
    from .object_edit import recent
    fields(op,{'op','storage','items','define'},{'op','storage','items'})
    tx=editor.tx
    recent(tx)
    sid,m=editor.storage(op)
    require(not m.get(21) and not m.get(22),'use Pages for revisions')
    ids={**LISTS}
    resources=Assets(tx,editor.assets)
    if 'define' in op:define(tx,resources,op['define'],ids)
    items=op['items']
    require(isinstance(items,list) and 1<=len(items)<=30000,'choose specific list paragraphs')
    runs={n:by_paragraph(m,n) for n in (6,7,14)}
    before={n:dict(run) for n,run in runs.items()}
    require(set(tx.current(sid).infos[0].packed(5))==set(refs_for(m)),'unsupported story references')
    seen=set()
    size=units(plain(m))
    memo={}
    for item in items:
        fields(item,{'at','from','to'},{'at','from','to'})
        pos=num(item['at'],0,size,integer=True)
        require(pos not in seen and pos in runs[7],'target each paragraph start once')
        seen.add(pos)
        old=dict(style=runs[7][pos],level=runs[6][pos],start=runs[14][pos])
        for k,v in fields(item['from'],old,old).items():
            require(type(v)is int and old[k]==v,'list style, level or start changed')
        new=fields(item['to'],{'style','level','start','override'})
        require(new,'no list change requested')
        target=new.get('style',old['style'])
        if type(target)is str:target=ids[enum(target,ids)]
        base=tx.current(num(target,1,2**63-1,integer=True))
        require(base and base.kind==2023 and base.body.sub(1).rid(5)==tx.sheet and
                (target==old['style'] or base.body.sub(1).string(1)),'choose a named style on this sheet')
        if isinstance(new.get('style'),str) and new['style'] in LISTS:
            require(base.body.sub(1).string(1)==new['style'].replace('_',' ').title(),
                    'builtin differs in this file. Supply the exact native ID')
        level=num(new.get('level',old['level']),0,8,integer=True)
        start=num(new.get('start',old['start']),0,3999,integer=True)
        if 'override' in new:
            config=new['override']
            from .util import dump
            key=(target,dump(config))
            if key not in memo:memo[key]=add(tx,base,config,resources)
            target=memo[key]
        if base.body.sub(1).string(1)=='None':
            require('override' not in new and level==0 and start==0,'clear the depth and start for plain text')
        runs[6][pos]=level
        runs[7][pos]=target
        runs[14][pos]=start
    out=m
    for n,values in runs.items():
        if values==before[n]:continue
        seq=compact(values.items())
        after=reference_table(seq) if n==7 else data_table((p,v,0) for p,v in seq)
        out=out.put(n,after)
    require(bytes(m)!=bytes(out),'list unchanged')
    tx.update(sid,out,refs=refs_for(out) if runs[7]!=before[7] else None)

