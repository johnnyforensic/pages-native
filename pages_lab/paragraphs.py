# SPDX-License-Identifier: MPL-2.0
"""Pages paragraph attributes. Measured in controls 259–320.

The modern edge mask and legacy border enum differ. A hidden stroke, an
explicit None value, and no local border override have distinct meanings.
"""
from .wire import Message,field,ref,scalar
from .util import require,fields,num,flag,enum,paint,string

ALIGNMENTS=('left','center','right','decimal')
SIDES=('top','bottom','left','right')
MODES={'lines':0,'at_least':1,'exactly':2,'between':4}
BRUSH={'chalk':'Chalk2','feather':'Feathered Brush','calligraphy':'Calligraphy','dry':'Dry Brush','pen':'Pen'}
DASH={'short':(1,1),'medium':(2,2),'long':(6,6),'dot':(.001,2)}
PATTERNS=('solid','square',*DASH,*BRUSH)
OPTIONS={'decimal','tab_spacing','tabs','border','widows','hyphenate','leading'}


def lines(m,spec):
    require(not ('line_spacing' in spec and 'leading' in spec),'choose line_spacing or leading')
    if 'line_spacing' in spec:spec={'leading':{'mode':'lines','value':spec['line_spacing']}}
    if 'leading' not in spec:return m
    v=spec['leading']
    fields(v,{'mode','value'},{'mode','value'})
    mode=MODES[enum(v['mode'],MODES)]
    height=num(v['value'],*{0:(.5,5),1:(1,500),2:(1,500),4:(0,500)}[mode])
    line=m.sub(13)
    require(all(x.n in (1,2) for x in line.fields),'unknown line height fields')
    line=line.put(1,mode) if mode else line.replace(1,[])
    return m.put(13,line.put(2,height,5))


def stops(rows):
    require(isinstance(rows,list) and len(rows)<=100,'give an ordered array of up to 100 tab stops')
    value=[]
    previous=-1
    for item in rows:
        fields(item,{'at','align','leader'},{'at'})
        at=num(item['at'],.01,2000)
        require(at-previous>=.01,'give distinct, increasing tab positions in points')
        previous=at
        tab=Message().put(1,at,5)
        align=ALIGNMENTS.index(enum(item.get('align','left'),ALIGNMENTS))
        if align:tab=tab.put(2,align)
        lead=enum(item.get('leader',''),('','-','.','_','→'))
        if lead:tab=tab.put(3,lead)
        value.append(tab)
    return Message().replace(1,value)


def edge_code(mask):
    return 4 if mask==15 else (mask&3)|((mask&12)<<1)


def stroke(pattern,color,width):
    """Build the six-element Pages dash pattern, with native brush names."""
    pattern=enum(pattern,PATTERNS)
    a,b=DASH.get(pattern,(0,0))
    data=Message().put(1,int(not a)).put(2,0.,5).put(3,2 if a else 0)
    data=data.replace(4,[a,b,0,0,0,0],5)
    rounded=pattern in ('solid','dot')
    line=(Message().put(1,paint(color)).put(2,num(width,.1,24),5)
          .put(3,int(rounded or pattern in BRUSH and pattern!='calligraphy'))
          .put(4,int(rounded)).put(5,4.,5).put(6,data))
    return line.put(7,field(2,BRUSH[pattern])) if pattern in BRUSH else line


def pattern_name(m):
    if m.get(7):return {v:k for k,v in BRUSH.items()}.get(m.sub(7).string(2),'other')
    dash=m.sub(6)
    if dash.get(1)==1 and not dash.get(3):return {(1,1):'solid',(0,0):'square'}.get((m.get(3),m.get(4)),'other')
    if dash.get(1)==0 and dash.get(3)==2:
        pair=tuple(round(scalar(v),5) for v in dash.all(4)[:2])
        return {v:k for k,v in DASH.items()}.get(pair,'other')
    return 'other'


