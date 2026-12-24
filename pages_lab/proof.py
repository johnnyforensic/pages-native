# SPDX-License-Identifier: MPL-2.0
"""Check a native Pages PDF export using PDFKit and local raster comparisons.

A proof tests declared facts and visible text coverage. It cannot determine
whether a document matches the author's taste or prove arbitrary layout safety.
"""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import contextmanager
from decimal import Decimal
import json,os,re,subprocess,unicodedata

from .util import require,fields,num,string,rgb,enum,box_of,pair_of,flag
from .snapshot import regular,fingerprint
from .wire import FormatError
from .text import units,offsets
from .read import project,resolve_style
from .check import structural

HERE=Path(__file__).resolve().parent


def inspect_pdf(path,folder=None,scale=1):
    path=Path(path)
    num(scale,1,3,integer=True)
    require(path.suffix.lower()=='.pdf','supply an actual Pages PDF export')
    with regular(path) as f:
        require(os.fstat(f.fileno()).st_size<=256*1024**2 and f.read(5)==b'%PDF-','invalid or oversized PDF')
    before=fingerprint(path)
    argv=['/usr/bin/xcrun','swift',str(HERE/'pdf.swift'),str(path.resolve()),
          str(folder) if folder is not None else '-',str(scale)]
    try:
        run=subprocess.run(argv,capture_output=True,stdin=subprocess.DEVNULL,timeout=240)
    except subprocess.TimeoutExpired as exc:
        raise FormatError('local PDFKit inspection timed out') from exc
    require(run.returncode==0,'PDFKit could not inspect the export. Check encryption, size, rotation, fonts and Xcode tools.')
    pages=[json.loads(r) for r in run.stdout.splitlines() if r]
    require(pages and [p['page'] for p in pages]==list(range(1,len(pages)+1)),'incomplete PDF read')
    require(before==fingerprint(path),'PDF changed during analysis')
    return pages


def words(text):
    text=unicodedata.normalize('NFKC',text).replace('\u00ad','')
    # Japanese and Chinese are not word-delimited in either the source
    # or an export. PDFKit may split vertical text between every glyph.
    text=re.sub(r'[\u2e80-\u30ff\u31f0-\u31ff\u3400-\u9fff\uf900-\ufaff\U00020000-\U000323af]',
                lambda m:' '+m[0]+' ',text)
    return Counter(re.findall(r'[^\W_]+',text,flags=re.UNICODE))


def visible(st):
    return st.get('current_text',st['text'])


def display_text(m,st):
    """Model native capitalization for the tested English display styles."""
    if 'current_text' in st:return visible(st)
    changes={}
    for kind in ('paragraph','character'):
        for entry in st['runs'].get(kind,[]):
            sid=entry.get('ref')
            if sid is not None or kind=='character':
                changes.setdefault(entry['offset'],{})[kind]=sid
    current={'paragraph':None,'character':None}
    cases={}
    value='normal'
    result=[]
    run=[]
    def flush():
        if not run:return
        text=''.join(run)
        if value in ('all','small'):text=text.upper()
        if value in ('title','start'):
            minor={'a','an','the','and','as','at','but','for','in','nor','of','on','or','to','up','by'}
            def cap(match):
                word=match[0]
                return word if value=='title' and word in minor else word[:1].upper()+word[1:]
            text=re.sub(r"[^\W\d_]+",cap,text)
        result.append(text)
        run.clear()
    for at,ch in offsets(st['text']):
        if at in changes:
            flush()
            current.update(changes[at])
            for sid in current.values():
                if sid not in cases:cases[sid]=resolve_style(m['styles'],sid).get('caps')
            value=cases[current['character']]
            if value is None:value=cases[current['paragraph']]
        run.append(ch)
    flush()
    return ''.join(result)


def scalar_text(cell):
    from .cell_display import display
    return display(cell)


def compact_text(value):
    return ''.join(unicodedata.normalize('NFKC',value).replace('\u00ad','').split())


def in_region(page,region,exclude=()):
    x,y,w,h=region
    return ''.join(c for at,c,(gx,gy,gw,gh) in glyphs(page)
                   if at not in exclude and x<=gx+gw/2<x+w and y<=gy+gh/2<y+h)


