# SPDX-License-Identifier: MPL-2.0
"""Flow section operations on independent native ranges. Preserve all point markers."""
from bisect import bisect_right
from .object_edit import recent
from .sheets import copy_section
from .story import put_story
from .text import RUNS,OBJECT_RUNS,DATA_RUNS,entries,plain,starts,units,runs_for,reference_table
from .util import fields,num,require
from .wire import Message,ref,field

POINT=(9,16)
RESET=(8,11,15,19,20)


def sections(m):
    """Canonical local runs for each section, including inherited paragraph styles."""
    stream=plain(m)
    parts=stream.split('\x04')
    length_total=units(stream)
    require(1<=len(parts)<=300 and length_total<=2_000_000,'too many sections or characters')
    require(all(s and s[-1] not in '\n\x05\x0c\u2029' for s in parts),
            'use Pages for empty sections or trailing empty paragraphs')
    raw=runs_for(m,17)
    require(len(raw)==len(parts) and len(set(k for _,k in raw))==len(raw),'unknown section sequence')
    by_id={}
    off=0
    for (start,key),text in zip(raw,parts):
        require(start==off and key,'section offset does not match body')
        length=units(text)
        by_id[key]=dict(first=off,length=length,text=text,runs={})
        off+=length+1
    require([i for i,_ in runs_for(m,5)]==starts(stream),'invalid body paragraph index')
    for n in RUNS:
        if n==17 or not m.get(n):continue
        rows=entries(m,n)
        require(rows and (n in POINT or rows[0].get(1)==0),'unknown initial range state')
        positions=[]
        values=[]
        for row in rows:
            tags=[x.n for x in row.fields]
            if n in DATA_RUNS:
                require(tags==[1,2,3],'unsupported paragraph metadata')
            else:
                require(tags in ([1],[1,2]) and (n not in OBJECT_RUNS or row.get(2) is None or
                        [v.n for v in row.sub(2).fields]==[1]),'unsupported range metadata')
            pos=row.get(1)
            positions.append(pos)
            val=bytes(row.replace(1,[]))
            if n==5 and not val:
                require(values,'missing paragraph style')
                val=values[-1]
            values.append(val)
        if n in POINT:
            require(all(values),'unrecognized point attachment')
        for section in by_id.values():
            a=section['first']
            end=a+section['length']
            left=bisect_right(positions,a-1)
            right=bisect_right(positions,end-1)
            items=[]
            if n not in POINT and (left==len(positions) or positions[left]!=a):
                items.append((0,values[left-1]))
            items.extend((positions[k]-a,values[k]) for k in range(left,right))
            if n in RESET and end<length_total:
                require(not values[bisect_right(positions,end)-1],
                        'use Pages for formatting spanning a section boundary')
            if n in POINT:
                require(right==len(positions) or positions[right]!=end,'attachment at a section break')
            if n not in POINT and n!=5:
                items=[p for j,p in enumerate(items) if not j or p[1]!=items[j-1][1]]
            section['runs'][n]=items
    return by_id


def build(m,parts,order):
    out='\x04'.join(parts[k]['text'] for k in order)
    require(units(out)<=2_000_000,'result would exceed story size limit')
    pos=0
    runs={}
    prior={}
    for j,key in enumerate(order):
        part=parts[key]
        runs.setdefault(17,[]).append(ref(pos)+field(2,ref(key)))
        for n,items in part['runs'].items():
            dest=runs.setdefault(n,[])
            for offset,value in items:
                same=prior.get(n)==value
                if n==5 or n in POINT or not same:
                    dest.append(ref(pos+offset)+(b'' if n==5 and same else value))
                prior[n]=value
            if n in RESET and prior.get(n) and j<len(order)-1:
                dest.append(ref(pos+part['length']))
                prior[n]=b''
        pos+=part['length']+1
    result=m.put(3,out)
    for n,rows in runs.items():
        if rows:result=result.put(n,m.sub(n).replace(1,rows))
        else:result=result.replace(n,[])
    # Compare every section's text, relative offsets, inherited styles and point IDs.
    observed=sections(result)
    require(list(observed)==order,'incorrect final section sequence')
    for key,part in observed.items():
        require(all(part[q]==parts[key][q] for q in ('length','text','runs')),
                'a section would change its formatting')
    return result


def change(editor,op):
    recent(editor.tx)
    tx=editor.tx
    doc=editor.model['document']
    require(doc['mode']=='flow' and not doc['vertical'] and doc['notes']['placement']!='document'
            and not editor.model['fixed_pages'] and all(o['placement']=='inline' for o in
            editor.model['objects'].values()),'choose a horizontal flow without fixed or anchored drawings or document endnotes')
    sid,m=editor.storage({'storage':'body'})
    parts=sections(m)
    ids=list(parts)
    if op['op']=='section_order':
        keys={'op','from','to'}
        fields(op,keys,keys)
        new=op['to']
        require(isinstance(new,list) and isinstance(op['from'],list) and
                all(type(x) is int for x in op['from']+new) and ids==op['from'] and new!=ids and
                sorted(new)==sorted(ids),'supply the current full ID list and its changed permutation')
        if doc['header_enabled'] or doc['footer_enabled']:
            owners=[x['pagination']['match_previous'] for x in editor.model['sections']]
            require(all(x is False for x in owners) or
                    (all(x is True for x in owners) and new[0]==ids[0]),
                    'unlink section running matter or keep the same first section for uniform inheritance')
        put_story(tx,build(m,parts,new),sid)
        return
    require(not doc['facing_pages'] and not doc['header_enabled'] and not doc['footer_enabled']
            and len(ids)<100,'create or split plain sections without spreads or running matter')
    keys={'op','section','name','at' if op['op']=='section_split' else 'after'}
    fields(op,keys,keys)
    source=num(op['section'],1,2**63-1,integer=True)
    require(source in ids,'unknown section')
    sec=tx.d.body(source,10011)
    uid=tx.d.body(sec.rid(23),10143).sub(4).get(1)
    require(uid,'unrecognized section template')
    added=copy_section(tx,source,uid,sec.get(30),op['name'])
    if op['op']=='section_copy':
        after=num(op['after'],0,2**63-1,integer=True)
        require(after==0 or after in ids,'choose a section ID after which to place the copy')
        runs=parts[source]['runs']
        require(not any(runs.get(k) for k in POINT) and
                not any(v for n in (11,15) for _,v in runs.get(n,[])),
                'copy text and styles only, no links, fields, images, notes or bookmarks')
        parts[added]=parts[source]
        ids.insert(0 if not after else 1+ids.index(after),added)
        result=build(m,parts,ids)
    else:
        at=num(op['at'],0,units(plain(m)),integer=True)
        entry=parts[source]
        local=at-entry['first']
        require(0<local<entry['length']-1,'split between two nonempty paragraphs')
        value=plain(m).encode('utf-16-le')
        require(value[at*2:at*2+2] in (b'\x0a\x00',b'\x05\x00',b'\x0c\x00'),
                'split at a paragraph, page or column break')
        new=(value[:at*2]+b'\x04\x00'+value[at*2+2:]).decode('utf-16-le')
        pairs=sorted([*runs_for(m,17),(at+1,added)])
        require(bytes(m.sub(17))==bytes(reference_table(runs_for(m,17))),'nonstandard section run')
        result=m.put(3,new).put(17,reference_table(pairs))
        require(added in sections(result),'new section is missing')
    put_story(tx,result,sid)