def border(p,spec,*,override=False):
    """Replace the complete border. An explicit false clears an inherited stroke."""
    if spec is False:
        return p.put(15,0).put(45,0).replace(32,[]).put(31,1).put(46,0)
    fields(spec,{'sides','color','width','pattern','offset','rounded'},{'sides'})
    sides=spec['sides']
    require(isinstance(sides,list) and all(v in SIDES for v in sides) and len(set(sides))==len(sides),
            'give each of top, bottom, left and right at most once')
    mask=sum(1<<SIDES.index(v) for v in sides)
    rounded=flag(spec.get('rounded',False))
    require(not rounded or mask==15,'round corners only on a four-sided border')
    value=stroke(spec.get('pattern','solid'),spec.get('color','#000000'),spec.get('width',1))
    # False override flags may be omitted only where they inherit the same default.
    p=p.replace(31,[]).put(15,edge_code(mask)).put(32,value).put(45,mask)
    if rounded or not override or 'rounded' in spec or p.get(46) is not None:p=p.put(46,int(rounded))
    if 'offset' in spec or not override:
        pad=num(spec.get('offset',6),0,72)-6
        p=p.put(17,field(1,pad,5)+field(2,pad,5))
    return p


def apply_more(p,spec,*,override=False):
    p=lines(p,spec)
    if 'decimal' in spec:p=p.put(3,enum(spec['decimal'],('.',',')))
    if 'tab_spacing' in spec:p=p.put(4,num(spec['tab_spacing'],1,500),5)
    if 'tabs' in spec:
        require(all(f.n==1 and all(j.n in (1,2,3) for j in Message(f.value).fields)
                    for f in p.sub(25).fields),'native tab extensions require Pages')
        p=p.put(25,stops(spec['tabs']))
    if 'border' in spec:p=border(p,spec['border'],override=override)
    for k,n in [('widows',26),('hyphenate',8)]:
        if k in spec:p=p.put(n,int(flag(spec[k])))
    return p


def describe(p):
    from .read import color
    result={}
    for k,n in [('widows',26),('hyphenate',8)]:
        if p.get(n) is not None:result[k]=bool(p.get(n))
    if p.get(3) is not None:result['decimal']=p.string(3)
    if p.get(4) is not None:result['tab_spacing']=scalar(p.get(4))
    if p.get(13) is not None:
        line=p.sub(13)
        mode={v:k for k,v in MODES.items()}.get(line.get(1,0),'unknown')
        result['leading']=dict(mode=mode,value=scalar(line.get(2)) if line.get(2) is not None else 1)
    if p.get(25) is not None:
        result['tabs']=[dict(at=scalar(t.get(1)),align=dict(enumerate(ALIGNMENTS)).get(t.get(2,0),'unknown'),
                             leader=t.string(3,'')) for t in map(Message,p.sub(25).all(1))]
    if p.get(17) is not None:
        offsets=[scalar(p.sub(17).get(n)) for n in (1,2)]
        result['border_offset']=[v+6 if v is not None else None for v in offsets]
    if p.get(46) is not None:result['rounded_corners']=bool(p.get(46))
    if p.get(45) is not None or p.get(15) is not None:
        mask=p.get(45,{edge_code(i):i for i in range(16)}.get(p.get(15)))
        result['border_sides']=[name for i,name in enumerate(SIDES) if mask&(1<<i)] if mask in range(16) else 'unknown'
    if p.get(32):
        m=p.sub(32)
        result['border_stroke']=dict(color=color(m.sub(1)),width=scalar(m.get(2)),pattern=pattern_name(m))
    if p.get(31)==1 and not p.get(32):result['border_stroke']=False
    return result


def count(c,p):
    # Modern and legacy side masks (and color/fill) encode one property each.
    return (len(c.fields)+len(p.fields)-int(p.get(45) is not None and p.get(15) is not None)
            -int(c.get(46) is not None and c.get(7) is not None))


