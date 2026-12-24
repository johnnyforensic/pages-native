# SPDX-License-Identifier: MPL-2.0
"""Conservative body break edits. All match positions count UTF-16 units."""
from .edit import active,boundary
from .object_edit import recent
from .read import resolve_style
from .text import RUNS,entries,starts,units,plain,utf16slice,runs_for
from .util import enum,fields,num,require
from .wire import Message,ref

CODES={'none':'','paragraph':'\n','column':'\x0c','page':'\x05'}


def change(editor,op):
    tx=editor.tx
    recent(tx)
    keys={'op','storage','at','from','to'}
    fields(op,keys,keys)
    sid,m=editor.storage(op)
    require(sid==tx.root and m.get(1)==0 and not editor.model['document']['vertical'],
            'choose a horizontal word-processing body')
    value=plain(m)
    old=CODES[enum(op['from'],CODES)]
    new=CODES[enum(op['to'],CODES)]
    require(new!=old and ({op['from'],op['to']} & {'page','column'}),
            'include a page or column break on one side')
    at=num(op['at'],0,units(value)-len(old),integer=True)
    left=len(utf16slice(value,0,at))
    require(value.startswith(old,left) and boundary(value,left) and boundary(value,left+len(old)),
            'expected a whole character boundary or a matching break')
    require([i for i,_ in runs_for(m,5)]==starts(value),'unknown body paragraph indexing')
    require(not any(active(m,n,at) for n in (8,11,15,28)),
            'place the break away from character formatting, links, bookmarks and drop caps')
    require(not any(at==p and refid for n in (9,16) for p,refid in runs_for(m,n)),
            'insert the break away from an attachment or note marker')
    if new=='\x0c':
        style=resolve_style(editor.model['styles'],active(m,12,at))
        require(style.get('columns',0)>1,'column break needs multiple columns')
    if (old=='\x05')!=(new=='\x05'):
        sheet=1+sum(ch in '\x04\x05' for ch in value[:left])
        require(not any(p>sheet for p in editor.model['fixed_pages']),
                'move later fixed items in Pages before changing pagination')
    out=value[:left]+new+value[left+len(old):]
    require(boundary(out,left) and boundary(out,left+len(new)) and units(out)<=2_000_000,
            'the change would merge character sequences or exceed the story limit')
    result=m.replace(3,[out] if out else [])
    delta=len(new)-len(old)
    if delta:
        for n in RUNS:
            if not m.get(n):continue
            rows=[]
            for item in entries(m,n):
                pos=item.get(1)
                if n==5 and delta<0 and pos==at+1:
                    require([f.n for f in item.fields] in ([1],[1,2]) and
                            item.rid(2) in (None,active(m,5,at)),
                            'removal would discard a distinct paragraph style')
                    continue
                if delta<0 and pos==at+1:
                    require(n not in (6,7,12,14,17,24,28),
                            'removal would change a list, section or paragraph boundary')
                if pos>at:item=item.put(1,pos+delta)
                if rows and rows[-1].get(1)==item.get(1):
                    require(n in (19,20) and [f.n for f in rows[-1].fields] in ([1],[1,2]),
                            'removal would collapse unrelated formatting')
                    rows.pop()
                rows.append(item)
            if n==5 and delta>0:
                rows.append(Message(ref(at+1)))
                rows.sort(key=lambda row:row.get(1))
            result=result.put(n,m.sub(n).replace(1,rows))
    require([i for i,_ in runs_for(result,5)]==starts(out),'new paragraph boundary was lost')
    tx.update(sid,result)
