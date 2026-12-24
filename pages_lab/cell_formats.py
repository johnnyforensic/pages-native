# SPDX-License-Identifier: MPL-2.0
"""Typed formats in Pages 16 single-tile tables.

Keep raw signed values, active formats and retained inactive formats separate.
The slot numbers below are bit positions in the v5 cell flags. The native
lookup keys are local and are deliberately not used as semantic IDs.
"""
from __future__ import annotations
from collections import Counter
from datetime import datetime,timedelta
from decimal import Decimal
from hashlib import sha256
from math import isfinite
from struct import pack,unpack_from,iter_unpack
import re
from .wire import Message,FormatError,ref,field
from .util import fields,require,flag,enum,num,string
from .formulas import parse_range,address
from .grid import LIMIT

# Codes measured on 383–457. The symbol mapping is for local en_US PDF checks.
NEG=('minus','red','parentheses','red-parentheses')
CURRENCIES={'USD':'$','EUR':'€','GBP':'£','JPY':'¥'}
NUMS={256:'number',257:'currency',258:'percentage',259:'scientific'}
PRECISIONS={'digits-1':2**32-1,'digits-2':2**32-2,'digits-3':2**32-3,
            'halves':2,'quarters':4,'eighths':8,'sixteenths':16,'tenths':10,'hundredths':100}
DATES=('','EEEE, MMMM d, yyyy','EEE, MMM d, yyyy','MMMM d, yyyy','MMM d, yyyy',
       'MMMM d','MMMM yyyy','MMMM','yyyy','M/d','M/d/yyyy','MM/dd/yyyy','M/d/yy','MM/dd/yy','yyyy-MM-dd')
TIMES=('','h a','h:mm\u202fa','h:mm:ss\u202fa','H:mm','H:mm:ss','h:mm a')
PATTERNS={' '.join(t for t in (d,h) if t):(d,h) for d in DATES for h in TIMES if d or h}
# Pages' default after detaching a custom date. Keep the single-year token.
PATTERNS['y-MM-dd h:mm\u202fa']=('y-MM-dd','h:mm\u202fa')
UNITS=('weeks','days','hours','minutes','seconds','milliseconds')
UNAMES=('digital','abbreviated','words')
MILLIS=(604800000,86400000,3600000,60000,1000,1)
EPOCH=datetime(2001,1,1)
# slot, flags for an explicit choice, scalar kind, default display category
SLOT={2:(13,1,'decimal',1),10:(14,2,'decimal',2),5:(15,8,'date',3),7:(16,4,'duration',4),
      3:(17,128,'string',5),6:(18,0,'boolean',6)}
BIT_NAMES={13:'number',14:'currency',15:'date',16:'duration',17:'text',18:'boolean'}
KINDS={**{k:'decimal' for k in (*NUMS.values(),'fraction','numeral')},
       'text':'string','date':'date','duration':'duration'}
WIDTHS={0:16,1:8,2:8}
DEFAULT=ref(256)+field(2,253)+field(4,0)+field(5,0)


def date_number(value):
    """Local wall-clock components, without zone conversion."""
    require(isinstance(value,str) and re.fullmatch(r'\d{4}-\d\d-\d\d(?:T\d\d:\d\d(?::\d\d)?)?',value),
            'use YYYY-MM-DD or local YYYY-MM-DDTHH:MM:SS without a zone')
    try:dt=datetime.fromisoformat(value)
    except ValueError:raise FormatError('invalid calendar value') from None
    require(1583<=dt.year<=9999,'use a modern Gregorian date')
    return (dt-EPOCH).total_seconds()


def duration_number(value):
    num(value,-3155760000,3155760000)
    require(Decimal(str(value))*1000==int(Decimal(str(value))*1000),'use whole milliseconds')
    return float(value)


