# SPDX-License-Identifier: MPL-2.0
"""Guarded, owner-checked v5 tile updates in a single Pages table."""
from __future__ import annotations
from collections import Counter
from struct import pack,unpack_from
from .wire import Message,FormatError,ref,field
from .util import fields,num,require,string
from .grid import LIMIT
from . import cell_formats as fmt,custom_formats as custom
from .tables import scalar_cell
from .formulas import address


class Catalog:
    """A value table with row-local keys and an independently checked use count."""
    def __init__(self,tx,oid,kind,n):
        self.tx,self.oid,self.kind,self.n=tx,oid,kind,n
        item=tx.current(oid)
        require(item and item.kind==6005 and len(item.payloads)==1 and not item.infos[0].packed(5)
                and not item.infos[0].packed(6),'unexpected value table descriptor')
        self.src=src=item.body
        require(src.get(1)==kind and len(src.all(1))==len(src.all(2))==1 and
                all(x.n in (1,2,3,5) for x in src.fields) and
                (not src.all(5) or src.all(5)==[1]),'unsupported value table metadata')
        self.raw={}
        self.count=Counter()
        self.next=src.get(2)
        for row in map(Message,src.all(3)):
            key=row.get(1)
            require([x.n for x in row.fields]==[1,2,n] and row.get(2)>0 and
                    isinstance(row.get(n),bytes) and key not in self.raw and 0<key<self.next<2**31,
                    'unexpected value record or use count')
            self.raw[key]=row.get(n)
            self.count[key]=row.get(2)
        self.by_value={v:k for k,v in self.raw.items()}

    def intern(self,raw):
        if raw in self.by_value:return self.by_value[raw]
        ident=self.next
        require(ident<2**31-1,'table key overflow')
        self.next+=1
        self.raw[ident]=raw
        self.by_value[raw]=ident
        return ident

    def verify(self,usage):
        require(self.count==usage and set(usage)==set(self.raw),'shared table reference counts differ')

    def save(self,usage):
        if self.count==usage:return
        require(set(usage)<=self.raw.keys(),'missing lookup key')
        rec=[ref(k)+field(2,usage[k])+field(self.n,v) for k,v in self.raw.items() if usage[k]]
        self.tx.update(self.oid,self.src.put(2,self.next).replace(3,rec))


def read_row(m,columns):
    require(m.get(5)==5 and not m.get(8) and len(m.get(7,b''))==510 and
            len(m.all(6))==len(m.all(7))==1,'unrecognized row encoding')
    buf=m.get(6)
    cols=[(j,p) for j,p in enumerate(unpack_from('<255H',m.get(7))) if p!=65535]
    require(len(cols)==m.get(2) and (not cols or cols[0][1]==0),'unexpected tile row count or offset')
    for k,(j,p) in enumerate(cols):
        end=cols[k+1][1] if k+1<len(cols) else len(buf)
        require(0<=p<end<=len(buf) and j<columns,'invalid cell boundary')
        yield j,p,buf[p:end]


def scalar_parts(buf,styles=False,rules=False):
    slots=fmt.unpack(buf)
    typ=buf[1]
    parts=set(slots)
    allowed={0,1,2,3,9,12,*fmt.BIT_NAMES}
    if styles:allowed.update((5,6))
    if rules and {7,8}<=parts:allowed.update((7,8))
    require(typ in fmt.SLOT and buf[2:4]==b'\0\0' and buf[4] in (0,1,2) and not buf[5]
            and (buf[6]&~143)==0 and buf[7]==(8 if typ==10 else 0) and
            not parts-allowed and 12 in parts and (9 not in parts or typ in (2,3,6)),
            'unsupported cell style, revision or formula')
    bit,_,_,cat=fmt.SLOT[typ]
    require(fmt.get_slot(slots,12)==cat and bit in parts and
            parts & set(range(5))=={{2:0,10:0,5:2,7:1,3:3,6:1}[typ]},
            'unexpected value or active category')
    return slots