def override(tx,style,attrs):
    """Copy an anonymous override, retaining the public parent. Never mutate another paragraph."""
    from .styles import paragraph,PARA_OPTIONS
    from .graph import source_records
    require(fields(attrs,PARA_OPTIONS-{'base','text_gradient'}),'give paragraph attributes')
    rec=tx.current(style)
    require(rec and rec.kind==2022 and len(rec.payloads)==1,'unsupported paragraph style')
    base=rec.body.sub(1)
    require(base.rid(5)==tx.sheet,'paragraph uses a different style sheet')
    if base.string(1):
        parent=style
        root=Message().put(3,ref(parent)).put(4,1).put(5,ref(tx.sheet))
        proto=source_records('259-tab-spacing.pages')[1732681]
        m=proto.body.put(1,root).put(12,b'')
    else:
        parent=base.rid(3)
        require(base.get(4)==1 and parent and tx.d.body(parent,2022).sub(1).string(1)
                and rec.infos[0].packed(5)==[parent] and not rec.infos[0].packed(6)
                and not rec.infos[0].get(4) and rec.body.get(10)==count(rec.body.sub(11),rec.body.sub(12)),
                'complex paragraph override requires Pages')
        proto,m=rec,rec.body
    p=m.sub(12)
    if 'border' in attrs and attrs['border'] is not False:
        # Disable inherited rounded corners if a new partial border is requested.
        if tx.current(parent).body.sub(12).get(46):
            attrs={**attrs,'border':{'rounded':False,**fields(attrs['border'],{'sides','width','color','pattern','offset','rounded'})}}
    updated=paragraph(p,attrs,override=True)
    # A display-only "no sides" selection retains its stroke, and inherits zero side bits.
    inherited=tx.current(parent).body.sub(12)
    if 'border' in attrs and not updated.get(45) and inherited.get(45)==0 and inherited.get(15)==0:
        updated=updated.replace(15,[]).replace(45,[])
    require(bytes(updated)!=bytes(p),'paragraph attributes unchanged')
    # Pages emits new attribute fields in ascending tag order. Preserve old field order
    # if the source itself uses a different order, including unknown extensions.
    if [f.n for f in p.fields]==sorted(f.n for f in p.fields):
        updated=Message(b''.join(x.raw for x in sorted(updated.fields,key=lambda x:x.n)))
    m=m.put(12,updated).put(10,count(m.sub(11),updated))
    return tx.add_style(2022,m,[parent],proto=proto,parent=parent)


def named(editor,op):
    """Edit a named paragraph or character definition only with explicit document scope."""
    from .styles import CHAR_OPTIONS,PARA_OPTIONS,character,paragraph
    keys={'op','id','name','scope','attributes','rename'}
    fields(op,keys,keys-{'attributes','rename'})
    require(op['scope']=='document','this changes the style throughout the document')
    oid=num(op['id'],1,2**63-1,integer=True)
    tx=editor.tx
    rec=tx.current(oid)
    require(rec and rec.kind in (2021,2022) and len(rec.payloads)==1,'use an existing simple named style')
    m=rec.body
    root=m.sub(1)
    name=string(op['name'],limit=256)
    require(root.string(1)==name and root.string(2) and root.rid(5)==tx.sheet and not root.rid(3)
            and root.string(2) not in ('character-style-null','character-style-hyperlink')
            and sum(row.sub(1).string(1)==name for row in (r.body for r in tx.d.of_kind(rec.kind)))==1,
            'style name, ID or style sheet mismatch')
    require(oid in tx.current(tx.sheet).body.refs(1),'style is not registered in this document')
    if 'rename' in op:
        new=string(op['rename'],limit=80)
        require(new.strip()==new and not any(tx.current(r.oid).body.sub(1).string(1,'').casefold()==new.casefold()
                                             for r in tx.d.of_kind(rec.kind)),
                'duplicate style name')
        require(root.string(2).startswith(('pages-lab-paragraph-','pages-lab-character-')),
                'use Pages to rename other style families')
        m=m.put(1,root.put(1,new))
    if 'attributes' in op:
        allowed=CHAR_OPTIONS-{'outline','shadow'}
        if rec.kind==2022:allowed=allowed|(PARA_OPTIONS-{'base'})
        attrs=fields(op['attributes'],allowed)
        c,p=m.sub(11),m.sub(12)
        supported={count(c,p)}
        if rec.kind==2021 and root.string(2).startswith('pages-lab-character-'):
            supported.add(len(c.fields))
        require(attrs and m.get(10) in supported,'unrecognized style property count or empty change')
        c=character(c,attrs,base=c if rec.kind==2022 or c.string(5) else None)
        m=m.put(11,c)
        if rec.kind==2022:
            p=paragraph(p,attrs)
            m=m.put(12,p)
        m=m.put(10,count(c,p))
    require(bytes(m)!=bytes(rec.body),'style unchanged')
    tx.update(oid,m)
