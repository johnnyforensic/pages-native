# SPDX-License-Identifier: MPL-2.0
"""Bounded same-table Pages expressions, validated against native saves.

This module has no execution, import, external source or dynamic name facility.
Only encodable operations on explicit local coordinates are recognized. An
unknown token or extra property prevents a program from passing the byte check.
"""
from __future__ import annotations
from dataclasses import dataclass
from decimal import Decimal, localcontext, ROUND_FLOOR, ROUND_CEILING, ROUND_DOWN, ROUND_UP, ROUND_HALF_UP
from math import prod
from statistics import median
from struct import unpack
import operator
import re

from .formulas import address,parse_address,OPERATIONS,extent,signed,calc_link
from .wire import Message,field,ref,FormatError
from .util import require
from .table_writer import decimal_bytes
from .tables import _decimal

OPS={'+':1,'-':2,'*':3,'/':4,'^':5,'>':7,'>=':8,'<':9,'<=':10,'=':11,'<>':12}
INVERSE={v:k for k,v in OPS.items()}
COMPARE={'>':operator.gt,'>=':operator.ge,'<':operator.lt,'<=':operator.le,'=':operator.eq,'<>':operator.ne}
PRIORITY={k:1 for k in COMPARE}|{'+':2,'-':2,'*':3,'/':3,'^':4}
FUN=OPERATIONS|{'ABS':1,'INT':65,'ROUND':126,'ROUNDDOWN':127,'ROUNDUP':128,
    'MOD':92,'POWER':107,'SQRT':139,'SIGN':133,'TRUNC':157,'CEILING':17,'FLOOR':55,
    'IF':62,'NOT':96,'AND':7,'OR':102,'MEDIAN':86,'COUNTIF':33,'SUMIF':145,'AVERAGEIF':234}
NAMES={v:k for k,v in FUN.items()}
SINGLE={'ABS','INT','SQRT','SIGN','NOT'}
AGG=set(OPERATIONS)|{'MEDIAN'}
CELL=re.compile(r'(\$?)([A-Z]{1,3})(\$?)([1-9][0-9]{0,5})')
NUMBER=r'(?:0|[1-9][0-9]{0,14})(?:\.[0-9]{1,15})?'
LEX=re.compile(r'\$?[A-Z]{1,3}\$?[1-9][0-9]{0,5}|'+NUMBER+
               r'|[A-Z]+|"[^"\x00-\x1f]{1,96}"|<>|<=|>=|[-+*/^%:<>=,()]')
MASK=(1<<64)-1


@dataclass(frozen=True)
class Node:
    tag:str
    value:object
    children:tuple=()

    def display(self):
        args=[v.display() for v in self.children]
        if self.tag=='cell':
            (r,c),(ar,ac)=self.value
            key=address(r,c)
            return '$'*ac+key[:-len(str(r+1))]+'$'*ar+str(r+1)
        if self.tag=='range':return ':'.join(args)
        if self.tag=='number':return format(self.value,'f')
        if self.tag=='text':return '"'+self.value+'"'
        if self.tag=='call':return self.value+'('+','.join(args)+')'
        if self.tag=='group':return '('+args[0]+')'
        if self.tag=='neg':return '-'+args[0]
        if self.tag=='percent':return args[0]+'%'
        return self.value.join(args)

    def bounds(self):
        lo,hi=[a.value[0] for a in self.children]
        require(all(a<=b for a,b in zip(lo,hi)) and lo!=hi,'use an ordered range of two or more cells')
        return (*lo,*hi)