def temporal(typ,data):
    seconds=unpack_from('<d',data,12)[0]
    require(isfinite(seconds),'non-finite time cell')
    if typ==7:return dict(kind='duration',value=seconds)
    try:dt=EPOCH+timedelta(seconds=seconds)
    except (ValueError,OverflowError):raise FormatError('unsupported date range') from None
    return dict(kind='date',value=dt.isoformat())


def duration_defaults(value):
    ms=abs(round(duration_number(value)*1000))
    first=next((k for k,scale in enumerate(MILLIS) if ms>=scale),4)
    last=next((k for k in range(first,6) if ms%MILLIS[k]==0),5)
    return UNITS[first],UNITS[last]


def encode(spec,value=None):
    """Build one known native format. Values are validated before mutating a tile."""
    if isinstance(spec,str):spec={'kind':spec}
    require(isinstance(spec,dict) and type(spec.get('kind')) is str,'specify a cell format kind')
    kind=enum(spec['kind'],KINDS)
    if kind in NUMS.values():
        extra={'currency','accounting'} if kind=='currency' else set()
        if kind!='scientific':extra|={'negative','thousands'}
        fields(spec,{'kind','decimals'}|extra)
        places=spec.get('decimals',2 if kind=='currency' else 'auto')
        if places=='auto' and kind!='currency':places=253
        else:num(places,0,12,integer=True)
        negative=NEG.index(enum(spec.get('negative','minus'),NEG))
        group=flag(spec.get('thousands',False))
        code=next(k for k,v in NUMS.items() if v==kind)
        raw=ref(code)+field(2,places)
        if kind=='currency':
            code=enum(spec.get('currency','USD'),CURRENCIES)
            raw+=field(3,code)
        raw+=field(4,negative)+field(5,int(group))
        if kind=='currency':
            accounting=flag(spec.get('accounting',False))
            require(not accounting or not negative,'accounting controls negative signs')
            raw+=field(6,int(accounting))
        return raw
    if kind=='numeral':
        fields(spec,{'kind','base','places','complement'})
        base=num(spec.get('base',10),2,36,integer=True)
        places=num(spec.get('places',0),0,32,integer=True)
        comp=flag(spec.get('complement',False))
        require(not comp or base in (2,8,16),'choose binary, octal or hex for complement')
        return ref(269)+field(8,base)+field(9,places)+field(10,int(not comp))
    if kind=='fraction':
        fields(spec,{'kind','accuracy'})
        return ref(262)+field(11,PRECISIONS[enum(spec.get('accuracy','digits-3'),PRECISIONS)])
    if kind=='text':
        fields(spec,{'kind'})
        return ref(260)
    if kind=='date':
        fields(spec,{'kind','pattern'})
        return ref(261)+field(14,enum(spec.get('pattern','yyyy-MM-dd'),PATTERNS))
    fields(spec,{'kind','style','largest','smallest','automatic'})
    style=UNAMES.index(enum(spec.get('style','abbreviated'),UNAMES))
    auto=flag(spec.get('automatic',not ('largest' in spec or 'smallest' in spec)))
    first,last=duration_defaults(value) if value is not None and auto else ('hours','seconds')
    first=UNITS.index(enum(spec.get('largest',first),UNITS))
    last=UNITS.index(enum(spec.get('smallest',last),UNITS))
    require(first<=last,'duration units must be in descending order')
    return ref(268)+field(7,style)+field(15,1<<first)+field(16,1<<last)+field(40,int(auto))