def grid_check(model,pages,rule):
    """Check each visible table cell, with optional row partitions across pages."""
    from itertools import accumulate
    from bisect import bisect_right
    from collections import defaultdict
    fields(rule,{'object','page','origin','segments'},{'object'})
    oid=num(rule['object'],1,2**63-1,integer=True)
    obj=model['objects'].get(oid,{})
    require(obj.get('kind')=='table' and 'box' in obj,'unknown table object')
    table=obj['table']
    w,h=obj['box'][2:]
    widths=table.get('column_widths',[])
    heights=table.get('row_heights',[])
    nr,nc=table['rows'],table['columns']
    require(len(widths)==nc and len(heights)==nr and nr*nc<=2000
            and min(widths+heights)>0 and 'cells' in table,'table proof needs a bounded grid')
    hr,hc,fr=table['header_rows'],table['header_columns'],table.get('footer_rows',0)
    split='segments' in rule
    if split:
        segments=rule['segments']
        require(isinstance(segments,list) and 1<len(segments)<=len(pages) and len(rule)==2
                and not table.get('merges'),'use explicit page segments for an unmerged paginated grid')
    else:
        fields(rule,{'object','page','origin'},{'object','page','origin'})
        segments=[dict(page=rule['page'],origin=rule['origin'],last_row=nr)]
    cells={(item['row'],item['column']):scalar_text(item) for item in table['cells']}
    owners={}
    for span in table.get('merges',[]):
        require(not span.get('unmodeled'),'unsupported merge, verify visually')
        a,b=span['row'],span['column']
        for i in range(a,a+span['rows']):
            for j in range(b,b+span['columns']):
                require((i,j) not in owners,'overlapping merge in proof')
                require((i,j)==(a,b) or not cells.get((i,j)),'nonempty covered cell')
                owners[i,j]=(a,b)
    details=[]
    last=0
    for s in segments:
        keys={'page','origin','last_row'}
        fields(s,keys,keys)
        index=num(s['page'],1,len(pages),integer=True)
        end=num(s['last_row'],last+1,nr,integer=True)
        if split:
            require(end>hr and last<nr-fr and (end==nr or end<nr-fr) and
                    (not details or index==details[-1]['page']+1),
                    'declare contiguous pages with at least one body row per part and the whole footer last')
        repeated=hr if last and table.get('repeat_headers') else 0
        order=[*range(1,repeated+1),*range(last+1,end+1)]
        page=pages[index-1]
        x,y=pair_of(s['origin'],*page['size'])
        xs=list(accumulate((v*w/sum(widths) for v in widths),initial=x))
        ys=list(accumulate((heights[i-1]*h/sum(heights) for i in order),initial=y))
        box_of([x,y,w,ys[-1]-y],page['size'])
        seen=defaultdict(list)
        painted=set()
        duplicates=0
        for _,c,(gx,gy,gw,gh) in glyphs(page):
            pos,j=bisect_right(ys,gy+gh/2),bisect_right(xs,gx+gw/2)
            if not (0<pos<len(ys) and 0<j<len(xs)):continue
            i=order[pos-1]
            # Pages can paint the intersection of both header bands twice on a split table.
            if split and i<=hr and j<=hc and table.get('repeat_headers'):
                mark=(c,*(round(v,6) for v in (gx,gy,gw,gh)))
                if mark in painted:
                    duplicates+=1
                    continue
                painted.add(mark)
            seen[owners.get((i,j),(i,j))].append(c)
        for i in order:
            for j in range(1,len(xs)):
                require(compact_text(''.join(seen[i,j]))==compact_text(cells.get((i,j),'')),
                        f'page {index} table {oid} differs at row {i}, column {j}')
        details.append(dict(page=index,first_row=last+1,last_row=end,repeated_header_rows=repeated,
                            cells=len(order)*nc,overprinted_header_glyphs=duplicates))
        last=end
    require(last==nr,'the proof does not cover the last table row')
    result=dict(page=details[0]['page'],object=oid,cells=nr*nc,nonempty=len(cells),merges=len(table.get('merges',[])))
    if split:result.update(segments=details,repeated_cells=sum(p['cells'] for p in details)-nr*nc)
    return result


def thread_check(model,pages):
    """Join visible frame text by the logical thread, never by PDF paint order."""
    results=[]
    for t in model.get('threads',{}).values():
        story=model['stories'][t['storage_id']]
        expected=compact_text(display_text(model,story))
        pos=0
        rows=[]
        for oid in t['frames']:
            obj=model['objects'][oid]
            require(len(obj['pages'])==1 and 'box' in obj and obj.get('angle',0)==0,
                    'thread proof needs simple unrotated page frames')
            page=pages[obj['pages'][0]-1]
            actual=compact_text(in_region(page,obj['box']))
            require(expected.startswith(actual,pos),
                    f'unexpected thread text or order at frame {oid} on page {page["page"]}')
            rows.append(dict(object=oid,page=page['page'],compact_start=pos,compact_length=len(actual)))
            pos+=len(actual)
        require(pos==len(expected),f'thread {t["id"]} missing {len(expected)-pos} characters. Check overflow')
        results.append(dict(thread=t['id'],frames=rows))
    return results