def parse(source):
    require(isinstance(source,str) and 0<len(source)<=384,'use a formula of at most 384 characters')
    source=source.removeprefix('=')
    stream=LEX.findall(source)
    require(''.join(stream)==source and 0<len(stream)<=96,'unsupported character, name or formula length')
    stream=iter(stream)
    item=next(stream,None)
    def take(expected=None):
        nonlocal item
        require(item and (expected is None or item==expected),'missing formula operand or delimiter')
        current=item
        item=next(stream,None)
        return current
    def cell(x):
        q=CELL.fullmatch(x)
        require(q,'expected local A1 address')
        return Node('cell',(parse_address(q[2]+q[4]),(int(bool(q[3])),int(bool(q[1])))))
    def expr(prec=1,depth=0):
        require(depth<=24,'expression nested too deeply')
        t=take()
        if t=='(':
            lhs=Node('group',None,(expr(1,depth+1),))
            take(')')
        elif t=='-':
            lhs=Node('neg',None,(expr(5,depth+1),))
        elif t in FUN:
            take('(')
            args=[expr(1,depth+1)]
            while item==',':
                take(',')
                args.append(expr(1,depth+1))
            take(')')
            require(len(args) in (range(1,17) if t in AGG else range(2,17) if t in ('AND','OR') else
                    (1,) if t in SINGLE else (3,) if t in ('IF','SUMIF','AVERAGEIF') else (2,)),
                    'unsupported argument count for '+t)
            lhs=Node('call',t,tuple(args))
        elif re.fullmatch(NUMBER,t):
            require(len(t.replace('.','').lstrip('0'))<=15,'use at most 15 significant digits in a formula constant')
            lhs=Node('number',Decimal(t))
        elif t.startswith('"'):lhs=Node('text',t[1:-1])
        else:
            lhs=cell(t)
            if item==':':
                take(':')
                lhs=Node('range',None,(lhs,cell(take())))
                lhs.bounds()
        if item=='%':
            take('%')
            lhs=Node('percent',None,(lhs,))
        while item in PRIORITY and PRIORITY[item]>=prec:
            op=take()
            if op=='^':require(lhs.tag!='neg' and not (lhs.tag=='binary' and lhs.value=='^'),
                               'group signed and chained exponents explicitly')
            rhs=expr(PRIORITY[op]+1,depth+1)
            lhs=Node('binary',op,(lhs,rhs))
        return lhs
    result=expr()
    require(item is None,'unexpected formula operand')
    return result


def local_ref(entry,pos):
    values,fixed=entry.value
    def axis(i):
        n=values[i] if fixed[i] else values[i]-pos[i]
        return ref((n<<1)^(n>>63))+field(2,fixed[i])
    return ref(36)+field(26,axis(1))+field(27,axis(0))


def region_token(entry,pos):
    start,stop=entry.children
    lo,flags=start.value
    hi,opposite=stop.value
    # Pages partitions an axis into absolute and relative intervals. The
    # locked endpoint owns one cell. Its neighbor stays in the relative run.
    require(opposite==flags or flags in ((0,1),(1,0)) and opposite==flags[::-1] and
            all(x<y for x,y in zip(lo,hi)),'use matching anchors or opposite row and column locks on a rectangle')
    flags_raw=b''.join(field(k+1,v) for k,v in enumerate(flags+opposite))
    props={}
    def region(axis,locked,a,b):
        require(a<=b,'unsupported range orientation')
        key=2-axis+2*locked
        shift=0 if locked else pos[axis]
        a,b=a-shift,b-shift
        props[key]=ref(a&MASK)+(field(2,b&MASK) if a!=b else b'')
    for i in (0,1):
        if flags[i]==opposite[i]:
            region(i,flags[i],lo[i],hi[i])
        else:
            fixed=lo[i] if flags[i] else hi[i]
            region(i,1,fixed,fixed)
            region(i,0,lo[i]+flags[i],hi[i]-opposite[i])
    box=b''.join(field(k,v) for k,v in sorted(props.items()))+field(5,1)
    extra=field(41,ref(opposite[0])+field(2,opposite[1])+field(3,0)+field(4,0)) if any(flags+opposite) else b''
    return ref(67)+field(33,flags_raw)+field(40,box)+extra


