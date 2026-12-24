# SPDX-License-Identifier: MPL-2.0
"""Native cell highlighting in Pages. See controls 458–464.

The serialized expression and its older compatibility copy must agree.
A matching cell alone cannot establish that an editable rule is present.
"""
from __future__ import annotations
from collections import Counter
from decimal import Decimal,localcontext
from hashlib import sha256
import operator
from struct import unpack,pack
from uuid import UUID

from .wire import Message,field,ref,scalar,uvar
from .util import fields,flag,num,require,enum,string,paint
from .cell_formats import get_slot,put_slot,rectangle
from .table_writer import decimal_bytes
from .tables import _decimal

# predicate ID, comparison token and evaluator
TESTS={'eq':(5,11,operator.eq),'ne':(6,12,operator.ne),
       'gt':(7,7,operator.gt),'ge':(8,8,operator.ge),
       'lt':(9,9,operator.lt),'le':(10,10,operator.le)}
NAMES={v[0]:k for k,v in TESTS.items()}
NAMES[36]='text_is'
EMPHASIS={'bold':1,'italic':2,'underline':11,'strike':12}
NOMATCH=15
DONOR='458-rule-result.pages'


def validate(rules):
    require(isinstance(rules,list) and 1<=len(rules)<=10,'provide 1–10 ordered highlighting rules')
    result=[]
    for item in rules:
        keys={'when','value','fill','color'}
        fields(item,keys|EMPHASIS.keys(),keys)
        k=enum(item['when'],NAMES.values())
        v=item['value']
        if k=='text_is':
            string(v,limit=100)
            require(v.isascii() and v.isprintable() and v==v.strip(),
                    'use Pages for non-ASCII or whitespace-sensitive text tests')
        else:
            num(v,-1e12,1e12)
            require(not v or abs(v)>=1e-12,'threshold too small')
        for nm in ('fill','color'):paint(item[nm])
        result.append(dict(when=k,value=v,fill=item['fill'].upper(),color=item['color'].upper(),
                           **{f:True for f in EMPHASIS if f in item and flag(item[f])}))
    require(len({t['when']=='text_is' for t in result})==1,'use one kind of value for each range')
    return result


def precise(n):
    # The native inspector serializes a binary double AND its decimal128
    # counterpart. Normalizing trailing integral zeros can change the exponent.
    with localcontext() as c:
        c.prec=34
        return +Decimal.from_float(float(n))


def winner(rules,item):
    k,v=item['kind'],item['value']
    if rules[0]['when']=='text_is':
        require(k=='string' and v.isascii() and v.isprintable(),'choose plain ASCII text values')
        return next((i for i,r in enumerate(rules) if v.lower()==r['value'].lower()),NOMATCH)
    require(k=='decimal','choose numeric cells for numeric rules')
    x=Decimal(v)
    for i,r in enumerate(rules):
        threshold=r['value']
        if precise(threshold)!=Decimal(str(threshold)):
            require(abs(x-Decimal(str(threshold)))>max(abs(x),abs(precise(threshold)),Decimal('1e-12'))*Decimal('1e-14'),
                    'decimal value is too close to an inexact binary threshold. Use Pages to check rounding')
        if TESTS[r['when']][2](x,precise(threshold)):return i
    return NOMATCH


def _entry(model,item,cid,pid):
    u=UUID(model.string(1)).bytes
    pair=ref(int.from_bytes(u[:8],'little'))+field(2,int.from_bytes(u[8:],'little'))
    words=b''.join(field(i+2,n) for i,n in enumerate(unpack('<4I',u)))
    cur=ref(63)+field(28,field(1,words))
    t=item['value']
    if item['when']=='text_is':
        op=36
        text=ref(19)+field(6,t)
        def fn(n,count):return ref(16)+field(2,n)+field(3,count)
        one=ref(17)+field(4,1.,1)+field(42,1)+field(43,3476778912330022912)
        tokens=[text,fn(77,1),cur,fn(77,1),ref(11),ref(34),text,cur,fn(296,2),one,ref(11),ref(35),fn(62,2)]
        right=ref(3)+field(2,field(4,t))
        mode,code=0,2
    else:
        op,cmp,_=TESTS[item['when']]
        a,b=unpack('<QQ',decimal_bytes(precise(t)))
        tokens=[cur,ref(17)+field(4,t,1)+field(42,a)+field(43,b),ref(cmp)]
        right=ref(1)+field(2,field(1,t,1)+field(2,a)+field(3,b))
        mode,code=1,0
    expr=field(1,b''.join(field(1,x) for x in tokens))
    styles=field(2,ref(cid))+field(3,ref(pid))
    left=ref(4)+field(4,ref(0)+field(2,0)+field(3,pair)+b''.join(field(k,0) for k in range(4,8)))+field(8,0)+field(9,0)
    old=field(1,expr)+field(2,op)+field(3,0)+field(4,0)+field(5,mode)+field(6,2**64-1)+field(7,code)
    modern=ref(op)+field(2,0)+field(3,0)+field(4,left)+field(5,right)+field(6,ref(0))+field(7,expr)+field(8,1)
    return field(1,old)+styles,field(1,modern)+styles