def frame_check(model,pages,equations=()):
    """Independent word coverage per fixed text object using its declared bounds."""
    checked=0
    for oid,obj in model['objects'].items():
        if 'thread_id' in obj or obj['placement'] not in ('fixed','grouped') or not obj.get('storage_id'):continue
        if obj['placement']=='grouped':
            require('page_box' in obj and 'containing_page' in obj,'cannot project a grouped text frame')
            obj=dict(obj,box=obj['page_box'],pages=[obj['containing_page']])
        story=model['stories'][obj['storage_id']]
        expected=compact_text(display_text(model,story))
        omit=set()
        if '\ufffc' in expected:
            eq=[x for x in equations if x.get('textbox')==oid]
            markers=story['runs'].get('attachment',[])
            require(len(eq)==len(markers)==expected.count('\ufffc') and
                    {a['drawable'] for a in markers if 'drawable' in a}=={x['object'] for x in eq},
                    'include a proof rule for every text-box equation or inspect attachments separately')
            omit={p for x in eq for p in x['pdf_offsets']}
            expected=expected.replace('\ufffc','')
        if not expected and not omit:continue
        require(len(obj['pages'])==1 and 'box' in obj and obj.get('angle',0)==0,
                'frame coverage requires simple unrotated page objects')
        page=pages[obj['pages'][0]-1]
        actual=compact_text(in_region(page,obj['box'],omit))
        require(expected==actual,f'visible text differs inside fixed object {oid} on page {page["page"]}')
        checked+=1
    return checked


def story_words(m):
    """Count modeled visible words once. Handle repeated running matter separately."""
    live=m['document']['body_id']
    sids={live}
    totals=Counter()
    for o in m['objects'].values():
        if o['placement']=='template':continue
        for part in [o,o.get('caption',{}),o.get('title',{})]:
            if 'storage_id' in part:sids.add(part['storage_id'])
        if o.get('gallery',{}).get('pdf_caption_id'):
            sid=o['gallery']['pdf_caption_id']
            if not any(q.get('field')=='placeholder' for q in m['stories'][sid]['runs'].get('field',[])):
                sids.add(sid)
        table=o.get('table',{})
        if table.get('appearance',{}).get('show_title') and table.get('name'):
            totals+=words(table['name'])
        for cell in table.get('cells',[]):
            totals+=words(scalar_text(cell))
    for row in m['stories'][live]['runs'].get('footnote',[]):
        if 'note' in row:sids.add(row['note'])
    urls=set()
    for i in sorted(sids):
        st=m['stories'][i]
        totals+=words(display_text(m,st))
        for row in st['runs'].get('ruby',[]):
            if 'reading' in row:totals+=words(row['reading'])
        for row in st['runs'].get('field',[]):
            if 'url' in row:urls.add(row['url'])
    return totals,urls


def stops(st,page,count):
    from .pagination import number
    repl={v['offset']:number(page if v['field']=='page' else count,v.get('number_format','decimal'))
          for v in st['runs'].get('attachment',[]) if v.get('field') in ('page','pages')}
    return ''.join(repl.get(i,ch) for i,ch in offsets(visible(st)))


def running_words(m,p,count,region,sequence=None):
    """Validate section-specific running fields if physical section starts are known."""
    if not m['document'][region+'_enabled']:return Counter()
    if sequence is not None:
        rule=sequence.get(p)
        if not rule or rule['hidden']:return Counter()
        part=m['sections'][rule['owner']]
        ids=part['variants'].get(rule['variant'],{}).get(region,[])
        return words(' '.join(stops(m['stories'][i],rule['number'],rule['total']) for i in ids))
    if any(s.get('settings',{}).get('18') or s['pagination']['hide_first'] or s['pagination']['different_sides'] or
           s['pagination']['start_at'] for s in m['sections']):return None
    variants=[]
    for s in m['sections']:
        ids=s['variants'].get('25',{}).get(region,[])
        variants.append(tuple(stops(m['stories'][i],p,count) for i in ids))
    if not variants or len(set(variants))!=1:return None
    return words(' '.join(variants[0]))


def glyphs(page):
    for at,ch in offsets(page['text']):
        r=page['bounds'][at]
        if r and not ch.isspace() and ch!='\ufffc':yield at,ch,r


def running_pdf(page,document,region):
    lines=[]
    h=page['size'][1]
    edge='top' if region=='header' else 'bottom'
    margin=document['margins'].get(edge)
    require(margin is not None,'unknown header or footer margin')
    active=False
    for i,c in offsets(page['text']):
        box=page['bounds'][i]
        if box and not c.isspace():
            center=box[1]+box[3]/2
            active=(center<margin if region=='header' else center>h-margin)
        if active:lines.append(c)
        else:lines.append(' ')
    return words(''.join(lines))