def encoded(node,pos):
    def emit(n):
        tag,v=n.tag,n.value
        if tag=='cell':yield local_ref(n,pos)
        elif tag=='range':yield region_token(n,pos)
        elif tag=='number':
            lo,hi=unpack('<QQ',decimal_bytes(v))
            yield ref(17)+field(4,float(v),1)+field(42,lo)+field(43,hi)
        elif tag=='text':yield ref(19)+field(6,v)
        else:
            for index,arg in enumerate(n.children):
                branch=tag=='call' and v=='IF' and index>0
                if branch:yield ref(34)
                yield from emit(arg)
                if branch:yield ref(35)
            if tag=='call':yield ref(16)+field(2,FUN[v])+field(3,len(n.children))
            elif tag=='group':yield ref(25)+field(13,1)
            elif tag=='neg':yield ref(13)
            elif tag=='percent':yield ref(15)
            else:yield ref(OPS[v])
    return field(1,b''.join(field(1,x) for x in emit(node)))


def decoded(m,pos):
    """Reconstruct an expression, then demand that it compiles to exactly the source bytes."""
    stack=[]
    seq=m.sub(1).all(1)
    require(0<len(seq)<=128,'unsupported program size')
    for raw in seq:
        t=Message(raw)
        k=t.get(1)
        symbol=INVERSE.get(k)
        if symbol:
            b=stack.pop()
            a=stack.pop()
            stack.append(a+symbol+b)
        elif k==36:
            coords=[]
            fixed=[]
            for i in (0,1):
                part=t.sub(27-i)
                u=part.get(1)
                v=(u>>1)^-(u&1)
                fixed.append(part.get(2))
                require(fixed[-1] in (0,1),'bad anchor')
                coords.append(v if fixed[-1] else pos[i]+v)
            stack.append(Node('cell',(coords,fixed)).display())
        elif k==67:
            flags=[t.sub(33).get(i) for i in range(1,5)]
            require(all(x in (0,1) for x in flags),'unknown range anchors')
            def endpoint(axis,end,locked):
                part=t.sub(40,2-axis+locked*2)
                offset=0 if locked else pos[axis]
                return signed(part.get(2 if end else 1,part.get(1)))+offset
            pair=[]
            for side,fixed in enumerate((flags[:2],flags[2:])):
                value=[endpoint(i,side,v) for i,v in enumerate(fixed)]
                pair.append(Node('cell',(value,fixed)).display())
            stack.append(':'.join(pair))
        elif k==16:
            name=NAMES[t.get(2)]
            size=t.get(3)
            require(1<=size<=len(stack),'unsupported arity')
            stack[-size:]=[name+'('+','.join(stack[-size:])+')']
        elif k==17:
            val=Decimal(_decimal(t.get(42).to_bytes(8,'little')+t.get(43).to_bytes(8,'little')))
            require(-15<=val.as_tuple().exponent<=0,'unsupported literal exponent')
            stack.append(format(val,'f'))
        elif k==19:
            v=t.string(6)
            require(1<=len(v)<=96 and '"' not in v,'unsupported text constant')
            stack.append('"'+v+'"')
        elif k==13:stack[-1]='-'+stack[-1]
        elif k==15:stack[-1]+='%'
        elif k==25:stack[-1]='('+stack[-1]+')'
        elif k not in (34,35):raise FormatError('unknown formula token')
    require(len(stack)==1,'bad expression stack')
    parsed=parse(stack[0])
    require(encoded(parsed,pos)==m.raw,'noncanonical formula, use Pages')
    return parsed


def dependencies(node):
    required=set()
    optional=set()
    ranges=[]
    def visit(item,conditional):
        if item.tag=='cell':
            (optional if conditional else required).add(item.value[0])
        elif item.tag=='range':
            require(not conditional,'use Pages for range references within an IF branch')
            ranges.append(item.bounds())
        else:
            for index,child in enumerate(item.children):
                visit(child,conditional or (item.tag=='call' and item.value=='IF' and index>0))
    visit(node,False)
    require(len(set(ranges))==len(ranges),'duplicate range dependencies need Pages')
    return sorted(required|optional,key=lambda v:(v[1],v[0])),ranges,bool(optional-required)