def group(model,rules,pairs):
    order=[_entry(model,r,*p) for p,r in zip(pairs,rules,strict=True)]
    return Message(ref(len(order))+b''.join(field(2,p) for p,q in order)+
                   field(3,b''.join(field(1,q) for p,q in order)))


def styles(rule,name=b''):
    x=paint(rule['color'])
    y=paint(rule['fill'])
    rules={n:1 for k,n in EMPHASIS.items() if rule.get(k)}
    count=2+len(rules)
    rules.update({7:x,29:x,46:field(1,x)})
    data=b''.join(field(k,v) for k,v in sorted(rules.items()))
    return (Message(field(1,b'')+field(10,1)+field(11,field(1,field(1,y)))),
            Message(field(1,name)+field(10,count)+field(11,data)+field(12,b'')))


def decode(current,model,rid):
    from .read import color
    r=current(rid)
    require(r and r.kind==6010 and len(r.payloads)==1,'unknown highlighting record')
    m=r.body
    pairs=[]
    rules=[]
    for sub in map(Message,m.sub(3).all(1)):
        f=sub.sub(1)
        kind=NAMES[f.get(1)]
        value=f.sub(5,2).string(4) if kind=='text_is' else scalar(f.sub(5,2).get(1))
        c,p=current(sub.rid(2)),current(sub.rid(3))
        require(c and p and c.kind==6004 and p.kind==2022 and
                len(c.payloads)==len(p.payloads)==1,'unknown highlight style types')
        a,b=c.body,p.body
        ca=color(a.sub(11,1,1))
        cb=color(b.sub(11,7))
        rule=dict(when=kind,value=value,fill=ca['hex'],color=cb['hex'],
                  **{k:True for k,n in EMPHASIS.items() if b.sub(11).get(n)==1})
        name=b.get(1)
        require(name in (b'',field(1,'Custom Style')) and tuple(map(bytes,styles(rule,name)))==(bytes(a),bytes(b)),
                'use Pages for an unfamiliar highlight style')
        pairs.append((c.oid,p.oid))
        rules.append(rule)
    rules=validate(rules)
    require(bytes(group(model,rules,pairs))==bytes(m),'unrecognized predicate or shadow formula')
    return rules,pairs


def lookup(d,model):
    """An unfamiliar expression stays opaque. Never evaluate file-provided tokens."""
    tab=model.sub(4).rid(18)
    if not tab:return {}
    result={}
    for item in map(Message,d.body(tab,6005).all(3)):
        rid=item.rid(4)
        try:
            rules,_=decode(d.objects.get,model,rid)
            result[item.get(1)]=rules
        except (ValueError,TypeError,KeyError,AttributeError,ArithmeticError):
            o=d.objects.get(rid)
            note={'unmodeled':True,'id':rid}
            if o:
                note['sha256']=sha256(o.encode()).hexdigest()
                if o.kind==6010:
                    note['predicate_codes']=[x.sub(1).get(1) for x in map(Message,o.body.sub(3).all(1))
                                             if isinstance(x.sub(1).get(1),int)]
            result[item.get(1)]=note
    return result


def describe(raw,lookup,item):
    from .cell_formats import unpack as parts
    if len(raw)<12 or raw[0]!=5 or not (raw[8]&128 or raw[9]&1):return
    try:
        p=parts(raw)
        entry=lookup[get_slot(p,7)]
        cached=get_slot(p,8)
        report={'rules':entry,'applied_rule':None if cached==NOMATCH else cached+1}
        item['highlighting']=report
        if isinstance(entry,list):report['cache_consistent']=winner(entry,item)==cached
    except (TypeError,ValueError,KeyError,ArithmeticError):
        item.setdefault('highlighting',{'unmodeled':True})['verify_in_pages']=True