class Grid:
    def __init__(self,tx,object_id,*,styles=False,rules=False,merges=False):
        from .cell_edit import sole_owner
        self.tx=tx
        d=tx.d
        oid=num(object_id,1,2**63-1,integer=True)
        mid=d.body(oid,6000).rid(2)
        self.mid=mid
        self.model=m=tx.current(mid).body
        self.shape=(m.get(6),m.get(7))
        self.hc=m.get(10,0)
        self.hr=m.get(9,0)
        self.fr=m.get(11,0)
        self.store=s=m.sub(4)
        require(1<=len(d.of_kind(6001))<=8 and 2<=self.shape[0]<=LIMIT[0]
                and 2<=self.shape[1]<=LIMIT[1] and 0<=self.hc<self.shape[1] and self.hc<=5
                and 0<=self.hr<=5 and 0<=self.fr<=5 and self.hr+self.fr<self.shape[0]
                and len(s.sub(3).all(1))==1 and not m.get(52)
                and (merges or not m.sub(47,2).all(3)),'choose a small, unmerged one-tile table')
        self.tid=s.sub(3,1).rid(2)
        for key,owner in [(mid,oid),(self.tid,mid),(s.rid(22),mid),(s.rid(4),mid)]:
            sole_owner(d,key,owner)
        self.tile=tx.current(self.tid).body
        require(self.tile.get(6)==5 and self.tile.get(4)==self.shape[0]
                and len(tx.current(self.tid).payloads)==1,'wrong table tile')
        self.strings=Catalog(tx,s.rid(4),1,3)
        self.formats=Catalog(tx,s.rid(22),2,6)
        self.custom=custom.registry(d,tx)
        self.rows=list(map(Message,self.tile.all(5)))
        require([m.get(1) for m in self.rows]==list(range(self.shape[0])),'missing rows in table')
        self.parts={}
        self.headers={}
        self.original={}
        for r,row in enumerate(self.rows):
            for c,_,raw in read_row(row,self.shape[1]):
                self.parts[r,c]=scalar_parts(raw,styles,rules)
                if raw[4]==2:
                    bit,mask,_,_=fmt.SLOT[raw[1]]
                    tag=self.formats.raw.get(fmt.get_slot(self.parts[r,c],bit))
                    require(raw[6]&mask and tag and custom.recognized(custom.resolve(tag,self.custom)),
                            'unknown custom format flags or missing definition')
                self.headers[r,c]=bytearray(raw[:8])
                self.original[r,c]=raw
        strings,formats=self.counts()
        self.strings.verify(strings)
        self.formats.verify(formats)
        self.styles={}
        if styles:
            from .cell_styles import inspect_grid
            self.styles=inspect_grid(self)
        self.rules={}
        if rules:
            from .highlights import inspect_grid
            self.rules=inspect_grid(self)

    def counts(self):
        text=Counter()
        formats=Counter()
        for v in self.parts.values():
            if 3 in v:text[fmt.get_slot(v,3)]+=1
            for k in v.keys()&fmt.BIT_NAMES.keys():formats[fmt.get_slot(v,k)]+=1
        return text,formats

    def save(self):
        tx=self.tx
        changes=0
        output=[]
        for r,row in enumerate(self.rows):
            buf=bytearray()
            offsets=[65535]*255
            modified=False
            for c in range(self.shape[1]):
                pos=r,c
                if pos not in self.parts:continue
                raw=fmt.pack_cell(self.headers[pos],self.parts[pos])
                if self.original[pos]!=raw:
                    changes+=1
                    modified=True
                offsets[c]=len(buf)
                buf.extend(raw)
            require(len(buf)<65535,'tile row too long')
            output.append(row.put(6,bytes(buf)).put(7,pack('<255H',*offsets)) if modified else row)
        require(changes,'cell values or formats unchanged')
        tx.update(self.tid,self.tile.replace(5,output))
        counts=self.counts()
        self.strings.save(counts[0])
        self.formats.save(counts[1])

    def select(self,key):
        require(key in self.parts,'pick a nonempty cell at '+address(*key))
        return self.headers[key],self.parts[key]

    def active(self,key):
        header,parts=self.select(key)
        bit,mask,_,_=fmt.SLOT[header[1]]
        raw=self.formats.raw[fmt.get_slot(parts,bit)]
        data=custom.resolve(raw,self.custom) if self.custom else fmt.decode(raw)
        require(data['kind']!='unmodeled','use Pages for unfamiliar formats')
        if not header[6]&mask:return 'automatic'
        return data

    def apply(self,key,target,previous=None):
        h,p=self.select(key)
        prev=self.active(key)
        old_type=h[1]
        old_bit,old_mask,kind,_=fmt.SLOT[old_type]
        value=unpack_from('<d',p[1])[0] if old_type==7 else None
        if previous is not None:
            if custom.recognized(previous):
                custom.encode(self.tx,previous)
                guard=previous
            else:
                guard=('automatic' if previous in ('automatic',{'kind':'automatic'})
                       else fmt.decode(fmt.encode(previous,value)))
            require(guard==prev,'old data format changed at '+address(*key))
        if custom.recognized(target):
            custom.eligible(self,key,old_type,target)
            require(prev!=target and (h[4]==2)==custom.recognized(prev),'ambiguous or unchanged custom format')
            raw=custom.encode(self.tx,target,create=True)
            self.custom[Message(raw).get(41)]=dict(target)
            h[4]=2
            h[6]|=old_mask
            fmt.put_slot(p,old_bit,self.formats.intern(raw))
            return
        if custom.recognized(prev):
            custom.eligible(self,key,old_type,prev)
            new=target.get('kind') if isinstance(target,dict) else target
            require(h[4]==2 and new in {2:('automatic','number'),3:('text',),5:('date',)}[old_type],
                    'reset to a compatible built-in format first')
            h[4]=0
        if target=='automatic' or isinstance(target,dict) and target.get('kind')=='automatic':
            require(old_type==2 and 9 not in p,'automatic decimal precision requires a literal number')
            chosen=fields(target,{'kind','decimals'}) if isinstance(target,dict) else {}
            decimals=chosen.get('decimals','auto')
            raw=fmt.DEFAULT if decimals=='auto' else fmt.encode(dict(kind='number',decimals=decimals))
            h[6]&=~old_mask
            fmt.put_slot(p,old_bit,self.formats.intern(raw))
            return
        raw=fmt.encode(target,value)
        parsed=fmt.decode(raw)
        require(parsed['kind'] in fmt.KINDS and fmt.KINDS[parsed['kind']]==kind,
                'the requested data format needs a different underlying value type')
        typ=10 if parsed['kind']=='currency' else 2 if kind=='decimal' else old_type
        require(not (typ==10 and 9 in p),'use Pages for a currency formula')
        bit,mask,_,cat=fmt.SLOT[typ]
        # Only implicit defaults disappear on a type switch. A prior explicit
        # format is retained for the inactive category, as in control 416.
        if old_bit!=bit and not h[6]&old_mask:del p[old_bit]
        if bit in p:
            current=custom.resolve(self.formats.raw[fmt.get_slot(p,bit)],self.custom)
            require(current['kind']!='unmodeled','retain this unsupported secondary format in Pages')
        h[1]=typ
        h[6]|=mask
        h[7]=8 if typ==10 else 0
        fmt.put_slot(p,12,cat)
        fmt.put_slot(p,bit,self.formats.intern(raw))

    def typed(self,key,data,*,old=None):
        """Turn one explicit new value into a real date or elapsed-time cell."""
        fields(data,{'date','duration','format'})
        require(('date' in data)^('duration' in data),'select date or duration')
        h,p=self.select(key)
        require(key[0]>=self.hr and key[1]>=self.hc and 9 not in p,'unsupported typed header or formula')
        if old is None:
            require(self.tx.created and h[1]==2 and set(p)=={0,12,13} and not h[6],
                    'expected numeric authoring placeholder')
            del p[0],p[13]
        else:
            # Literal conversion is explicit and never casts formulas, headers,
            # linked values or rich text to an inferred type.
            require(not self.store.rid(6) or not self.tx.current(self.store.rid(6)).body.all(3),
                    'the table contains formulas')
            require(h[1]==3 and 3 in p and 17 in p and self.active(key)=='automatic'
                    and self.strings.raw[fmt.get_slot(p,3)].decode('utf8')==string(old,multiline=True),
                    'select an exact plain text literal')
            del p[3],p[17]
        if 'date' in data:
            typ=5
            p[2]=pack('<d',fmt.date_number(data['date']))
            value=None
            fmt_data=data.get('format',dict(kind='date',pattern='yyyy-MM-dd H:mm:ss' if 'T' in data['date'] else 'yyyy-MM-dd'))
        else:
            typ=7
            value=fmt.duration_number(data['duration'])
            p[1]=pack('<d',value)
            fmt_data=data.get('format','duration')
        bit,mask,kind,cat=fmt.SLOT[typ]
        raw=fmt.encode(fmt_data,value)
        require(fmt.decode(raw)['kind']==kind,'choose the corresponding date or duration format')
        if bit in p:require(fmt.decode(self.formats.raw[fmt.get_slot(p,bit)])['kind']==kind,
                            'preserve unsupported inactive data')
        h[1]=typ
        h[6]|=mask
        fmt.put_slot(p,12,cat)
        fmt.put_slot(p,bit,self.formats.intern(raw))


