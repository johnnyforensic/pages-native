# SPDX-License-Identifier: MPL-2.0
"""Trace page creation and object ownership without emitting document text or changing files."""
from collections import Counter,defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from .pagination import proof_sequence
from .read import project,resolve_style
from .running import owners
from .snapshot import fingerprint
from .text import offsets,BREAKS
from .util import require,num


ROUTES={
 'flow':'Use View → Show Invisibles. Check body breaks and paragraph pagination before removing a blank page. A paragraph edit can reflow later pages.',
 'layout':'Use View → Page Thumbnails. Choose the intended page by position and section ID. Confirm every object and the page template before removing a page.',
 'unknown':'Open a staged copy in Pages to identify its document mode.',
 'grouped':'Select the containing group first. Inspect its lock and the nested object in Arrange.',
 'locked':'Use Arrange → Unlock only on the intended work object. Check ancestor groups and linked frames.',
 'thread':'One story flows through several frames. Check overflow in every linked box after a change.',
 'template':'Use Edit Page Templates. Changing a definition can affect more than one page.',
 'section':'Use Arrange → Section Layouts. Check selection, linked sections and the front, back and first-page variants.',
 'running':'Check Document settings, section inheritance, page sides and first-page visibility before clearing a header or footer.',
 'anchored':'Use Arrange → Move with Text and Text Wrap. Inspect the attachment offset and its paragraph before changing earlier text.',
 'inline':'Select the object within its owning story. Its physical page can change with text flow.',
 'fixed':'Use the page and layer order. A drawing may be behind another object or beyond the current last page.',
 'review':'Inspect Comments & Changes and the revision display. Do not accept or reject revisions to remove a visible mark without explicit intent.',
 'style':'Check paragraph pagination, borders, background and character formatting. A rule or highlight may be a style property.',
 'fields':'Check links, merge tags, notes and generated fields. Keep the underlying field if the request is only about its appearance.',
 'spread':'Check Facing Pages and the section start side. A side-specific section can create a spacer sheet.',
 'unassigned':'Inspect the owning layer in Pages before editing a drawing with unresolved placement.',
 'pdf':'Check a fresh full-document export. Blank-looking sheets can contain images, vector artwork, hidden text, running fields or white objects.',
 'background':'Inspect Section or Page Background and the applied template. A background is separate from ordinary drawing layers.',
 'history':'Preserve the native history and opaque records. Inspect a staged work copy in Pages.',
 'contents':'Refresh the table of contents in Pages and check every destination after reflow.',
 'missing':'Resolve missing resources on a staged copy before editing. Never fetch a locator from document data.',
}


def style_findings(m):
    cache={}
    rows=[]
    for sid,st in m['stories'].items():
        if not st['text']:continue
        found=defaultdict(list)
        for kind in ('paragraph','character','layout'):
            previous=None
            for row in st['runs'].get(kind,[]):
                k=row.get('ref')
                if k is None and kind=='paragraph':k=previous
                previous=k
                if k is None:continue
                if k not in cache:cache[k]=resolve_style(m['styles'],k)
                style=cache[k]
                flags=[q for q in ('page_break_before','keep_together','keep_with_next','border_sides',
                                     'underline','strike','paragraph_fill','background') if style.get(q)]
                flags=[x for x in flags if x not in ('paragraph_fill','background') or style[x].get('alpha')!=0]
                if (style.get('columns') or 0)>1:flags.append('columns')
                if flags:found[(kind,k,tuple(flags))].append(row['offset'])
        for (kind,k,flags),positions in found.items():
            rows.append(dict(storage=sid,role=st['role'],run=kind,style=k,attributes=list(flags),
                             offsets=positions[:64],total=len(positions)))
    return rows


def body_signals(st):
    text=st['text']
    breaks=[]
    at_start=True
    counts=Counter()
    tail=0
    space=0
    for at,char in offsets(text):
        if char in BREAKS:
            k=BREAKS[char]
            counts[k]+=1
            if k in ('page','column','section'):
                breaks.append(dict(at=at,kind=k,preceding_segment_has_only_space=at_start))
                at_start=True
        if not char.isspace() and char not in BREAKS:
            at_start=False
            tail=space=0
        else:
            if char in BREAKS:tail+=1
            space+=1
    return dict(storage=st['storage_id'],units=st['utf16_units'],breaks=dict(counts),
                boundaries=breaks,trailing_breaks=tail,trailing_whitespace_units=space,
                last_segment_has_only_space=at_start,
                scope='Stored UTF-16 offsets. Review deleted and inserted ranges before following a boundary.')