def positions(bounds):
    a,b,i,j=bounds
    for r in range(a,i+1):
        for c in range(b,j+1):yield r,c


def explain(node):
    result=dict(expression='='+node.display())
    if node.tag=='call':result['function']=node.value
    points,rects,_=dependencies(node)
    if points:result['references']=[address(*p) for p in points]
    if len(rects)==1:result['range']=extent(rects[0])
    elif rects:result['ranges']=[extent(v) for v in rects]
    return result


def structures(nodes):
    cells,specs,links=[],[],[]
    for (r,c),node in nodes.items():
        refs,ranges,conditional=dependencies(node)
        points=b''.join(ref(row) for row,col in refs)+b''.join(field(2,col) for row,col in refs)
        cells.append(ref(c)+field(2,r)+(field(5,1) if conditional else b'')+field(6,points))
        for region in ranges:
            _,spec,link=calc_link(c,r,region)
            specs.append(spec)
            links.append(link)
    return cells,specs,links



def numeric(x):
    require(type(x) is Decimal and x.is_finite() and (x==0 or -100<=x.adjusted()<=100),
            'use ordinary decimal operands in the supported range')
    return x


def integer(x,low,high):
    x=numeric(x)
    require(low<=x<=high and x==int(x),'integer argument out of range')
    return int(x)


def power(x,y):
    k=integer(y,-12,12)
    require(x!=0 or k>0,'undefined power')
    return x**k


def predicate(x):
    if type(x) is Decimal:return lambda v:v==x
    rule=re.fullmatch(r'(<=|>=|=|<>|>|<)?(-?'+NUMBER+r')',x) if isinstance(x,str) else None
    require(rule,'only ordinary numeric criteria can be evaluated')
    return lambda v:COMPARE[rule[1] or '='](v,Decimal(rule[2]))


def compact(x):
    # ROUND in Pages discards insignificant fractional zeros.
    n=x.normalize()
    return n.quantize(Decimal(1)) if n.as_tuple().exponent>0 and n.adjusted()<34 else n


def apply(name,args):
    if name in AGG:
        nums=[numeric(v) for arg in args for v in (arg if type(arg) is list else [arg])]
        require(nums,'empty range')
        if name=='SUM':return sum(nums)
        if name=='AVERAGE':return sum(nums)/len(nums)
        if name=='MAX':return max(nums)
        if name=='MIN':return min(nums)
        if name=='COUNT':return Decimal(len(nums))
        if name=='MEDIAN':return median(nums)
        if name=='PRODUCT':return prod(nums)
    if name=='IF':
        test,a,b=args
        require(type(test) is bool and type(a)==type(b) and type(a) in (bool,Decimal,str),
                'use a Boolean condition and two branches of the same result type')
        return a if test else b
    if name in ('NOT','AND','OR'):
        require(all(type(a) is bool for a in args),'use Boolean conditions in logical functions')
        if name=='NOT':return not args[0]
        return (all if name=='AND' else any)(args)
    if name in ('COUNTIF','SUMIF','AVERAGEIF'):
        group,criterion=args[:2]
        accept=predicate(criterion)
        require(type(group) is list and (len(args)==2 or type(args[2]) is list and len(args[2])==len(group)),
                'criterion and result ranges must have the same size')
        chosen=[i for i,x in enumerate(group) if accept(numeric(x))]
        if name=='COUNTIF':return Decimal(len(chosen))
        total=sum((numeric(args[2][i]) for i in chosen),Decimal(0))
        if name=='SUMIF':return total
        require(chosen,'AVERAGEIF has no matching numbers')
        return total/len(chosen)
    x,*rest=map(numeric,args)
    if name=='ABS':return abs(x)
    if name=='INT':return x.to_integral_value(rounding=ROUND_FLOOR)
    if name=='SIGN':return Decimal((x>0)-(x<0))
    if name=='SQRT':
        require(x>=0,'square root needs a nonnegative value')
        y=x.sqrt()
        require(y*y==x and len(y.as_tuple().digits)<=16,'use Pages for inexact square roots')
        return compact(y)
    y,=rest
    if name in ('ROUND','ROUNDUP','ROUNDDOWN','TRUNC'):
        mode={'ROUND':ROUND_HALF_UP,'ROUNDUP':ROUND_UP,'ROUNDDOWN':ROUND_DOWN,'TRUNC':ROUND_DOWN}[name]
        return compact(x.quantize(Decimal(1).scaleb(-integer(y,-12,12)),rounding=mode))
    if name=='MOD':
        require(y>0,'use a positive modulus')
        return x%y if x%y>=0 else x%y+y
    if name=='POWER':return power(x,y)
    if name in ('CEILING','FLOOR'):
        require(x>=0 and y>0,'use nonnegative values with positive multiples')
        return (x/y).to_integral_value(rounding=ROUND_CEILING if name=='CEILING' else ROUND_FLOOR)*y
    raise FormatError('unmodeled function')


