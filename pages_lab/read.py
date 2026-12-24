# SPDX-License-Identifier: MPL-2.0
"""Project the active Pages graph. No network, link following, or UI."""
from __future__ import annotations
from collections import Counter,defaultdict
from hashlib import sha256
import math
from .wire import FormatError,Message,scalar
from .text import (story,runs_for,plain,revision_text,offsets,
                   OBJECT_RUNS,STORY_KINDS,units)
from .drawing import read_path
from .pagination import doc_values,section_values
from .tables import table_values
from . import review
from .util import require

MARGINS={'left':32,'right':33,'top':34,'bottom':35,'header':36,'footer':37}
ALIGN={0:'left',1:'right',2:'center',3:'justify',4:'natural'}
WRAP={0:'inline',1:'around',2:'above-below',4:'automatic',5:'none'}
IMAGE_FIELDS={11:'image',12:'thumbnail',13:'original',15:'adjusted',16:'adjusted_thumbnail',17:'enhanced'}
DRAWABLES={2011:'shape',2240:'contents',3005:'image',3007:'movie',3008:'group',3009:'connector',6000:'table',5021:'chart'}
STYLE_TYPES={2021,2022,2023,2024,2025,2026,3015,3016,10024}

def pair(m):
    return [scalar(m.get(k)) for k in (1,2)]

def color(m):
    model=m.get(1)
    fields={1:(3,4,5),2:(7,8,9,10),3:(11,)}.get(model)
    if not fields:return None
    values=[scalar(m.get(k)) for k in fields]
    if None in values:return None
    rgba=dict(space={1:'rgb',2:'cmyk',3:'gray'}[model],values=values,
              alpha=scalar(m.get(6)) if m.get(6) is not None else 1)
    if model==1 and all(math.isfinite(x) and 0<=x<=1 for x in values):
        rgba['hex']='#'+''.join(f'{round(x*255):02X}' for x in values)
    return rgba

def style(d,oid):
    r=d.objects[oid]
    m=r.body
    if r.kind==2026:m=m.sub(1)
    base=m.sub(1,1) if r.kind==2025 else m.sub(1)
    result=dict(id=oid,type=r.kind,name=base.string(1),identifier=base.string(2),parent=base.rid(3))
    if r.kind in (2021,2022,2026):
        c=m.sub(11)
        result.update(font=c.string(5),size=scalar(c.get(3)),color=color(c.sub(7)),
                      background=color(c.sub(26)),superscript=c.get(10),capitalization=c.get(13),
                      underline=c.get(11),strike=c.get(12))
        if c.get(46):
            from .text_paint import inspect as inspect_paint
            result.update(inspect_paint(c))
        if c.get(13) is not None:
            result['caps']={0:'normal',1:'all',2:'small',3:'title' if c.get(41) else 'start'}.get(c.get(13),'unknown')
        if c.get(10) is not None:result['baseline']={0:'normal',1:'super',2:'sub'}.get(c.get(10),'unknown')
        if c.get(16) is not None:result['ligatures']={0:'none',1:'default',2:'all'}.get(c.get(16),'unknown')
        if c.get(14) is not None:result['baseline_shift']=scalar(c.get(14))
        if c.get(27) is not None:result['tracking']=round(scalar(c.get(27))*100,5)
        if c.get(44):result['outline']={'color':color(c.sub(44,1)),'width':scalar(c.sub(44).get(2))}
        if c.get(21):result['shadow']={'color':color(c.sub(21,1)),'angle':scalar(c.sub(21).get(2))}
        for k,n in [(1,'bold'),(2,'italic')]:
            if c.get(k) is not None:result[n]=bool(c.get(k))
        if r.kind in (2022,2026):
            p=m.sub(12)
            result.update(align=ALIGN.get(p.get(1)),space_after=scalar(p.get(20)),
                          space_before=scalar(p.get(21)),left_indent=scalar(p.get(11)),
                          first_indent=scalar(p.get(7)),right_indent=scalar(p.get(19)),
                          line_spacing=scalar(p.sub(13).get(2)),paragraph_fill=color(p.sub(6)),list_id=p.rid(40))
            from .paragraphs import describe as paragraph_values
            result.update(paragraph_values(p))
            if result.get('leading',{}).get('mode')!='lines':result.pop('line_spacing',None)
            for k,n in [(9,'keep_together'),(10,'keep_with_next'),(14,'page_break_before')]:
                if p.get(k) is not None:result[n]=bool(p.get(k))
    elif r.kind==10024:
        cap=m.sub(12,1)
        result.update(lines=cap.get(2),characters=cap.get(10))
    elif r.kind==2024:
        from .columns import describe as column_values
        result.update(column_values(m.sub(11,7)))
    elif r.kind==2023:
        from .lists import shape as list_values
        result.update(list_values(m))
    elif r.kind in (2025,3015,3016):
        from .effects import describe
        data=m.sub(1,11) if r.kind==2025 else m.sub(11)
        result.update(describe(data,image=r.kind==3016))
        result['appearance_sha256']=sha256(bytes(data)).hexdigest()
        if r.kind==2025:
            result['vertical_alignment']=m.sub(11).get(2)
            # A present but empty inset message is how Pages resaves four zeros.
            if m.sub(11).get(6) is not None:
                result['text_insets']=[scalar(m.sub(11,6).get(k,0)) for k in (1,2,3,4)]
    return {k:v for k,v in result.items() if v is not None}