def section_map(d,m):
    scopes=owners(m['sections'])
    by={k:owner for owner,items in scopes.items() for k in items}
    templates={t['id']:t for t in m['masters']}
    out=[]
    for p,s in enumerate(m['sections'],1):
        sid=s['id']
        item=dict(section=sid,at=s['offset'],running_owner=by[sid],running_scope=scopes.get(sid,[]),
                  first_page_variant_code=s['settings']['18'],pagination=s['pagination'],
                  background=bool(d.body(sid).get(30)),stored_slots=[],artwork=[])
        for key,entry in s['variants'].items():
            if entry.get('unmodeled_layout'):item['unmodeled_layout']=True
            for oid in entry.get('layout_objects',[]):item['artwork'].append(dict(variant=int(key),object=oid))
            for name in ('header','footer'):
                for loc,oid in zip(('left','center','right'),entry[name]):
                    st=m['stories'].get(oid)
                    if st is None:
                        item['unknown_slots']=True
                        continue
                    if st['text'] or st['runs'].get('attachment'):
                        item['stored_slots'].append(dict(storage=oid,variant=int(key),region=name,slot=loc,
                                enabled=m['document'][name+'_enabled'],units=st['utf16_units'],
                                attachment_count=len(st['runs'].get('attachment',[]))))
        if m['document']['mode']=='layout':
            template=templates.get(s.get('template_id'))
            item.update(page=p,template_id=s.get('template_id'),page_objects=m['fixed_pages'].get(p,[]))
            if template is not None:
                item.update(template_objects=[r['id'] for r in template['objects']],
                            template_background=bool(template.get('background') or template.get('unmodeled_fill')))
            else:item['unknown_template']=True
            item['no_fixed_items']=not item['page_objects']
        out.append(item)
    return out


def object_map(m):
    out=[]
    indices={oid:i for i,oid in enumerate(m['layer_order'])}
    for oid,o in m['objects'].items():
        row=dict(object=oid,kind=o['kind'],placement=o['placement'],pages=o['pages'],
                 anchors=[{k:v[k] for k in ('storage_id','offset','attachment_id')} for v in o['anchors']])
        if oid in indices:row['layer_index']=indices[oid]
        for k in ('locked','wrap','group_id','group_path','containing_page','thread_id','thread_storage_id',
                  'storage_id','parent','template_id','section_id','section_scope','layout_id','variant',
                  'unresolved_group','children'):
            if k in o:row[k]=o[k]
        row['locked_ancestors']=[k for k in o.get('group_path',[]) if m['objects'][k].get('locked')]
        if o['placement'] in ('fixed','section','template','grouped'):
            box=o.get('page_box' if o['placement']=='grouped' else 'box')
            if box and all(type(x) in (float,int) for x in box):
                x,y,w,h=box
                row['frame']=box
                row['frame_outside_paper']=min(x,y)<-.05 or x+w>m['document']['size'][0]+.05 or y+h>m['document']['size'][1]+.05
        out.append(row)
    return out


def field_map(m):
    found=[]
    for sid,story in m['stories'].items():
        for name in ('field','footnote','bookmark','attachment'):
            for item in story['runs'].get(name,[]):
                if not item.get('ref') or 'drawable' in item:continue
                found.append(dict(storage=sid,role=story['role'],at=item['offset'],kind=name,
                                  ref=item['ref'],type=item.get('type'),meaning=item.get('field') or
                                  ('link' if 'url' in item else 'unspecified')))
    return found