def value(g,k):
    h,p=g.select(k)
    require(g.hr<=k[0]<g.shape[0]-g.fr and k[1]>=g.hc and not ({4,9}&p.keys()),'choose literal body cells for highlighting')
    if h[1] in (2,10):return dict(kind='decimal',value=_decimal(p[0]))
    if h[1]==3:return dict(kind='string',value=g.strings.raw[get_slot(p,3)].decode('utf8'))
    raise ValueError('choose numeric or text cells for highlighting')


def guards(g):
    from .cell_edit import sole_owner
    tx=g.tx
    t=g.store.rid(18)
    sole_owner(tx.d,t,g.mid)
    r=tx.current(t)
    require(r and r.kind==6005 and r.body.get(1)==9 and len(r.payloads)==1,
            'missing or unfamiliar highlighting catalog')
    require(g.mid==1734877 and t==1734819 and tx.current(1736316) and tx.current(1736318)
            and tx.current(1736316).kind==4008 and tx.current(1736318).kind==4008
            and tx.current(1736316).body.get(2)==8 and tx.current(1736316).body.get(3)==3
            and tx.current(1736316).body.get(12)==tx.current(1736318).body.get(1)
            and tx.current(1736318).body.get(2)==5 and tx.current(1736318).body.get(3)==1
            and tx.current(1736318).body.rid(11)==1734844 and g.model.string(1).upper()=='DC8EA6ED-CE11-4BFF-834B-01A3442FE392',
            'use the Pages inspector for this calculation engine')
    return r


def deps(cells):
    return [ref(j)+field(2,i)+field(6,field(3,i)+field(4,j)+field(5,5)) for i,j in sorted(cells)]


def inspect_grid(g):
    from .cell_edit import sole_owner
    tx=g.tx
    used={k:get_slot(p,7) for k,p in g.parts.items() if 7 in p}
    tid=g.store.rid(18)
    if not used:
        require(not tid or not tx.current(tid).body.all(3),'highlighting catalog and cell flags disagree')
        return {}
    catalog=guards(g)
    rules={}
    counts=Counter(used.values())
    refs=[]
    for row in map(Message,catalog.body.all(3)):
        key=row.get(1)
        rid=row.rid(4)
        require(key in counts and key not in rules and counts[key]==row.get(2)
                and row.raw==ref(key)+field(2,counts[key])+field(4,ref(rid)),
                'shared rule counts differ')
        if rid in tx.d.objects:sole_owner(tx.d,rid,catalog.oid)
        items,pairs=decode(tx.current,g.model,rid)
        r=tx.current(rid)
        ids=[k for pair in pairs for k in pair]
        require(len(set(ids))==len(ids) and r.infos[0].sub(4).packed(4)==ids and
                sorted(r.infos[0].packed(5))==sorted(ids),'unexpected style references')
        refs.append(rid)
        rules[key]=(items,pairs,rid)
    require(set(rules)==counts.keys() and sorted(refs)==sorted(catalog.infos[0].packed(5)),
            'missing rule or rule references')
    for k,index in used.items():
        require(winner(rules[index][0],value(g,k))==get_slot(g.parts[k],8),'stale highlighting cache')
    root=tx.current(1736316).body
    bucket=root.sub(13).rid(1)
    expected=deps(used)
    require(bucket and tx.current(bucket) and tx.current(bucket).kind==4009 and
            root.get(13)==field(1,ref(bucket)) and root.get(5)==b'' and root.get(15)==b'' and
            sorted(root.sub(4).all(1))==sorted(expected)==sorted(tx.current(bucket).body.all(4))
            and tx.current(bucket).body.get(1)==8,'unsupported highlighting dependencies')
    return {k:rules[v] for k,v in used.items()}