def resolve_style(styles,oid):
    """Best-effort parent chain only. This is not Pages' full style cascade."""
    result={}
    seen=set()
    while oid in styles:
        require(oid not in seen and len(seen)<100,'cycle or excessive depth in style graph')
        seen.add(oid)
        explicit=any(k in result for k in ('color','text_gradient','text_picture_fill','unmodeled_text_fill'))
        for k,v in styles[oid].items():
            if explicit and k in ('color','text_gradient','fallback_matches_first','text_picture_fill','unmodeled_text_fill'):
                continue
            if k not in ('id','type','parent','identifier'):
                result.setdefault(k,v)
        oid=styles[oid].get('parent')
    return result

def doc_settings(d):
    from .notes import settings
    m=d.body(1,10000)
    opts=d.body(m.rid(7),10012)
    enabled=opts.get(1)
    w,h=scalar(m.get(30)),scalar(m.get(31))
    return dict(mode={1:'flow',0:'layout'}.get(enabled,'unknown'),body_id=m.rid(4),
                size=[w,h],paper=m.string(44),orientation={0:'portrait',1:'landscape'}.get(m.get(42)),
                margins={name:scalar(m.get(k)) for name,k in MARGINS.items()},
                header_enabled=bool(opts.get(2)),footer_enabled=bool(opts.get(3)),
                locale=opts.string(22),base_locale=opts.string(23),vertical=bool(m.get(39)),
                **doc_values(opts),tracking=bool(m.get(40)),notes=settings(opts),masters=m.refs(48),stylesheet=m.rid(2))

def page_map(d):
    result={}
    for v in map(Message,d.body(d.body(1).rid(3),10010).all(1)):
        page=v.get(1)
        require(isinstance(page,int) and page<1_000_000,'invalid page number')
        require(page+1 not in result,'ambiguous page layer')
        result[page+1]=[x.rid(1) for x in map(Message,v.all(4))]
    return result

def sections(d):
    m=d.body(d.body(1).rid(4))
    result=[]
    for offset,sec_id in runs_for(m,17):
        if sec_id is None:continue
        s=d.body(sec_id,10011)
        section=dict(id=sec_id,offset=offset,name=s.string(26),background=color(s.sub(30,1)),
                     settings={str(k):s.get(k) for k in (17,18,19,20,21,22,28)},
                     pagination=section_values(s),variants={})
        for k in (23,24,25):
            oid=s.rid(k)
            if not oid:continue
            block=d.body(oid,10143)
            section['variants'][str(k)]=dict(id=oid,header=block.refs(1),footer=block.refs(2))
        result.append(section)
    return result

def frame_of(draw):
    g=draw.sub(1)
    if not g.fields:return None
    return [*pair(g.sub(1)),*pair(g.sub(2))]

