# SPDX-License-Identifier: MPL-2.0
"""Convert only empty-body canvases whose two modes share the full native page graph."""
from .util import require,fields,enum,num
from .text import plain,runs_for
from .wire import field
from math import floor,inf


def canvas_frames(n,mode,area):
    """Canonical page records for section-only empty canvases.

    ViewState 10131.5 contains one item per section. Switching only the
    document option can leave a phantom accessible body on every page.
    """
    enabled=int(mode=='flow')
    def pair(x,y,wire=0):return field(1,x,wire)+field(2,y,wire)
    empty=pair(0,0)
    offset=pair(0,0,1) if enabled else pair(inf,inf,1)
    size=pair(area[0],floor(area[1]),1) if enabled else pair(0,0,1)
    for i in range(n):
        length=int(i<n-1)
        used=length*enabled
        rect=(field(3,pair(i,length))+field(4,i+used)+field(5,pair(i,used))+
              field(6,enabled)+field(7,enabled)+field(8,offset)+field(9,size)+
              field(10,enabled-int(used))+field(11,0)+field(12,0)+field(13,used))
        page=(field(1,1 if enabled else 6)+field(2,rect)+field(3,empty)+field(4,empty)+
              field(10,53)+field(11,3)+field(18,i)+field(19,0)+field(20,b''))
        yield field(1,page)+field(2,i)


def cached_canvas(d,n,before,area):
    records=d.of_kind(10131)
    vid=d.body(1).sub(15).rid(5)
    if not vid and not records:return None
    require(vid and len(records)==1,'multiple, incomplete or unrecognized view states')
    record=records[0]
    owner=d.body(vid,210).rid(1)
    require(d.body(owner,10147).rid(1)==record.oid and
            d.location[vid]==d.location[record.oid] and len(record.payloads)==1 and
            not record.infos[0].packed(5) and not record.infos[0].packed(6),
            'unexpected page cache ownership')
    cache=record.body
    require([f.n for f in cache.fields]==[1,2,3,4]+[5]*n+[6,8] and
            [cache.get(k) for k in (1,2,3,4,6,8)]==[n,0,n,n,n-1,27003000] and
            cache.all(5)==list(canvas_frames(n,before,area)),
            'unsupported, stale or nonempty page cache. Convert in Pages')
    return record



def change(editor,op):
    keys={'op','from','to','pages'}
    fields(op,keys,keys)
    d=editor.d
    m=editor.model
    a=m['document']
    before=enum(op['from'],('layout','flow'))
    after=enum(op['to'],('layout','flow'))
    n=num(op['pages'],1,250,integer=True)
    require(before==a['mode'] and before!=after,'verify the current document mode and requested change')
    body=d.body(a['body_id'],2001)
    require(plain(body)=='\x04'*(n-1),'only convert an empty body with one section per page')
    require({x.n for x in body.fields}<={1,2,3,5,6,7,10,12,14,17,24,28} and
            all(len(body.all(k))==1 for k in {f.n for f in body.fields}),'unexpected content in the body')
    require(not any(m[key] for key in ('threads','history','review','comments')) and
            not any(d.of_kind(k) for k in (2008,2031,2032,2034,2035,2036,2039,2240)),
            'use Pages for fields, linked frames, review or notes')
    require(not any(a[k] for k in ('tracking','vertical','header_enabled','footer_enabled','facing_pages')),
            'use Pages for review, vertical or facing pages and running text')
    require(all(not t['text'] for t in m['stories'].values() if t['role']=='header/footer'),
            'inspect hidden running text before a mode conversion')
    require(len(a['masters'])==1 and m['masters']==[dict(id=a['masters'][0],name='Blank',objects=[])],
            'require the original blank page template')
    master=a['masters'][0]
    require({f.n for f in d.body(master,10017).fields}=={1,4,5,7},'inspect custom template properties')
    sections=m['sections']
    require(len(sections)==n and len({s['id'] for s in sections})==n and
            list(runs_for(body,17))==[(i,s['id']) for i,s in enumerate(sections)],
            'expected one distinct section per page')
    require(all(s['variants'].get('23',{}).get('template_id')==master and
                all('template_id' not in v for k,v in s['variants'].items() if k!='23') for s in sections),
            'rebuild template relationships in Pages')
    require(set(m['fixed_pages'])==set(range(1,n+1)) and all(m['fixed_pages'].values()),
            'require a nonempty fixed drawing layer on every page')
    ids=[k for v in m['fixed_pages'].values() for k in v]
    require(len(ids)==len(set(ids)) and set(ids)==set(m['objects']) and
            all(o['placement']=='fixed' and o.get('wrap')=='none' and o['kind'] in ('shape','textbox','image')
                for o in m['objects'].values()),'require simple unwrapped fixed artwork')
    w,h=a['size']
    margins=a['margins']
    require(w-margins['left']-margins['right']>=90 and h-margins['top']-margins['bottom']>=90,
            'insufficient area for a body')
    settings=d.body(1,10000).rid(7)
    opts=d.body(settings,10012)
    require(len(opts.all(1))==1 and opts.get(1)==int(before=='flow'),'unexpected options record')
    area=(w-margins['left']-margins['right'],h-margins['top']-margins['bottom'])
    view=cached_canvas(d,n,before,area)
    if view:
        editor.tx.update(view.oid,view.body.replace(5,canvas_frames(n,after,area)))
    editor.tx.update(settings,opts.put(1,int(after=='flow')))