def author(tx,oid,grid,formats):
    typed={(i,j):v for i,row in enumerate(grid) for j,v in enumerate(row) if isinstance(v,dict)}
    require(isinstance(formats,dict),'formats takes an address-to-format map')
    if not typed and not formats:return
    sheet=Grid(tx,oid)
    for k,v in typed.items():sheet.typed(k,v)
    targets=set()
    for region,data in formats.items():
        for key in fmt.rectangle(region,sheet.shape):
            require(key not in targets and (key not in typed or 'format' not in typed[key]),
                    'overlapping cell format instructions')
            sheet.apply(key,data)
            targets.add(key)
    sheet.save()


def edit(editor,op):
    editor.drawable(op.get('object'),('table',))
    sheet=Grid(editor.tx,op['object'],styles=True,rules=op['op']=='cell_format')
    if op['op']=='cell_format':
        keys={'op','object','range','from','to'}
        fields(op,keys,keys)
        require(op['from'] is not None,'supply the current data format')
        for key in fmt.rectangle(op['range'],sheet.shape):
            sheet.apply(key,op['to'],op['from'])
    else:
        fields(op,{'op','object','items'},{'op','object','items'})
        changes=op['items']
        require(isinstance(changes,list) and 1<=len(changes)<=300,'choose 1–300 literal cells')
        seen=set()
        for row in changes:
            fields(row,{'cell','old','new'},{'cell','old','new'})
            pos=fmt.rectangle(row['cell'],sheet.shape)
            require(len(pos)==1 and pos[0] not in seen and isinstance(row['old'],str),
                    'one exact source string per cell')
            seen.add(pos[0])
            sheet.typed(pos[0],row['new'],old=row['old'])
    sheet.save()