def marker(pages,rule):
    fields(rule,{'page','text','occurrence','region','font','size','color','align','tolerance'},
           {'page','text'})
    i=num(rule['page'],1,len(pages),integer=True)
    p=pages[i-1]
    text=string(rule['text'])
    matches=list(re.finditer(re.escape(text),p['text']))
    occurrence=rule.get('occurrence')
    require(matches and (len(matches)==1 or occurrence is not None),f'missing or ambiguous PDF marker on page {i}')
    k=num(1 if occurrence is None else occurrence,1,len(matches),integer=True)
    a=units(p['text'][:matches[k-1].start()])
    b=a+units(text)
    runs=[x for x in p['fonts'] if x['at']<b and x['at']+x['length']>a]
    require(runs,'no PDF font run for marker')
    if 'font' in rule:
        require(all(x.get('font')==rule['font'] for x in runs),f'unexpected font on page {i}')
    if 'size' in rule:
        size=num(rule['size'],1,500)
        require(all(abs(x.get('size',-1)-size)<.1 for x in runs),f'unexpected type size on page {i}')
    if 'color' in rule:
        color=rgb(rule['color'])
        require(all('color' in x and max(abs(l-r) for l,r in zip(color,rgb(x['color'])))<=2/255
                    for x in runs),f'unexpected type color on page {i}')
    boxes=[r for pos,ch,r in glyphs(p) if a<=pos<b]
    require(boxes,f'no PDF geometry on page {i}')
    left=min(q[0] for q in boxes)
    top=min(q[1] for q in boxes)
    right=max(q[0]+q[2] for q in boxes)
    bottom=max(q[1]+q[3] for q in boxes)
    if 'region' in rule:
        x,y,w,h=box_of(rule['region'],p['size'])
        tol=num(rule.get('tolerance',2),0,20)
        require(left>=x-tol and top>=y-tol and right<=x+w+tol and bottom<=y+h+tol,
                f'marker outside expected region on page {i}')
        if 'align' in rule:
            side=enum(rule['align'],('left','center','right'))
            shift={'left':left-x,'center':(left+right)/2-x-w/2,'right':right-x-w}[side]
            require(abs(shift)<=tol,f'unexpected {side} alignment on page {i}')
    else:
        require('align' not in rule and 'tolerance' not in rule,'marker alignment needs a region')
    return dict(page=i,box=[round(v,2) for v in (left,top,right-left,bottom-top)],
                fonts=sorted(set(x.get('font','unknown') for x in runs)))


def clearance(markers,rule):
    """Require non-overlap of the indicated text rectangles on one page.

    A group is explicit because text overlays, decorative layers, rotated
    headings and multi-line labels can legitimately have intersecting bounds.
    """
    from itertools import combinations
    from math import hypot
    fields(rule,{'markers','minimum'},{'markers'})
    ids=rule['markers']
    require(isinstance(ids,list) and 2<=len(ids)<=200,'choose 2 to 200 marker numbers')
    rows=[markers[num(i,1,len(markers),integer=True)-1] for i in ids]
    require(len(set(ids))==len(ids) and len({r['page'] for r in rows})==1,
            'use distinct markers on the same page')
    minimum=num(rule.get('minimum',0),0,1000)
    checks=[]
    for (i,a),(j,b) in combinations(zip(ids,rows),2):
        x,y,w,h=a['box']
        l,t,u,v=b['box']
        dx=max(l-x-w,x-l-u)
        dy=max(t-y-h,y-t-v)
        separation=hypot(max(0,dx),max(0,dy))
        require(max(dx,dy)>=-.01 and separation+.01>=minimum,
                f'PDF markers {i} and {j} overlap or have insufficient clearance on page {a["page"]}')
        checks.append((separation,i,j))
    dist,a,b=min(checks)
    return dict(page=rows[0]['page'],pairs=len(checks),closest=[a,b],points=round(dist,2))


def raster(path):
    try:
        from PIL import Image
    except ImportError:
        raise FormatError('pixel comparisons require Pillow') from None
    with Image.open(path) as image:return image.convert('RGB')


def pixel_check(pages,directory,scale,spec):
    fields(spec,{'page','point','color','tolerance'},{'page','point','color'})
    i=num(spec['page'],1,len(pages),integer=True)
    pt=spec['point']
    require(isinstance(pt,list) and len(pt)==2,'a pixel sample needs [x,y]')
    coord=tuple(int(scale*num(v,0,dim-.001)) for v,dim in zip(pt,pages[i-1]['size']))
    image=raster(directory/f'page-{i:03d}.png')
    got=image.getpixel(coord)
    want=[round(v*255) for v in rgb(spec['color'])]
    require(max(abs(v-z) for v,z in zip(got,want))<=num(spec.get('tolerance',4),0,30),
            f'unexpected sampled fill on page {i}')
    return dict(page=i,point=pt,color='#%02X%02X%02X'%got)