def install(tx,oid,groups):
    from .graph import control,source_records
    from .grid_edit import Grid
    require(isinstance(groups,dict) and 0<len(groups)<=30,'use a highlighting map of ranges to ordered rules')
    g=Grid(tx,oid,styles=True)
    tab=guards(g)
    require(tab.body.raw==ref(9)+field(2,1) and not tab.infos[0].packed(5),'existing highlighting catalog')
    target=tab.oid
    style_owner=target
    if tx.created:
        with control(DONOR) as donor:tx.object_container(donor)
        style_owner=61
    donor=source_records(DONOR)
    r0=donor[1737564]
    refs=[]
    entries=[]
    cells=set()
    for index,(name,data) in enumerate(groups.items(),1):
        ordered=validate(data)
        positions=rectangle(name,g.shape)
        require(cells.isdisjoint(positions),'use ordered rules instead of overlapping ranges')
        cells.update(positions)
        for pos in positions:
            result=winner(ordered,value(g,pos))
            put_slot(g.parts[pos],7,index)
            put_slot(g.parts[pos],8,result)
        pairs=[]
        for item in ordered:
            cell,paragraph=styles(item)
            cid=tx.add(6004,cell,component=style_owner,proto=donor[1737560])
            pid=tx.add(2022,paragraph,component=style_owner,proto=donor[1737561])
            pairs.append((cid,pid))
            if tx.created:tx.rule_links.extend((pid,cid))
        info=r0.infos[0].within((4,),lambda z:z.put(4,b''.join(uvar(x) for pair in pairs for x in pair)))
        proto=r0.changed(r0.body,info=info)
        rec=group(g.model,ordered,pairs)
        rid=tx.add(6010,rec,[x for c,p in pairs for x in (p,c)],component=target,proto=proto)
        refs.append(rid)
        entries.append(ref(index)+field(2,len(positions))+field(4,ref(rid)))
    tx.update(target,tab.body.put(2,len(groups)+1).replace(3,entries),refs=refs)
    g.save()
    links=deps(cells)
    base=tx.current(1736316).body
    require(all(base.get(k)==b'' for k in [4,5,13,14,15]) and not tx.current(1736316).infos[0].packed(5)
            and 1736316 in tx.current(1732636).infos[0].packed(5),'existing highlighting dependencies')
    bucket=Message(ref(8)+field(2,0)+field(3,0)).replace(4,links)
    bid=tx.add(4009,bucket,component=1732636,proto=donor[1737565])
    tx.update(1736316,base.put(4,Message().replace(1,links)).put(13,field(1,ref(bid))),refs=[bid])
    Grid(tx,oid,styles=True,rules=True)


def edit(editor,op):
    from .cell_edit import sole_owner
    from .grid_edit import Grid
    from .cell_formats import get_slot
    keys={'op','object','range','from','to'}
    fields(op,keys,keys)
    tx=editor.tx
    oid=op['object']
    editor.drawable(oid,('table',))
    if op['from']==[]:
        install(tx,oid,{op['range']:op['to']})
        return
    g=Grid(tx,oid,styles=True,rules=True)
    keys=rectangle(op['range'],g.shape)
    require(keys[0] in g.rules,'no rules at first cell')
    previous,pairs,rid=g.rules[keys[0]]
    require(previous==validate(op['from']) and {k for k,r in g.rules.items() if r[2]==rid}==set(keys),
            'supply all previous rules and every cell sharing those rules')
    updated=validate(op['to'])
    require(len(previous)==len(updated) and previous!=updated,'use the same rule count with a changed value')
    require(rid in tx.d.objects,'complete a new rule set before replacing it')
    changed=False
    for k in keys:
        result=winner(updated,value(g,k))
        if get_slot(g.parts[k],8)!=result:
            changed=True
            put_slot(g.parts[k],8,result)
    for item,(cid,pid) in zip(updated,pairs,strict=True):
        for oid,raw in zip((cid,pid),styles(item,tx.current(pid).body.get(1)),strict=True):
            if raw.raw==tx.current(oid).body.raw:continue
            sole_owner(tx.d,oid,rid)
            require(not any(tx.current(oid).infos[0].packed(n) for n in [5,6]),'shared or linked highlight style')
            tx.update(oid,raw)
    tx.update(rid,group(g.model,updated,pairs))
    if changed:g.save()
    Grid(tx,op['object'],styles=True,rules=True)


def update_cache(g,pos,rows,new):
    """Values in cell_edit keep existing widths. Offset is relative to current tile row."""
    if pos not in g.rules:return
    kind='string' if isinstance(new,str) else 'decimal'
    match=winner(g.rules[pos][0],dict(kind=kind,value=new if kind=='string' else str(new)))
    i,j=pos
    row=rows[i]
    start=int.from_bytes(row.get(7)[2*j:2*j+2],'little')
    offset=start+12+sum(len(v) for k,v in g.parts[pos].items() if k<8)
    buf=bytearray(row.get(6))
    require(buf[offset:offset+4]==g.parts[pos][8],'cell result moved')
    buf[offset:offset+4]=pack('<I',match)
    rows[i]=row.put(6,bytes(buf))
