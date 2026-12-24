# SPDX-License-Identifier: MPL-2.0
"""Table presentation in the Mac Blank family. Native controls 588–610.

The 6008 preset is a weak link. Its 6247 record supplies all the strong
references in the model, including category and summary roles hidden by Pages.
Keep local overrides on 6003 separate from cell-local 6004 dictionaries.
"""
from __future__ import annotations
from unicodedata import normalize
from .wire import Message,field,ref,scalar,FormatError
from .util import fields,require,flag,string,num,enum
from .graph import source_records
from .cell_styles import _rgb,_describe_rgb
from .paragraphs import pattern_name

PRESETS=('gray','blue','green','red','orange','plain')
# The two middle accessibility descriptions are interchanged. Follow the
# help labels, and independently check the rendered horizontal/vertical strokes.
GRIDS=dict(body_horizontal=34,body_vertical=33,header_column_horizontal=42,
           header_row_vertical=43,footer_row_vertical=44)
OUTER=(47,50,55,58,59)
BASIC=('show_title','outline_title')
OPTIONS={'name','preset','gridlines','alternating_rows','outline',*BASIC}
# Map model field numbers to preset field numbers. The order is the order of
# the strong reference sequence in model MessageInfo, with duplicates removed.
ROLES={3:9,19:6,20:7,21:8,18:5,25:2,26:3,27:4,24:1,
       **{i:18+i-60 for i in range(60,65)},**{i:13+i-65 for i in range(65,70)},
       **{i:28+i-71 for i in range(71,76)},**{i:23+i-76 for i in range(76,81)},
       30:10,36:11,87:33,88:34,89:35}


def normalized_name(v):
    string(v,limit=128)
    require(v==v.strip() and '\t' not in v and ':' not in v and
            not any(0x7f<=ord(c)<=0x9f for c in v),'choose a simple trimmed table name without a colon')
    return normalize('NFC',v.casefold())


def name_check(tx,mid,value):
    wanted=normalized_name(value)
    others=(tx.current(r.oid).body.string(8) for r in tx.d.of_kind(6001) if r.oid!=mid)
    require(all(wanted!=normalized_name(other) for other in others),'a table already has this name')


def inherited(d,oid,kind=6003):
    """Resolve by property, stopping at an explicit empty fill as well as zero."""
    seen=set()
    props={}
    while oid:
        require(oid not in seen and len(seen)<32,'cyclic or very deep table style')
        seen.add(oid)
        style=d.body(oid,kind)
        for f in style.sub(11).fields:props.setdefault(f.n,f.value)
        oid=style.sub(1).rid(3)
    return props


def catalog(d,oid):
    p=d.body(oid,6008)
    link=p.rid(3)
    m=d.body(link,6247)
    return m,{k:m.rid(n) for k,n in ROLES.items()}


def family(d,oid):
    m,roles=catalog(d,oid)
    i=m.get(12)
    require(type(i) is int and 0<=i<len(PRESETS) and
            d.body(roles[3],6003).sub(1).string(2)==f'table-{i}-tableStyle',
            'table style belongs to a different family')
    return PRESETS[i],roles


def properties(d,model):
    info=dict(name=model.string(8),show_title=bool(model.get(22)),outline_title=bool(model.get(37)))
    if model.rid(48):
        try:
            preset,roles=family(d,model.rid(48))
            info.update(preset=preset,uses_preset_roles=all(model.rid(n)==oid for n,oid in roles.items()))
        except FormatError:info['preset']='other'
    props=inherited(d,model.rid(3))
    info['gridlines']={k:bool(props[n]) for k,n in GRIDS.items() if n in props}
    if 1 in props:info['alternating_rows']=bool(props[1])
    if 2 in props:
        try:info['stripe_fill']=_describe_rgb(Message(props[2]).sub(1))
        except FormatError:info['stripe_fill']=None
    outline={}
    if 38 in props:outline['visible']=bool(props[38])
    if all(n in props for n in OUTER) and len({props[n] for n in OUTER})==1:
        line=Message(props[47])
        if line.get(2) is not None:outline['width']=round(scalar(line.get(2)),6)
        try:outline['color']=_describe_rgb(line.sub(1))
        except FormatError:pass
        outline['pattern']=pattern_name(line)
    else:outline['mixed_or_unknown']=True
    info['outline']=outline
    return info