def draw_path(kind):
    if kind==2240:return (1,1,1)
    return (1,1) if kind in (2011,3009) else (1,)

def table(d,oid):
    model=d.body(oid,6001)
    result={'model_id':oid,'name':model.string(8),'rows':model.get(6),'columns':model.get(7),
            'header_rows':model.get(9,0),'header_columns':model.get(10,0),
            'footer_rows':model.get(11,0),'repeat_headers':bool(model.get(29))}
    try:
        from .formulas import merges
        result['merges']=merges(model)
        result['cells']=table_values(d,model)
        result['formula_cells']=sum('formula' in c for c in result['cells'])
        store=model.sub(4)
        if len(store.sub(1).all(2))==1 and store.rid(2):
            for name,key in [('row_heights',store.sub(1).rid(2)),('column_widths',store.rid(2))]:
                bucket=d.body(key,6006)
                if 0<len(bucket.all(2))<=1024:
                    result[name]=[scalar(Message(e).get(2)) for e in bucket.all(2)]
        roles={'table':3,'body':18,'header':19,'label':20,'footer':21,'cell_style':24,'header_style':25,'label_style':26,'footer_style':27}
        result['styles']={k:model.rid(n)for k,n in roles.items() if model.rid(n)}
        from .table_style import inherited,properties
        result['colors']={}
        try:result['appearance']=properties(d,model)
        except (FormatError,TypeError,UnicodeError) as exc:result['appearance_unavailable']=str(exc)
        for name in ('table','body','header','label','footer'):
            i=result['styles'].get(name)
            if i and i in d.objects and d.objects[i].kind in (6003,6004):
                try:
                    props=inherited(d,i,d.objects[i].kind)
                    value=color(Message(props.get(2 if name=='table' else 1,b'')).sub(1))
                except (FormatError,TypeError,UnicodeError):
                    result['appearance_unavailable']='unrecognized fill or parent'
                    continue
                if value:result['colors']['stripe' if name=='table' else name]=value
    except (FormatError,TypeError,UnicodeError) as exc:
        result['cells_unavailable']=str(exc)
    return result

def caption(d,oid):
    if not oid or oid not in d.objects:return None
    r=d.objects[oid]
    if r.kind==3097: return None
    if r.kind==633:
        s=r.body.sub(1)
        return dict(id=oid,storage_id=s.rid(2) or s.rid(4),style_id=s.sub(1).rid(2))
    return dict(id=oid,unknown_type=r.kind)