def evaluate_all(grid,hc,nodes):
    """Resolve forward and backward references without ever trusting another cached value."""
    nr,nc=len(grid),len(grid[0])
    cache={}
    active=set()
    count=0
    def get(pos):
        r,c=pos
        require(1<=r<nr and hc<=c<nc,'reference is outside the body of this table')
        if pos in cache:return cache[pos]
        if pos not in nodes:
            v=grid[r][c]
            if type(v) in (int,float):v=Decimal(str(v))
            return numeric(v)
        require(pos not in active and len(active)<40,'circular or excessively deep dependency')
        active.add(pos)
        result=visit(nodes[pos])
        if type(result) is Decimal:decimal_bytes(result)
        else:require(type(result) in (bool,str),'expected a scalar result')
        cache[pos]=result
        active.remove(pos)
        return result
    def visit(node):
        nonlocal count
        count+=1
        require(count<40000,'formula complexity limit')
        tag,v=node.tag,node.value
        if tag=='cell':return get(v[0])
        if tag=='number' or tag=='text':return v
        if tag=='range':
            bounds=node.bounds()
            require(bounds[2]<nr and bounds[3]<nc,'range outside table')
            return [get(p) for p in positions(bounds)]
        args=[visit(a) for a in node.children]
        if tag=='call':
            if v in ('SUMIF','AVERAGEIF'):
                a,b=[node.children[i] for i in (0,2)]
                require(a.tag==b.tag=='range','use rectangular ranges')
                def shape(arg):
                    y,x,h,w=arg.bounds()
                    return h-y,w-x
                require(shape(a)==shape(b),'ranges have different dimensions')
            return apply(v,args)
        if tag=='group':return args[0]
        x=numeric(args[0])
        if tag=='neg':return -x
        if tag=='percent':return x/100
        y=numeric(args[1])
        if v in COMPARE:return COMPARE[v](x,y)
        if v=='+':return x+y
        if v=='-':return x-y
        if v=='*':return x*y
        if v=='^':return power(x,y)
        require(v=='/' and y!=0,'invalid division')
        return x/y
    try:
        with localcontext() as ctx:
            ctx.prec=34
            ctx.Emin,ctx.Emax=-256,256
            for key,item in nodes.items():
                pts,rects,_=dependencies(item)
                require(pts or rects,'use at least one local reference')
                get(key)
        return cache
    except ArithmeticError as err:
        raise FormatError('result outside the modeled decimal range') from err