def ink_check(pages,directory,scale,rule):
    """Measure actual marks inside a chart or image region, excluding nearby labels."""
    from PIL import ImageChops
    fields(rule,{'page','region','minimum','maximum','contrast','metric','color','tolerance'},
           {'page','region'})
    require('minimum' in rule or 'maximum' in rule,'set at least one mark bound')
    i=num(rule['page'],1,len(pages),integer=True)
    x,y,w,h=box_of(rule['region'],pages[i-1]['size'])
    region=tuple(int(v*scale) for v in (x,y,x+w,y+h))
    require(region[2]>region[0] and region[3]>region[1],'proof region rounds to zero pixels')
    sample=raster(directory/f'page-{i:03d}.png').crop(region)
    r,g,b=sample.split()
    highest=ImageChops.lighter(r,ImageChops.lighter(g,b))
    lowest=ImageChops.darker(r,ImageChops.darker(g,b))
    threshold=num(rule.get('contrast',30),1,255,integer=True)
    metric=rule.get('metric','colored')
    require(metric in ('colored','dark','light','swatch'),'unknown ink metric')
    if metric=='swatch':
        from PIL import Image
        require('contrast' not in rule and 'color' in rule,'swatches use color and tolerance')
        want=tuple(round(v*255) for v in rgb(rule['color']))
        tolerance=num(rule.get('tolerance',8),0,40,integer=True)
        channels=ImageChops.difference(sample,Image.new('RGB',sample.size,want)).split()
        distance=ImageChops.lighter(channels[0],ImageChops.lighter(*channels[1:]))
        quantity=sum(distance.histogram()[:tolerance+1])/(scale*scale)
    else:
        require(not rule.keys()&{'color','tolerance'},'use the swatch metric for a specific color')
        density={'colored':lambda:ImageChops.difference(highest,lowest),
                 'dark':lambda:ImageChops.invert(sample.convert('L')),
                 'light':lambda:sample.convert('L')}[metric]()
        quantity=sum(density.histogram()[threshold:])/(scale*scale)
    least=num(rule['minimum'],.01,w*h) if 'minimum' in rule else 0
    require(quantity>=least,f'insufficient {metric} marks in the proof region on page {i}')
    if 'maximum' in rule:
        require(quantity<=num(rule['maximum'],least,w*h),
                f'excess {metric} marks in the proof region on page {i}')
    return {'page':i,metric+'_square_points':round(quantity,2)}


def pixel_diff(pages,reference,first,second,scale,rules,page_map=None):
    from PIL import ImageChops,ImageDraw
    if page_map is None:
        require(len(reference)==len(pages),'PDF page count changed')
        pairs=list(range(1,len(pages)+1))
    else:
        require(isinstance(page_map,list) and len(page_map)==len(pages) and
                any(v is not None for v in page_map),'supply a reference number or null for each page')
        pairs=[num(v,1,len(reference),integer=True) if v is not None else None for v in page_map]
    masks={}
    for rule in rules:
        fields(rule,{'page','box'},{'page','box'})
        i=num(rule['page'],1,len(pages),integer=True)
        box=box_of(rule['box'],pages[i-1]['size'])
        require(pairs[i-1] is not None,'cannot mask a page excluded from comparison')
        masks.setdefault(i,[]).append(box)
    result=[]
    for p,ref_page in zip(pages,pairs,strict=True):
        if ref_page is None:continue
        r=reference[ref_page-1]
        i=p['page']
        a,b=raster(first/f'page-{i:03d}.png'),raster(second/f'page-{ref_page:03d}.png')
        require(a.size==b.size and p['size']==r['size'],'PDF dimensions changed')
        diff=ImageChops.difference(a,b)
        bounds=diff.getbbox()
        draw=ImageDraw.Draw(diff)
        for x,y,w,h in masks.get(i,[]):
            draw.rectangle([int(v*scale) for v in (x,y,x+w,y+h)],fill=(0,0,0))
        require(diff.getbbox() is None,f'pixel changes outside permitted regions on page {i}')
        result.append(dict(page=i,reference_page=ref_page,identical=bounds is None,
                           changed_box=[round(n/scale,2) for n in bounds] if bounds else None))
    return result


