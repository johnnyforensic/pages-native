# SPDX-License-Identifier: MPL-2.0
"""StorageArchive boundaries. Every wire index counts UTF-16 code units."""
from __future__ import annotations
from bisect import bisect_right
from .wire import Message, field, ref, FormatError
from .util import require

OBJECT_RUNS={5:'paragraph',7:'list',8:'character',9:'attachment',11:'field',
             12:'layout',15:'bookmark',16:'footnote',17:'section',18:'ruby',
             21:'insertion',22:'deletion',23:'highlight',28:'drop_cap'}
DATA_RUNS={6:'paragraph_data',14:'list_start',24:'bidi'}
STRING_RUNS={19:'language',20:'dictation'}
RUNS={**OBJECT_RUNS,**DATA_RUNS,**STRING_RUNS}
BREAKS={'\n':'paragraph','\x04':'section','\x05':'page','\x0c':'column',
        '\u2028':'line','\u2029':'paragraph'}
STORY_KINDS={0:'body',1:'header/footer',2:'footnote',3:'text box',4:'note',5:'cell',
             6:'unclassified',7:'table of contents'}
SPECIAL='\x04\x05\x0c\x0e\ufffc'

def units(text):
    return len(text.encode('utf-16-le'))//2

def plain(m):
    return ''.join(x.decode('utf-8') for x in m.all(3))

def utf16slice(text,start,end=None):
    try:
        return text.encode('utf-16-le')[2*start:None if end is None else 2*end].decode('utf-16-le')
    except UnicodeError as exc:
        raise FormatError("range splits a surrogate pair") from exc

def offsets(text):
    at=0
    for c in text:
        yield at,c
        at+=1+(ord(c)>0xffff)

def starts(text):
    return [0]+[i+1 for i,c in offsets(text) if c in '\n\x04\x05\x0c\u2029']

def entries(m,n):
    return [Message(x) for x in m.sub(n).all(1)]

def table(rows):
    return Message(b''.join(field(1,row) for row in rows))

def reference_table(pairs):
    return table(ref(offset)+(field(2,ref(oid)) if oid is not None else b'') for offset,oid in pairs)

def data_table(pairs):
    return table(ref(offset)+field(2,a)+field(3,b) for offset,a,b in pairs)

def runs_for(m,n):
    return [(x.get(1),x.rid(2)) for x in entries(m,n)]

def refs_for(m):
    # Storage.style_sheet is a weak reference. Keep it out of MessageInfo.5.
    return list(dict.fromkeys(v for n in (5,7,8,12,17,9,11,15,16,18,21,22,23,28)
                              for _,v in runs_for(m,n) if v is not None))

def compact(pairs):
    result=[]
    for start,val in pairs:
        if result and result[-1][0]==start:
            result.pop()
        if not result or result[-1][1]!=val:
            result.append((start,val))
    return result

def spans(m,n,end):
    runs=runs_for(m,n)
    return [(p,q,r) for (p,r),(q,_) in zip(runs,runs[1:]+[(end,None)]) if r is not None and q>p]

def revision_text(m,reading):
    raw=plain(m)
    if reading=='raw':return raw
    require(reading in ('current','original'),'unknown revision view')
    stream=raw.encode('utf-16-le')
    n=22 if reading=='current' else 21
    pos=0
    pieces=[]
    for start,end,_ in spans(m,n,len(stream)//2):
        require(pos<=start<end<=len(stream)//2,'invalid revision range')
        pieces.append(stream[2*pos:2*start])
        pos=end
    return (b''.join(pieces)+stream[2*pos:]).decode('utf-16-le')

def story(d,oid):
    m=d.body(oid)
    text=plain(m)
    kind=m.get(1,3)
    out={'storage_id':oid,'role':STORY_KINDS.get(kind,'unknown'),'kind':kind,
         'in_document':bool(m.get(10)),'text':text,'utf16_units':units(text),'runs':{}}
    unknown=sorted({v.n for v in m.fields}-set(RUNS)-{1,2,3,4,10,25})
    if unknown:out['other_fields']=unknown
    for n,name in sorted(RUNS.items()):
        if m.get(n) is None:continue
        rows=[]
        for e in entries(m,n):
            row={'offset':e.get(1)}
            if n in OBJECT_RUNS:
                target=e.rid(2)
                row['ref']=target
                if target in d.objects:
                    r=d.objects[target]
                    row['type']=r.kind
                    if r.kind in (2034,2035,2036,2039,2042):
                        from .fields import describe
                        row.update(describe(r))
                    if r.kind==2031:
                        row['field']='placeholder'
                        row['placeholder_kind']=r.body.get(2)
                    if r.kind==2032:row['url']=r.body.string(2)
                    if r.kind==2003:row['drawable']=r.body.rid(1)
                    if r.kind==2241:row['drawable']=r.body.sub(1).rid(1)
                    if r.kind==2010:
                        row['field']='cached_page'
                        row['cached']=r.body.string(2)
                    if r.kind==2008:row['note']=r.body.rid(2)
                    if r.kind==2043:
                        from .pagination import format_name
                        row['number_format']=format_name(r.body)
                        row['field']={0:'page',1:'pages'}.get(r.body.sub(1).get(2,0),'unknown')
                    if r.kind==2004 and r.body.get(2)==2:row['field']='footnote_mark'
                    if r.kind==2013:row['comment']=r.body.rid(1)
            elif n in DATA_RUNS:
                row.update(first=e.get(2),second=e.get(3))
            elif n in STRING_RUNS:
                row['value']=e.string(2)
            rows.append(row)
        if rows:out['runs'][name]=rows
    if m.get(21) or m.get(22):
        out['current_text']=revision_text(m,'current')
        out['original_text']=revision_text(m,'original')
    return out

def style_at(rows,pos):
    if not rows:return None
    i=bisect_right([r['offset'] for r in rows],pos)-1
    return rows[i].get('ref') if i>=0 else None
