# SPDX-License-Identifier: MPL-2.0
"""Locate native EQKit output by glyphs, font runs, color and relative geometry.

The cached PDF is read as data through PDFKit, never opened as a document.
A coincidentally similar label or repeated equation must not pass by accident.
"""
from bisect import bisect_right
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from .archive import write_new
from .equations import get,SEED
from .graph import control
from .text import utf16slice
from .util import require,num,fields,string,flag,box_of,rgb


def signature(page):
    from .proof import glyphs
    fonts=page['fonts']
    starts=[a['at'] for a in fonts]
    rows=[]
    for pos,ch,box in glyphs(page):
        k=bisect_right(starts,pos)-1
        if k<0 or starts[k]+fonts[k]['length']<=pos:
            rows.append((pos,ch,box,None,None,None))
            continue
        f=fonts[k]
        rows.append((pos,ch,box,f.get('font'),f.get('size'),f.get('color')))
    return ''.join(row[1]for row in rows),rows


def consistent(source,output):
    """Font scale can vary when Pages typesets an equation into a line of body text."""
    ratios=[]
    for a,b in zip(source,output,strict=True):
        if not (a[1]==b[1] and a[3] and a[3]==b[3] and a[4] and b[4] and a[5] and b[5]):return
        if max(abs(i-j) for i,j in zip(rgb(a[5]),rgb(b[5])))>2/255:return
        ratios.append(b[4]/a[4])
    if min(ratios)<.5 or max(ratios)>2 or max(ratios)-min(ratios)>.002:return
    scale=sum(ratios)/len(ratios)
    translation=[output[0][2][k]-source[0][2][k]*scale for k in (0,1)]
    residual=max(abs(v*scale+(translation[i] if i<2 else 0)-w)
        for a,b in zip(source,output,strict=True) for i,(v,w) in enumerate(zip(a[2],b[2],strict=True)))
    if residual>1.25:return
    return scale,translation,residual


def inside(rows,region):
    x,y,w,h=region
    return all(x<=a+c/2<x+w and y<=b+d/2<y+h for _,_,(a,b,c,d),*_ in rows)


def reference(d,obj,seed,source,folder,cache):
    from .proof import inspect_pdf
    m,blob=get(d,obj,source,seed)
    digest=sha256(blob).hexdigest()
    if digest not in cache:
        path=folder/(digest+'.pdf')
        write_new(path,blob)
        data=inspect_pdf(path)
        require(len(data)==1,'unexpected layout in the native equation PDF')
        text,rows=signature(data[0])
        require(2<=len(rows)<=512 and all(row[3] and row[4] and row[5] for row in rows),
                'no distinct searchable equation glyphs. Inspect the equation in Pages')
        cache[digest]=(text,rows)
    return digest,cache[digest]


def locate(needle,outputs,page,unique,region):
    marker,source=needle
    choices=[]
    trials=0
    for i,(text,rows) in enumerate(outputs,1):
        if not unique and i!=page:continue
        pos=0
        while True:
            pos=text.find(marker,pos)
            if pos==-1:break
            trials+=1
            require(trials<1024,'equation glyphs are not distinctive')
            actual=rows[pos:pos+len(marker)]
            pos+=1
            match=consistent(source,actual)
            if match and (unique or inside(actual,region)):
                choices.append((i,actual,match))
    require(len(choices)==1,'equation glyphs, typography or geometry missing or ambiguous in export')
    i,actual,found=choices[0]
    require(i==page and (not region or inside(actual,region)),'equation appeared on another page or outside its region')
    return actual,found


def inspect(d,m,pages,rules):
    require(d is not None and isinstance(rules,list) and 1<=len(rules)<=100,
            'supply a document and 1–100 equation proof rules')
    results=[]
    used=set()
    cache={}
    glyph_map=[signature(p) for p in pages]
    checked=set()
    with control(SEED) as seed,TemporaryDirectory(prefix='pages-math-') as tmp:
        for rule in rules:
            fields(rule,{'object','source','page','region','unique','storage','at','scale','placement'},
                        {'object','source','page'})
            oid=num(rule['object'],1,2**63-1,integer=True)
            page=num(rule['page'],1,len(pages),integer=True)
            obj=m['objects'].get(oid)
            require(obj and obj['kind']=='equation' and oid not in checked,'choose each native equation once')
            checked.add(oid)
            require(rule.get('placement',obj['placement'])==obj['placement'],'unexpected equation placement')
            source=string(rule['source'],limit=16384,multiline=True)
            unique=flag(rule.get('unique',True))
            region=box_of(rule['region'],pages[page-1]['size']) if 'region' in rule else None
            require(unique or region,'a reused rendering needs an explicit region')
            digest,needle=reference(d,oid,seed,source,Path(tmp),cache)
            actual,(scale,origin,error)=locate(needle,glyph_map,page,unique,region)
            keys={(page,x[0]) for x in actual}
            require(not keys&used,'one printed equation cannot verify two objects')
            used.update(keys)
            if 'scale' in rule:
                require(abs(num(rule['scale'],.5,2)-scale)<=.002,'equation scale differs')
            details={}
            if obj['placement']=='fixed':
                require(obj['pages']==[page] and not obj['anchors'] and not set(rule)&{'storage','at'}
                        and abs(scale-1)<.001 and max(abs(a-b) for a,b in zip(obj['box'][:2],origin))<=.5,
                        'fixed equation geometry or page differs')
            else:
                require(obj['placement'] in ('inline','anchored') and len(obj['anchors'])==1,
                        'check equation placement in Pages')
                a=obj['anchors'][0]
                sid=a['storage_id']
                at=a['offset']
                storage=rule.get('storage',sid)
                if storage=='body':storage=m['document']['body_id']
                require(num(storage,1,2**63-1,integer=True)==sid and obj.get('parent')==sid and
                        num(rule.get('at',at),0,8_000_000,integer=True)==at and
                        utf16slice(m['stories'][sid]['text'],at,at+1)=='\ufffc',
                        'equation story, marker or UTF-16 position differs')
                if sid!=m['document']['body_id']:
                    boxes=[b for b in m['objects'].values() if b.get('storage_id')==sid]
                    require(len(boxes)==1 and boxes[0]['kind']=='textbox' and boxes[0]['placement']=='fixed' and
                            boxes[0]['pages']==[page] and boxes[0].get('angle')==0 and inside(actual,boxes[0]['box']),
                            'equation is outside its text box or has an unverified owner')
                    details['textbox']=boxes[0]['id']
                details.update(storage=sid,at=at,attachment=a['attachment_id'])
            results.append(dict(object=oid,placement=obj['placement'],page=page,glyphs=len(actual),
                                pdf_offsets=[x[0] for x in actual],source_render_sha256=digest,
                                scale=round(scale,6),origin=[round(x,3)for x in origin],
                                max_geometry_error=round(error,3),**details))
    return results