def checked_preset(d,pid):
    # Do not give an unfamiliar or modified theme a familiar name on write.
    base=source_records('03-values.pages')
    name,roles=family(d,pid)
    schema=d.body(pid).rid(3)
    roleset=set(roles.values())
    require(set(d.objects[schema].infos[0].packed(5))==roleset,'preset role references differ')
    for oid in (pid,schema,*roleset):
        a,b=d.objects.get(oid),base.get(oid)
        require(a and b and a.kind==b.kind and a.payloads==b.payloads
                and a.infos[0].packed(5)==b.infos[0].packed(5),'preset styles changed, use Pages')
    return name,roles


def apply_preset(tx,m,refs,choice):
    choice=enum(choice,PRESETS)
    d=tx.d
    old,roles=checked_preset(d,m.rid(48))
    require(all(m.all(k)==[ref(v)] for k,v in roles.items()),
            'a preset would replace custom role styles, use Pages')
    if choice==old:return m,refs
    base=source_records('03-values.pages')
    pid,=[r.oid for r in base.values() if r.kind==6008 and
          base[r.body.rid(3)].body.get(12)==PRESETS.index(choice)]
    name,target=checked_preset(d,pid)
    require(name==choice,'wrong table palette')
    prior=list(dict.fromkeys(roles.values()))
    proposed=list(dict.fromkeys(target.values()))
    positions=[i for i,k in enumerate(refs) if k in prior]
    require(positions and positions==list(range(positions[0],positions[0]+len(prior)))
            and refs[positions[0]:positions[-1]+1]==prior and
            not (set(refs)-set(prior))&set(proposed) and m.rid(48) not in refs,
            'unfamiliar table style descriptor')
    for k,oid in target.items():m=m.put(k,ref(oid))
    return m.put(48,ref(pid)),refs[:positions[0]]+proposed+refs[positions[-1]+1:]


def sparse(parent,sheet,values):
    head=field(3,ref(parent))+field(4,1)+field(5,ref(sheet))
    props=b''.join(field(n,x) for n,x in sorted(values.items()))
    return Message(field(1,head)+field(10,len(values))+field(11,props))


def local_style(tx,oid):
    r=tx.current(oid)
    require(r and r.kind==6003 and len(r.payloads)==1,'unknown table appearance')
    s=r.body
    parent=s.sub(1).rid(3)
    local={}
    if parent:
        local={f.n:f.value for f in s.sub(11).fields}
        require(s.raw==sparse(parent,tx.sheet,local).raw and r.infos[0].packed(5)==[parent] and
                not r.infos[0].packed(6) and local.keys()<={1,2,38,*GRIDS.values(),*OUTER},
                'unsupported local table style')
        r=tx.current(parent)
        require(r and r.kind==6003 and len(r.payloads)==1,'missing named table style')
        s=r.body
    else:parent=oid
    require(s.sub(1).rid(5)==tx.sheet and not s.sub(1).rid(3) and s.sub(1).string(2)
            and not r.infos[0].packed(5),'unexpected inherited table style')
    return parent,local,{f.n:f.value for f in s.sub(11).fields}

def choose_style(tx,oid,spec):
    parent,local,base=local_style(tx,oid)
    def assign(n,value):
        require(n in base,'missing inherited table setting')
        if base[n]==value:local.pop(n,None)
        else:local[n]=value
    if 'alternating_rows' in spec:assign(1,int(flag(spec['alternating_rows'])))
    if 'stripe_fill' in spec:assign(2,field(1,_rgb(spec['stripe_fill'])))
    if 'gridlines' in spec:
        grid=fields(spec['gridlines'],GRIDS)
        require(grid,'give at least one gridline setting')
        for key,value in grid.items():assign(GRIDS[key],int(flag(value)))
    if 'outline' in spec:
        outline=fields(spec['outline'],{'visible','color','width'})
        require(outline,'give an outline setting')
        if 'visible' in outline:assign(38,int(flag(outline['visible'])))
        if 'width' in outline or 'color' in outline:
            require(local.get(38,base.get(38)),'enable the outline before restyling it')
            props={**base,**local}
            require(all(k in props for k in OUTER) and len({props[k] for k in OUTER})==1,
                    'custom or missing table edges')
            line=Message(props[47])
            require(pattern_name(line)=='square' and [x.n for x in line.fields]==[1,2,3,4,5,6],
                    'custom table stroke')
            if 'width' in outline:line=line.put(2,num(outline['width'],.1,12),5)
            if 'color' in outline:line=line.put(1,_rgb(outline['color']))
            for n in OUTER:assign(n,line.raw)
    if not local:return parent
    updated=sparse(parent,tx.sheet,local)
    # A new style may be shared by tables with identical overrides. Never
    # mutate a shared style or unregister unused inherited records on edit.
    for rec in [*tx.d.of_kind(6003),*tx.by_id.values()]:
        if (rec.kind==6003 and rec.payloads==(updated.raw,) and rec.infos[0].packed(5)==[parent]
            and (rec.oid in tx.by_id or tx.d.location[rec.oid]==tx.d.location[tx.sheet])):
            return rec.oid
    proto=source_records('594-table-stripe-off.pages')[1738122]
    return tx.add_style(6003,updated,[parent],proto=proto,parent=parent)