def pdf_check(pdf,m,starts):
    from .proof import inspect_pdf,raster,glyphs
    before=fingerprint(pdf)
    results=[]
    doc=m['document']
    layout=doc['mode']=='layout'
    with TemporaryDirectory(prefix='pages-diagnostic-') as folder:
        pages=inspect_pdf(pdf,folder,1)
        n=len(pages)
        sizes=all(all(abs(x-y)<=.1 for x,y in zip(page['size'],doc['size'])) for page in pages)
        mapping=None
        if not layout and sizes and not m['review']:
            try:mapping=proof_sequence(m,n,starts)
            except ValueError:
                if starts is not None:raise
        else:require(starts is None,'section page overrides need a matching flow PDF without review ranges')
        for page in pages:
            i=page['page']
            image=raster(Path(folder)/f'page-{i:03d}.png')
            uniform=all(low==high for low,high in image.getextrema())
            printable=sum(1 for _ in glyphs(page))
            row=dict(page=i,printable_glyphs=printable,uniform_raster_at_1x=uniform,
                     pdf_annotations=len(page['links'])+len(page.get('destinations',[])),
                     fixed_object_ids=m['fixed_pages'].get(i,[]))
            if not printable:row['inspect']='uniform raster' if uniform else 'graphics or other marks without text'
            elif uniform:row['inspect']='text without visible contrast at this resolution'
            if sizes and layout and n==len(m['sections']):row['section']=m['sections'][i-1]['id']
            if mapping is not None:
                state=mapping.get(i)
                if state:
                    row.update(section=m['sections'][state['section']]['id'],number=state['number'],
                               owner=m['sections'][state['owner']]['id'],running_hidden=state['hidden'])
                else:row['possible_side_filler']=True
            results.append(row)
    require(fingerprint(pdf)==before,'PDF changed during inspection')
    return dict(pdf_sha256=before['sha256'],page_count=n,paper_matches=sizes,
                layout_count_matches=n==len(m['sections']) if layout else None,
                fixed_pages_outside_export=sorted(k for k,v in m['fixed_pages'].items() if v and k>n),
                section_map='supplied' if starts else 'layout' if layout and sizes and n==len(m['sections'])
                    else 'inferred' if mapping is not None else 'unresolved',pages=results,
                qualification='The supplied PDF is an observation. Matching dimensions do not authenticate it. Uniform pixels do not prove that a page is disposable.')


def check_removal(path,digest,m,position):
    from .edit import changes
    require(m['document']['mode']=='layout','probe only an independent layout page')
    n=num(position,1,len(m['sections']),integer=True)
    s=m['sections'][n-1]
    op=dict(op='layout_remove_blank',section=s['id'],name=s['name'])
    try:
        with changes(path,dict(source_sha256=digest,operations=[op])) as (tx,_):
            tx.prepare()
            count=len(tx.consumed)
    except (ValueError,KeyError,TypeError,IndexError):
        # Some parser exceptions can contain document text. Do not echo them here.
        return dict(page=n,section=s['id'],eligible=False,reason='The guarded blank-page operation refused this sheet. Check objects, background, template, running stories, links, history and section metadata.')
    return dict(page=n,section=s['id'],eligible=True,records_in_scope=count,
                reason='Only the in-memory preconditions passed. Inspect a full export and use a separate, explicitly requested patch on a derivative.')


def diagnose(d,pdf=None,section_pages=None,probe_page=None):
    before=fingerprint(d.path)
    require(section_pages is None or pdf is not None,'supply a PDF when specifying section pages')
    m=project(d)
    doc=m['document']
    result=dict(source_sha256=before['sha256'],mode=doc['mode'],paper_points=doc['size'],
                facing_pages=doc['facing_pages'],tracking=doc['tracking'],comments=len(m['comments']),
                revisions=dict(Counter(x['action'] for x in m['review'])),history=m['history'],
                missing_assets=sum(not v['available'] and not v.get('locator_only') for v in m['media'].values()),
                locator_only_assets=sum(bool(v.get('locator_only')) for v in m['media'].values()),
                sections=section_map(d,m),objects=object_map(m),style_signals=style_findings(m),
                fields=field_map(m),body=body_signals(m['stories'][doc['body_id']]))
    routes={doc['mode']}
    if doc['facing_pages']:routes.add('spread')
    if doc['tracking'] or m['comments'] or m['review']:routes.add('review')
    if result['missing_assets']:routes.add('missing')
    if m['history']:routes.add('history')
    if result['fields']:routes.add('fields')
    if result['style_signals']:routes.add('style')
    if d.of_kind(2240):routes.add('contents')
    for obj in result['objects']:
        routes.add(obj['placement'])
        if obj.get('thread_id'):routes.add('thread')
        if obj.get('locked') or obj.get('locked_ancestors'):routes.add('locked')
    for s in result['sections']:
        if s['stored_slots'] or s.get('unknown_slots'):routes.add('running')
        if s['background'] or s.get('template_background'):routes.add('background')
        if s.get('template_objects'):routes.add('template')
        if s['artwork'] or s.get('unmodeled_layout'):routes.add('section')
    if pdf is not None:
        result['export']=pdf_check(pdf,m,section_pages)
        routes.add('pdf')
    if probe_page is not None:
        result['layout_probe']=check_removal(d.path,before['sha256'],m,probe_page)
    result['inspect']={k:ROUTES[k] for k in sorted(routes) if k in ROUTES}
    require(before==fingerprint(d.path),'document changed during diagnosis')
    return result