def verify_notes(model,pages,mapping):
    """Match ordered body and note labels, their text and the requested pagination.

    PDFKit can emit a superscript after its baseline. Match the small font
    run and baseline separately, with no reliance on its horizontal width.
    """
    from .text import utf16slice
    from .pagination import number
    doc=model['document']
    main=model['stories'][doc['body_id']]
    opts=doc['notes']
    refs=main['runs'].get('footnote',[])
    require(isinstance(mapping,list) and 0<len(mapping)==len(refs)<=500,'give a page pair per note in body order')
    require(not model['review'] and opts.get('format') in ('decimal','roman','symbol')
            and opts.get('restart') in ('continuous','page','section'),'unsupported note reading or numbering')
    candidates=[]
    for page in pages:
        labels=[]
        # PDFKit can coalesce text across line breaks. Include each
        # measured line, even when the run starts on an earlier line.
        baselines=set()
        fonts=iter(page['fonts'])
        run=next(fonts,None)
        for at,_,box in glyphs(page):
            while run and at>=run['at']+run['length']:run=next(fonts,None)
            if run and at>=run['at']:baselines.add((box[1]+box[3]/2,run['size']))
        for run in page['fonts']:
            s=run['at']
            text=utf16slice(page['text'],s,s+run['length'])
            if not re.fullmatch(r'(?:(?:[ivxlcdm]+|\d+|[*†‡§¶#]+)\s*)+',text):continue
            # Adjacent markers on a line can share one small font run.
            for hit in re.finditer(r'\S+',text):
                box=page['bounds'][s+units(text[:hit.start()])]
                if not box:continue
                # The native PDF may share a baseline box or return just a
                # superscript box. Match the measured relative type size.
                center=box[1]+box[3]/2
                if not any(abs(y-center)<size*.63 and abs(run['size']/size-2/3)<.04
                           for y,size in baselines if size>0):continue
                labels.append((hit[0],center))
        candidates.append(sorted(labels,key=lambda row:row[1]))
    wants=[[] for p in pages]
    numbering=Counter()
    previous=0
    last=0
    items=[]
    for pair,entry in zip(mapping,refs,strict=True):
        require(type(pair) is list and len(pair)==2,'supply [anchor page, note page] pairs')
        a,b=(num(v,1,len(pages),integer=True) for v in pair)
        require(a>=previous and b>=last and b>=a,'note pages are out of order')
        previous,last=a,b
        placement=opts['placement']
        require(placement in ('footnote','section','document') and (placement!='footnote' or a==b),
                'split footnotes require manual review')
        prefix=utf16slice(main['text'],0,entry['offset'])
        section=prefix.count('\x04')
        state={'continuous':0,'section':section,'page':a}[opts['restart']]
        numbering[state]+=1
        j=numbering[state]
        if opts['format']=='symbol':
            require(j<=2,'confirm later symbolic footnote marks manually')
            label=('*','†')[j-1]
        else:label=number(j,'lower-roman' if opts['format']=='roman' else 'decimal')
        note=model['stories'].get(entry.get('note'),{})
        require(note.get('kind')==2 and note['text'].startswith('\ufffc') and
                note['runs'].get('attachment',[{}])[0].get('field')=='footnote_mark','missing note label field')
        phrase=re.split(r'[\n\x04\x05\x0c\x0e\ufffc\u2028\u2029]',prefix)[-1].strip()
        phrase=' '.join(phrase.split()[-3:])
        source=compact_text(phrase)
        expected=[compact_text(t) for t in display_text(model,note).lstrip('\ufffc').splitlines()]
        require(source and source in compact_text(pages[a-1]['text']),'anchor phrase missing from declared page')
        require(expected and all(expected),'empty note paragraph')
        text=compact_text(pages[b-1]['text'])
        for fragment in expected:
            require(fragment in text,'note text missing from declared page')
            text=text.split(fragment,1)[1]
        wants[a-1].append((0,label))
        wants[b-1].append((1,label))
        items.append(dict(storage=entry['note'],anchor=a,note=b,label=label))
    if opts['placement']=='document':
        require(items[0]['note']>previous,'document endnotes need their own terminal section')
    for k,(actual,required) in enumerate(zip(candidates,wants),1):
        required.sort(key=lambda x:x[0])
        require([v for _,v in required]==[v for v,_ in actual],f'superscript note labels differ on page {k}')
        if opts['placement']=='footnote':
            require(all(y>pages[k-1]['size'][1]/2 for (role,_),(_,y) in zip(required,actual) if role),
                    'note text is outside the expected lower half')
    return items