def apply(tx,mid,m,refs,spec):
    if 'name' in spec:
        name_check(tx,mid,spec['name'])
        m=m.put(8,spec['name'])
    for k,n in zip(BASIC,(22,37)):
        if k in spec:m=m.replace(n,[1] if flag(spec[k]) else [])
    for k,band in [('header_column_horizontal',10),('header_row_vertical',9),('footer_row_vertical',11)]:
        if 'gridlines' in spec and k in fields(spec['gridlines'],GRIDS):
            require(m.get(band),'there is no corresponding header or footer band')
    if {'alternating_rows','stripe_fill','outline','gridlines'} & spec.keys():
        oid=m.rid(3)
        require(refs.count(oid)==1,'missing or ambiguous table style reference')
        new=choose_style(tx,oid,spec)
        if new!=oid:
            require(new not in refs,'conflicting style role')
            refs=[new if k==oid else k for k in refs]
            m=m.put(3,ref(new))
    return m,refs


def guard(current,before,after,nested=False):
    require(isinstance(before,dict) and isinstance(after,dict) and before
            and before.keys()==after.keys() and before.keys()<=current.keys(),
            'give matching existing and desired appearance keys')
    for name,value in before.items():
        actual=current[name]
        if isinstance(actual,dict):
            require(not nested,'unsupported nested table setting')
            guard(actual,value,after[name],True)
        else:
            require(actual==value and (type(actual)==type(value) or
                    type(actual) in (int,float) and type(value) in (int,float)),
                    'stale table appearance. Inspect the current values')


def change(editor,op,sheet,obj):
    fields(op,{'op','object','from','to'},{'op','object','from','to'})
    tx=editor.tx
    m=sheet.model
    spec=fields(op['to'],OPTIONS|{'stripe_fill'})
    guard(properties(tx.d,m),op['from'],spec)
    refs=tx.current(sheet.mid).infos[0].packed(5)
    if 'preset' in spec:
        require(set(spec)=={'preset'} and not sheet.styles,
                'change the preset separately on a table without local cell overrides')
        m,refs=apply_preset(tx,m,refs,spec['preset'])
    m,refs=apply(tx,sheet.mid,m,refs,spec)
    require(m.raw!=sheet.model.raw,'table appearance is unchanged')
    tx.update(sheet.mid,m,refs=refs)


def equivalent(a,b,one,two,ops):
    """Only a byte-identical local 6003 for the same owner may change ID."""
    if len(ops)!=1 or ops[0].get('op')!='table_style':return []
    oid=ops[0]['object']
    x,y=[model['objects'].get(oid,{}).get('table',{}) for model in (one,two)]
    i,j=[t.get('styles',{}).get('table') for t in (x,y)]
    if not i or not j or i==j or j in a.objects or i in b.objects and b.objects[i].kind==6003:return []
    r,s=a.objects[i],b.objects[j]
    if (r.kind!=6003 or s.kind!=6003 or not r.body.sub(1).rid(3) or not r.body.sub(1).get(4)
        or r.header.put(1,j).raw!=s.header.raw or r.payloads!=s.payloads):return []
    mid=x['model_id']
    if y.get('model_id')!=mid:return []
    # Pages emits fields in numeric order after an interactive save. Require
    # all wire bytes to agree, including repeated-field order for each tag.
    def fields_by_tag(m):
        return [f.raw for f in sorted(m.fields,key=lambda f:f.n)]
    if fields_by_tag(a.body(mid).put(3,ref(j)))!=fields_by_tag(b.body(mid)):return []
    for d,k in ((a,i),(b,j)):
        if [r.oid for r in d.of_kind(6001) if r.body.rid(3)==k]!=[mid]:return []
        if [r.oid for r in d.objects.values() if any(k in v.packed(5) for v in r.infos)]!=[mid]:return []
    y['styles']['table']=i
    return [dict(object=oid,type=6003,expected=i,actual=j,identical_payload=True)]