def decode(raw):
    """Verify the whole message before presenting an editable format."""
    m=Message(raw)
    code=m.get(1)
    try:
        if code in NUMS:
            spec=dict(kind=NUMS[code],decimals='auto' if m.get(2)==253 else m.get(2))
            if code!=259:spec.update(negative=NEG[m.get(4)],thousands=bool(m.get(5)))
            if code==257:spec.update(currency=m.string(3),accounting=bool(m.get(6)))
        elif code==269:spec=dict(kind='numeral',base=m.get(8),places=m.get(9),complement=not m.get(10))
        elif code==262:spec=dict(kind='fraction',accuracy=next(k for k,v in PRECISIONS.items() if v==m.get(11)))
        elif code==260:spec=dict(kind='text')
        elif code==261:spec=dict(kind='date',pattern=m.string(14))
        elif code==268:
            spec=dict(kind='duration',style=UNAMES[m.get(7)],automatic=bool(m.get(40)),
                      largest=UNITS[m.get(15).bit_length()-1],smallest=UNITS[m.get(16).bit_length()-1])
        elif raw==ref(1):return dict(kind='boolean')
        else:raise FormatError('unmapped format code')
        if encode(spec)==raw:return spec
    except (FormatError,StopIteration,AttributeError,IndexError,TypeError,ValueError):pass
    return dict(kind='unmodeled',code=code if isinstance(code,int) else None,sha256=sha256(raw).hexdigest())


def unpack(buf):
    """Split a v5 cell into byte-preserving, flag-ordered slots."""
    require(len(buf)>=12 and buf[0]==5,'expected a version 5 cell')
    mask=unpack_from('<I',buf,8)[0]
    result={}
    place=12
    require(not mask>>22,'unknown extended cell flags')
    for bit in range(mask.bit_length()):
        if mask&(1<<bit):
            n=WIDTHS.get(bit,4)
            result[bit]=buf[place:place+n]
            place+=n
    require(place==len(buf),'unexpected trailing or missing cell data')
    return result


def put_slot(slots,bit,n):
    slots[bit]=pack('<I',n)


def get_slot(slots,bit):
    return int.from_bytes(slots[bit],'little')


def pack_cell(header,parts):
    require(len(header)==8 and all(len(raw)==WIDTHS.get(k,4) for k,raw in parts.items()),
            'invalid cell parts')
    return bytes(header)+pack('<I',sum(1<<k for k in parts))+b''.join(v for k,v in sorted(parts.items()))


def lookup(d,store):
    fid=store.rid(22)
    if fid and fid in d.objects and d.objects[fid].kind==6005:
        return {r.get(1):r.get(6) for r in map(Message,d.body(fid).all(3)) if r.get(6)}
    return {}


def describe(buf,formats,custom=None):
    """Extract active and dormant settings. Elide unchanged automatic defaults."""
    if not buf or buf[0]!=5 or buf[1] not in SLOT:return {}
    bit,explicit,_,_=SLOT[buf[1]]
    try:
        slots=unpack(buf)
        mask=buf[6]
        known={}
        for k in sorted(set(slots)&set(BIT_NAMES)):
            key=get_slot(slots,k)
            if key in formats:
                from .custom_formats import resolve
                known[k]=resolve(formats[key],custom) if custom and buf[4]==2 else decode(formats[key])
            else:known[k]={'kind':'unmodeled','missing_id':key}
        out={}
        active=known.get(bit)
        if active and (mask&explicit or buf[1] in (5,7,10) or active.get('kind')=='unmodeled'):
            out['data_format']=active
            if not mask&explicit:out['automatic_format']=True
        if bit in known and not mask&explicit and buf[1]==2 and formats.get(get_slot(slots,bit))!=DEFAULT:
            out.update(data_format=active,automatic_format=True)
        if any(k!=bit for k in known):out['retained_formats']={BIT_NAMES[k]:v for k,v in known.items() if k!=bit}
        if mask&explicit and bit not in known:out['data_format']={'kind':'unmodeled','missing_slot':bit}
        return out
    except (ValueError,TypeError,IndexError):
        return {'data_format':dict(kind='unmodeled',sha256=sha256(buf).hexdigest())}


def rectangle(label,shape):
    string(label,limit=24)
    a,b,u,v=parse_range(label if ':' in label else label+':'+label)
    require(0<=a<=u<shape[0] and 0<=b<=v<shape[1],'cell range outside the table')
    return [(i,j) for i in range(a,u+1) for j in range(b,v+1)]