def plan(grid,hc):
    result=[list(row) for row in grid]
    nodes={}
    for r,row in enumerate(grid):
        for c,entry in enumerate(row):
            if not isinstance(entry,dict) or 'date' in entry or 'duration' in entry:continue
            require(set(entry)=={'formula'},'use one local formula per calculated cell')
            nodes[r,c]=parse(entry['formula'])
    cache=evaluate_all(grid,hc,nodes)
    lookup={}
    entries={}
    for pos,node in nodes.items():
        program=encoded(node,pos)
        k=lookup.setdefault(program,len(lookup)+1)
        entries[pos]=(k,node)
        r,c=pos
        result[r][c]=cache[pos]
    return result,entries


def lookup_rows(entries):
    seen={}
    counts={}
    for pos,(k,node) in entries.items():
        data=encoded(node,pos)
        require(seen.setdefault(k,data)==data,'unrelated expressions cannot share a key')
        counts[k]=counts.get(k,0)+1
    return [ref(k)+field(2,counts[k])+field(5,seen[k]) for k in sorted(seen)]


def inspect(d,oid,table):
    """Check program counts, calculation maps and saved results without modifying the file."""
    from .grid import LIMIT
    from .cell_edit import sole_owner
    nr,nc=table['rows'],table['columns']
    hc=table['header_columns']
    require(table['header_rows']==1 and hc in (0,1) and 2<=nr<=LIMIT[0] and 2<=nc<=LIMIT[1],
            'unmodeled table size or header roles')
    grid=[[None]*nc for _ in range(nr)]
    mid=table['model_id']
    fid=d.body(mid,6001).sub(4).rid(6)
    sole_owner(d,fid,mid)
    source=d.body(fid,6005)
    records={m.get(1):m.sub(5) for m in map(Message,source.all(3))}
    entries={}
    for item in table['cells']:
        r,c=item['row']-1,item['column']-1
        require(0<=r<nr and 0<=c<nc,'cell outside table')
        if item.get('kind')=='decimal':grid[r][c]=Decimal(item['value'])
        else:grid[r][c]=item.get('value')
        if 'formula' in item:
            k=item['formula']['id']
            entries[r,c]=(k,decoded(records[k],(r,c)))
    recipes=lookup_rows(entries)
    require(entries and 1<source.get(2)<2**31 and all(1<=k<source.get(2) for k in records)
            and source.raw==ref(3)+field(2,source.get(2))+b''.join(field(3,r) for r in recipes),
            'programs or share counts differ')
    roots=[r for r in d.of_kind(4008) if r.body.rid(11)==oid]
    require(len(roots)==1,'no unique calculation map')
    root=roots[0].body
    bid,dep=root.sub(13).rid(1),root.sub(15).rid(1)
    nodes={p:v[1] for p,v in entries.items()}
    cells,specs,links=structures(nodes)
    sole_owner(d,bid,roots[0].oid)
    require(root.get(2)==5 and root.get(4)==Message().replace(1,cells).raw and
            root.get(5)==Message().replace(2,specs).raw and root.get(13)==field(1,ref(bid)) and
            root.get(15)==(field(1,ref(dep)) if links else b'') and
            d.body(bid,4009).all(4)==cells,'dependency records differ')
    if links:
        sole_owner(d,dep,roots[0].oid)
        require(d.body(dep,4010).raw==Message(ref(5)).replace(2,links).raw,'range records differ')
    computed=evaluate_all(grid,hc,nodes)
    stale=[address(r,c) for (r,c),x in computed.items() if type(x)!=type(grid[r][c]) or x!=grid[r][c]]
    return dict(verified=not stale,stale=stale,calculated_cells=len(entries),programs=len(records),
                reused_programs=len(entries)-len(records),range_links=len(links),
                single_links=sum(len(dependencies(x)[0]) for x in nodes.values()))


def status(d,oid,table):
    try:return inspect(d,oid,table)
    except (ArithmeticError,ValueError,KeyError,TypeError,AttributeError,IndexError):
        return dict(verified=False,unmodeled=True,action='Verify formulas and recalculate in Pages.')