def verify_contents(model,pages):
    """Check the visible heading, page field and one distinct clickable PDF label per entry."""
    count=0
    links=Counter()
    for page in pages:
        for dest in page.get('destinations',[]):
            links[dest['page'],compact_text(in_region(page,dest['box']))]+=1
    for obj in model['objects'].values():
        if obj['kind']!='contents':continue
        toc=obj['contents']
        story=model['stories'][obj['storage_id']]
        fields_by_line=story['runs'].get('attachment',[])
        require(toc['entries'] and len(fields_by_line)==len(toc['entries']),'empty or incomplete contents cache')
        lines=story['text'].split('\n')
        require(len(lines)==len(toc['entries']),'unexpected contents layout')
        start=0
        for line,entry,cache in zip(lines,toc['entries'],fields_by_line,strict=True):
            page=entry['cached_page']
            title=entry['title']
            require(line==title+'\t\ufffc' and cache.get('field')=='cached_page' and
                    cache['offset']==start+units(title)+1 and cache.get('cached')==str(page),
                    'stale contents attachment or entry')
            require(type(page) is int and 1<=page<=len(pages) and
                    compact_text(title) in compact_text(pages[page-1]['text']),
                    'heading missing from cached page. Refresh contents in Pages and inspect pagination')
            # Match inside the actual clickable annotation. This catches a swapped
            # destination even when both numbers and headings appear in the PDF.
            candidates=[key for key,n in links.items() if n and key[0]==page and
                        re.fullmatch(re.escape(compact_text(title))+r'[.·…→_\-]*'+str(page),key[1])]
            require(candidates,'missing or incorrect clickable contents label or destination')
            links[candidates[0]]-=1
            start+=units(line)+1
            count+=1
    require(count,'no table of contents in document')
    return count


def measure(m,pages,expect=None,*,document=None):
    spec=fields(expect if expect is not None else {},{'pages','markers','clearance','pixels','absent','differences','tables','frames','ink','contents','note_pages','destinations','equations','section_frames','section_pages','comments','revision_view','reference_pages'})
    for key in ('markers','clearance','absent','pixels','differences','tables','ink'):
        require(isinstance(spec.get(key,[]),list),'expected a list of proof rules')
    count=len(pages)
    doc=m['document']
    live=m['stories'][doc['body_id']]
    if 'pages' in spec:require(count==num(spec['pages'],1,500,integer=True),'unexpected page count')
    if doc['mode']=='layout':require(count==len(m['sections']),'layout page count differs')
    require(count>=max(m['fixed_pages'],default=0) and count>=1+visible(live).count('\x05')+
            visible(live).count('\x04'),'fewer pages than required by layers or breaks')
    from .pagination import proof_sequence
    sequence=proof_sequence(m,count,spec.get('section_pages'))
    required,urls=story_words(m)
    excluded={}
    selected_view=spec.get('revision_view')
    revisions=[v for v in m.get('review',[]) if v['action'] in ('insertion','deletion')]
    if revisions:
        require(selected_view in ('final','markup'),'declare revision_view as final or markup for tracked changes')
        require(all(r['storage_id']==doc['body_id'] for r in revisions),'inspect non-body changes natively')
        marked=dict(live,current_text=live['text'])
        marked_words,_=story_words(dict(m,stories={**m['stories'],doc['body_id']:marked}))
        if selected_view=='markup':
            required,marked_words=marked_words,required
        excluded={w:required[w] for w in marked_words-required}
        require(excluded or required-marked_words,'ambiguous tracked text. Check the actual document natively')
    else:require(selected_view is None,'no projected revisions to check')
    found=Counter()
    links=set()
    results=[]
    for p in pages:
        w,h=p['size']
        i=p['page']
        require(all(abs(a-b)<=.1 for a,b in zip((w,h),doc['size'])),'wrong paper size or orientation')
        off=0
        glyph_count=0
        for _,c,(x,y,bw,bh) in glyphs(p):
            glyph_count+=1
            if x<-2 or y<-2 or x+bw>w+2 or y+bh>h+2:off+=1
        require(off==0,f'{off} printable glyph bounds leave page {i}')
        found+=words(p['text'])
        links.update(x['url'] for x in p['links'])
        slot_count=0
        for part in ('header','footer'):
            expected=running_words(m,i,count,part,sequence)
            require(expected is not None,'ambiguous running content. Supply section_pages in the proof plan')
            if expected:
                actual=running_pdf(p,doc,part)
                require(not (expected-actual),f'missing running {part} content on page {i}')
                required+=expected
                slot_count+=sum(expected.values())
        results.append(dict(page=i,size=p['size'],glyphs=glyph_count,outside=off,
                            running_words=slot_count,links=len(p['links']),
                            fonts=sorted(set(f.get('font','unknown') for f in p['fonts']))))
    # PDFKit reports discretionary hyphens as a visible dash plus LF. Join only
    # when the source requires the joined word and both fragments are surplus.
    joined=0
    if doc.get('hyphenate'):
        for page in pages:
            value=unicodedata.normalize('NFKC',page['text'])
            for a,b in re.findall(r"([^\W_]+)[-\u00ad\u2010]\n([^\W_]+)",value):
                parts=Counter([a,b])
                if required[a+b]>found[a+b] and all(found[k]-required[k]>=v for k,v in parts.items()):
                    found.subtract(parts)
                    found[a+b]+=1
                    joined+=1
    require(all(found[w]==v for w,v in excluded.items()),
            'export contains words from a different tracked-change display or ambiguous text')
    threads=thread_check(m,pages)
    missing=required-found
    require(not missing,f'{sum(missing.values())} modeled words missing from export. Inspect wrapping, clipping, number formats and PDF reading order.')
    require(urls<=links,'missing URL annotation in PDF')
    comment_count=0
    if 'comments' in spec:
        require(spec['comments'] in ('included','excluded'),'choose included or excluded comments')
        want=spec['comments']=='included'
        notes=Counter(' '.join(c['text'].split()) for c in m['comments'].values() if c['text'].strip())
        require(notes,'document has no nonempty projected comments')
        text=' '.join(' '.join(p['text'].split()) for p in pages)
        for fragment,n in notes.items():
            require(text.count(fragment)==(n if want else 0),
                    'comment appearance does not match the plan or text is ambiguous')
            comment_count+=n
    for fragment in spec.get('absent',[]):
        require(not any(string(fragment) in p['text'] for p in pages),'unexpected text in export')
    if 'destinations' in spec:
        expected=spec['destinations']
        require(isinstance(expected,list),'expected destination list')
        for entry in expected:
            fields(entry,{'page','to'},{'page','to'})
            num(entry['page'],1,count,integer=True)
            num(entry['to'],1,count,integer=True)
        actual=Counter((p['page'],dest['page']) for p in pages for dest in p.get('destinations',[]))
        require(Counter((r['page'],r['to']) for r in expected)==actual,'PDF internal destinations differ')
    checks=[]
    for index,rule in enumerate(spec.get('markers',[]),1):
        try:checks.append(marker(pages,rule))
        except FormatError as e:raise FormatError(f'proof marker {index}: {e}') from e
    tables=[grid_check(m,pages,rule) for rule in spec.get('tables',[])]
    from .equation_proof import inspect as math_check
    equations=math_check(document,m,pages,spec['equations']) if 'equations' in spec else []
    frames=frame_check(m,pages,equations) if flag(spec.get('frames',False)) else 0
    from .section_art import verify_frames
    art=verify_frames(m,pages,sequence) if flag(spec.get('section_frames',False)) else []
    entries=verify_contents(m,pages) if flag(spec.get('contents',False)) else 0
    checked_notes=verify_notes(m,pages,spec["note_pages"]) if "note_pages" in spec else []
    return dict(ok=True,pages=count,note_labels=checked_notes,revision_view=selected_view,revisions_checked=len(revisions),comments_checked=comment_count,joined_line_breaks=joined,contents_checked=entries,internal_links=sum(len(p.get('destinations',[])) for p in pages),words_checked=sum(required.values()),urls_checked=len(urls),
                threads=threads,tables=tables,frames_checked=frames+sum(len(t["frames"]) for t in threads),
                page_stats=results,markers=checks,section_frames_checked=art,equations_checked=equations,
                clearance=[clearance(checks,rule) for rule in spec.get('clearance',[])])