def drawable(d,oid):
    r=d.objects.get(oid)
    if not r or r.kind not in DRAWABLES:
        return dict(id=oid,type=r.kind if r else None,kind='unmodeled')
    m=r.body
    draw=m.sub(*draw_path(r.kind))
    g=draw.sub(1)
    result=dict(id=oid,type=r.kind,kind=DRAWABLES[r.kind],parent=draw.rid(2),
                box=frame_of(draw),angle=scalar(g.get(4)),flags=g.get(3),locked=bool(draw.get(5)),
                description=draw.string(8),wrap=WRAP.get(draw.sub(3).get(1)),
                wrap_code=draw.sub(3).get(1),title=caption(d,draw.rid(10)),caption=caption(d,draw.rid(11)))
    if draw.get(3):
        from .wrapping import options
        try:result['wrap_settings']=options(draw.sub(3))
        except (FormatError,TypeError,ValueError):result['unmodeled_wrap']=True
    if g.get(3) in (3,7):result['flip_horizontal']=g.get(3)==7
    if r.kind==2011:
        if m.get(6):result['kind']='textbox'
        if m.get(6) and m.get(3):result.update(thread_id=m.rid(3),local_storage_id=m.rid(4))
        result.update(storage_id=m.rid(2) or m.rid(4),style_id=m.sub(1).rid(2),
                      path=read_path(m.sub(1,3)))
        if result['kind']=='shape':
            from .paths import details
            result.update(details(m.sub(1,3),result['path']))
            if result.get('geometry_kind') in ('line','curve','polyline'):
                from .line_style import inspect
                try:result['line_style']=inspect(d,result['style_id'])
                except (KeyError,ValueError,TypeError,OverflowError):
                    result['unmodeled_line_style']=True
        if not result['path'] and not result.get('control_path'):
            from .masks import path_info
            try:result['parametric']=path_info(m.sub(1,3))
            except (FormatError,TypeError):result['parametric']={'shape':'unmodeled'}
    elif r.kind==3005:
        result.update(style_id=m.rid(3),source_size=pair(m.sub(9)),local_size=pair(m.sub(4)),
                      mask_id=m.rid(5),assets={name:m.rid(n) for n,name in IMAGE_FIELDS.items() if m.get(n)})
        if m.get(200):
            from .gallery import describe
            result['kind']='gallery'
            try:result['gallery']=describe(d,m)
            except (FormatError,TypeError,UnicodeError):result['unmodeled_gallery']=True
        if m.rid(5):
            from .masks import describe as describe_mask
            result['mask']=describe_mask(d,oid,m.rid(5))
        if m.get(14):
            from .masks import adjustments
            try:result['adjustments']=adjustments(m)
            except (FormatError,TypeError):result['unmodeled_adjustments']=True
        if m.get(100) or m.get(103):
            from .equations import describe
            result.update(kind='equation',equation=describe(m))
    elif r.kind==3007 and m.get(200):
        from .scene import describe
        result['kind']='model3d'
        try:result.update(describe(m,result['box']))
        except (FormatError,TypeError,ValueError):result['unmodeled_model']=True
    elif r.kind==3007:
        from .media import describe
        try:result.update(describe(m))
        except (FormatError,TypeError,UnicodeError):result['unmodeled_media']=True
    elif r.kind==3008:
        result['children']=m.refs(2)
    elif r.kind==5021:
        from .charts import chart_model
        result['chart']=chart_model(d,m)
    elif r.kind==2240:
        from .contents import contents_model
        result.update(contents_model(d,m))
    elif r.kind==6000:
        from .table_edit import nominal
        result['table']=table(d,m.rid(2))
        requested=nominal(result['table'],result.get('box'))
        if requested:result['table']['nominal_points']=requested
    return {k:v for k,v in result.items() if v is not None}

def object_index(d,stories):
    anchored=defaultdict(list)
    for sid,st in stories.items():
        for run in st['runs'].get('attachment',[]):
            if 'drawable' in run:
                anchored[run['drawable']].append(dict(storage_id=sid,offset=run['offset'],attachment_id=run['ref']))
    pages=defaultdict(list)
    for p,items in page_map(d).items():
        for oid in items:pages[oid].append(p)
    order=d.body(d.body(1).rid(20),10015).refs(1)
    candidates=list(dict.fromkeys([oid for oid in order if oid!=d.body(1).rid(4)]+
                                  list(anchored)+list(pages)+
                                  [r.oid for r in d.objects.values() if r.kind in DRAWABLES]))
    objects={}
    for oid in candidates:
        o=drawable(d,oid)
        o.update(anchors=anchored.get(oid,[]),pages=pages.get(oid,[]))
        o['placement']=('fixed' if o['pages'] else 'inline' if o['anchors'] and o.get('wrap_code')==0
                        else 'anchored' if o['anchors'] else 'unassigned')
        if o['placement']=='anchored':
            from .wrapping import describe_anchor
            for a in o['anchors']:
                try:describe_anchor(d,a)
                except (FormatError,TypeError,ValueError):a['unmodeled']=True
        objects[oid]=o
    for oid,o in objects.items():
        parent=o.get('parent')
        ancestor=objects.get(parent,{})
        if (o['placement']=='unassigned' and ancestor.get('kind')=='group'
                and oid in ancestor.get('children',[])):
            o['placement']='grouped'
            o['group_id']=parent
    from .groups import describe
    describe(objects)
    from .connections import describe as connections
    connections(d,objects)
    return objects

def resource_map(d,with_hashes):
    media=d.media()
    uses=defaultdict(set)
    for r in d.objects.values():
        for info in r.infos:
            for aid in info.packed(6):uses[aid].add(r.oid)
    cache={}
    for aid,row in media.items():
        member=row['member']
        row['owners']=sorted(uses[aid])
        if row['available'] and with_hashes:
            if member not in cache:
                data=d.read(member)
                cache[member]=(len(data),sha256(data).hexdigest())
            row['bytes'],row['sha256']=cache[member]
    return media