def proof(d,pdf,expect=None,*,render=None,reference=None,scale=1):
    model=project(d)
    structural(d,model=model)
    spec=expect if expect is not None else {}
    require(isinstance(spec,dict),'proof plan must be an object')
    require(not spec.get('differences') or reference,'difference regions need --reference')
    if 'reference_pages' in spec:
        require(reference and isinstance(spec['reference_pages'],list),
                'reference_pages needs an array and --reference')
    need=bool(render or reference or spec.get('pixels') or spec.get('ink'))
    with TemporaryDirectory(prefix='pages-proof-') as tmp:
        if render:
            folder=Path(render)
            require(not folder.exists() and not folder.is_symlink() and folder.parent.is_dir()
                    and all(p.suffix.lower() not in ('.pages','.template','.key','.numbers')
                            for p in [folder.resolve(),*folder.resolve().parents]),'choose a fresh raster directory')
            folder.mkdir(mode=0o700)
        else:folder=Path(tmp)
        pages=inspect_pdf(pdf,folder if need else None,scale)
        result=measure(model,pages,spec,document=d)
        result['pixels']=[pixel_check(pages,folder,scale,s) for s in spec.get('pixels',[])]
        result['ink']=[ink_check(pages,folder,scale,s) for s in spec.get('ink',[])]
        if reference:
            other=Path(tmp)/'reference'
            other.mkdir(mode=0o700)
            ref=inspect_pdf(reference,other,scale)
            result['comparison']=pixel_diff(pages,ref,folder,other,scale,spec.get('differences',[]),spec.get('reference_pages'))
        if need:
            result['scale']=scale
            result['render_sha256']=[sha256((folder/f"page-{p['page']:03d}.png").read_bytes()).hexdigest()
                                     for p in pages]
        return result