def project(d,hash_media=False):
    settings=doc_settings(d)
    from .custom_formats import report as custom_formats
    formats=custom_formats(d)
    if formats:settings['custom_formats']=formats
    if settings['tracking'] or d.of_kind(2060):settings['saved_review_view']=review.options(d)
    stories={r.oid:story(d,r.oid) for r in d.objects.values() if r.kind in (2001,2005)}
    require(settings['body_id'] in stories,'missing main body storage')
    objects=object_index(d,stories)
    parts=sections(d)
    from .masters import describe
    masters=describe(d,settings,parts,objects)
    from .section_art import describe as section_art
    section_art(d,settings,parts,objects)
    from .lists import palette
    style_menus=palette(d)
    styles={k for family in style_menus.values() for k in family
            if k in d.objects and d.objects[k].body.sub(1).string(2,'').startswith('pages-lab-')}
    for st in stories.values():
        for key in ('paragraph','list','character','layout','drop_cap'):
            styles.update(row['ref'] for row in st['runs'].get(key,[]) if row.get('ref'))
    for o in objects.values():
        for item in (o,o.get('title',{}),o.get('caption',{})):
            if item.get('style_id'):styles.add(item['style_id'])
        if 'table' in o:
            styles.update(o['table'].get('styles',{}).values())
    resolved={}
    while styles:
        oid=styles.pop()
        if oid in resolved or oid not in d.objects or d.objects[oid].kind not in STYLE_TYPES:continue
        row=style(d,oid)
        resolved[oid]=row
        if row.get('parent'):styles.add(row['parent'])
    from .threads import describe as thread_map
    return dict(document=settings,sections=parts,fixed_pages=page_map(d),threads=thread_map(d,objects),
                style_menus=style_menus,
                layer_order=d.body(d.body(1).rid(20)).refs(1),objects=objects,stories=stories,
                styles=dict(sorted(resolved.items())),media=resource_map(d,hash_media),
                review=review.ranges(d),comments=review.comments(d),
                history=bool(d.opaque or any('OperationStorage' in n for n in d.source)),
                masters=masters)

def summary(d,model=None):
    m=model or project(d)
    body=m['stories'][m['document']['body_id']]
    return dict(**d.stats(),document=m['document'],sections=len(m['sections']),
                body_units=body['utf16_units'],story_count=len(m['stories']),threads=len(m['threads']),
                nonempty_stories=sum(bool(x['text']) for x in m['stories'].values()),
                fixed_pages=len(m['fixed_pages']),objects=dict(Counter(o['kind'] for o in m['objects'].values())),
                placements=dict(Counter(o['placement'] for o in m['objects'].values())),
                explicit_page_breaks=body['text'].count('\x05'),column_breaks=body['text'].count('\x0c'),
                links=len(d.of_kind(2032)),bookmarks=len(d.of_kind(2035)),internal_links=len(d.of_kind(2039)),
                dates=len(d.of_kind(2034)),merge_fields=len(d.of_kind(2036)),
                equations=sum(o['kind']=='equation' for o in m['objects'].values()),footnotes=len(d.of_kind(2008)),
                comments=len(m['comments']),replies=sum(bool(c['parents']) for c in m['comments'].values()),
                anchored_ranges=len(m['review']),placeholders=len(d.of_kind(2031)),revisions=len(d.of_kind(2060)),operation_history=m['history'],
                resources=sum(x['available'] for x in m['media'].values()),
                locators=sum(bool(x.get('locator_only')) for x in m['media'].values()))

def outline(d,*,reading='current',include_review=False,show_ids=False,include_hf=False):
    model=project(d)
    live=model['document']['body_id']
    output=[]
    seen=set()
    def label(name,oid):
        return f'[{name}'+(f' #{oid}' if show_ids else '')+']'
    def emit(oid,role):
        if not oid or oid in seen or oid not in model['stories']:return
        seen.add(oid)
        s=model['stories'][oid]
        if not s['text']:return
        m=d.body(oid)
        text=revision_text(m,reading)
        if role!='Body' or show_ids:output.append(label(role,oid))
        # Dynamic fields cannot be evaluated outside the native layout engine.
        if text==s['text']:
            repl={r['offset']:('{'+r['field']+'}' if 'field' in r else label(
                model['objects'].get(r.get('drawable'),{}).get('kind','object'),r.get('drawable',r.get('ref'))))
                  for r in s['runs'].get('attachment',[])}
            text=''.join(repl.get(i,c) if c=='\ufffc' else c for i,c in offsets(text))
        text=text.replace('\x04','\n[Section]\n').replace('\x05','\n[Page break]\n')
        output.append(text.replace('\x0c','\n[Column break]\n').replace('\x0e','[note]').replace('\ufffc','[object]'))
    emit(live,'Body')
    for oid,o in model['objects'].items():
        if o['placement']=='template':output.append(label('Template '+str(o['template_id'])+' · '+str(o.get('template_tag','')),oid))
        if o.get('pages'):output.append(label('Page '+','.join(map(str,o['pages']))+' '+o['kind'],oid))
        if o.get('description'):output.append(o['description'])
        if 'thread_position' in o:
            output.append(label(f"Thread {model['threads'][o['thread_id']]['number']} · frame {o['thread_position']} of {o['thread_size']}",o['thread_id']))
        emit(o.get('storage_id'),o['kind'])
        if 'gallery' in o:
            g=o['gallery']
            output.append(label('Gallery · '+g['mode'],oid))
            if g['mode']=='shared':emit(g['shared_id'],'Shared caption')
            for j,item in enumerate(g['slides'],1):
                output.append(label('Image '+str(j),item['id']))
                if item.get('description'):output.append(item['description'])
                if g['mode']=='each':emit(item['caption_id'],'Image caption')
        if 'equation' in o:output.append(label('Equation',oid)+' '+o['equation']['source'])
        if 'chart' in o:
            chart=o['chart']
            output.append(label('Chart '+chart['type'],oid))
            if 'grid' in chart:
                g=chart['grid']
                output.append('\t'+'\t'.join(g['columns']))
                for i,row in enumerate(g['values']):
                    name=g['rows'][i] if i<len(g['rows']) else ''
                    output.append(name+'\t'+'\t'.join(str(v) if v is not None else '' for v in row))
            else:output.append('[chart data unavailable]')
        if 'table' in o:
            t=o['table']
            output.append(label('Table',oid))
            if t.get('appearance',{}).get('show_title') and t.get('name'):output.append(t['name'])
            if 'cells' not in t:output.append('[cell data unavailable]')
            else:
                if t['rows']*t['columns']<=30000:
                    values={(c['row'],c['column']):str(c.get('value','[unmodeled]')) for c in t['cells']}
                    output.extend('\t'.join(values.get((i,j),'') for j in range(1,t['columns']+1))
                                  for i in range(1,t['rows']+1))
                else:
                    output.extend(f"R{c['row']}C{c['column']}\t{c.get('value','[unmodeled]')}" for c in t['cells'])
            for c in t.get('cells',[]):
                if 'formula' in c:
                    from .formulas import address
                    cell=address(c['row']-1,c['column']-1)
                    output.append(label('Formula '+cell,oid)+' '+c['formula'].get('expression','[unmodeled]')+
                                  ' (table shows the stored result)')
            for region in t.get('merges',[]):
                output.append(label('Merged',oid)+' '+(region['first']+':'+region['last']
                              if 'first' in region else '[unmodeled]'))
        for part in ('title','caption'):
            emit(o.get(part,{}).get('storage_id'),part)
    for row in model['stories'][live]['runs'].get('footnote',[]):
        emit(row.get('note'),'Footnote')
    if include_hf:
        for sec in model['sections']:
            for variant,region in sec['variants'].items():
                for part in ('header','footer'):
                    for pos,oid in enumerate(region[part]):
                        emit(oid,f"{part} {variant} slot {pos+1}")
    if include_review:
        review.write_review(model,output,label)
    return '\n'.join(output)+'\n'
