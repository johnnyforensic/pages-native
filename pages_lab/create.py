# SPDX-License-Identifier: MPL-2.0
"""Compile a bounded JSON document specification directly into a .pages archive."""
from __future__ import annotations
from contextlib import contextmanager

from .check import structural
from .pagination import DOC_FLAGS, SECTIONS, apply_doc, apply_section, running_options
from .graph import Transaction,control
from .graphics import Drawings
from .read import MARGINS,project
from .resources import Assets
from .story import SLOTS,Story,slots,put_story
from .styles import Styles
from .table_writer import materialize
from .text import runs_for
from .util import enum, fields, num, paint, require, string, flag
from .wire import Message, ref, field

from .paper import write as write_paper

SPEC={'list_styles','style_menu','mode','paper','orientation','chart_palette','margins','styles','character_styles','sections','objects','header','footer','notes','locale','vertical','verso','number_format','page_templates'}|set(DOC_FLAGS)
SECTION={'name','background','columns','gap','blocks','section_art'}|SECTIONS
BREAK={'paragraph':'\n','page':'\x05','column':'\x0c'}


def plan(spec):
    fields(spec,SPEC,{'sections'})
    mode=enum(spec.get('mode','flow'),('flow','layout'))
    if mode=='layout':
        require(not ({'verso','hyphenate','show_ligatures'} & spec.keys()),
                'use flow for side variants and text options')
    sections=spec['sections']
    require(isinstance(sections,list) and 0<len(sections)<=100,'use 1 to 100 sections')
    tables=[]
    for section in sections:
        if mode=='layout':
            fields(section,{'name','background','template','values','header','footer','number_format'})
            continue
        fields(section,SECTION,{'blocks'})
        blocks=section['blocks']
        require(isinstance(blocks,list) and 0<len(blocks)<=30000,'use 1 to 30000 paragraphs per section')
        tables.extend(b for b in blocks if isinstance(b,dict) and 'table' in b)
    if tables:
        from .grid import seed
        return seed(tables)
    return mode+'.template'


def settings(tx,spec):
    doc=tx.current(1).body
    doc,w,h=write_paper(doc,spec)
    if 'vertical' in spec:
        from .language import VERTICAL
        vertical=flag(spec['vertical'])
        require(not vertical or (spec.get('locale') in VERTICAL
                and spec.get('mode','flow')=='flow'),'use vertical text in an East Asian flow document')
        doc=doc.put(39,int(vertical))
    margins=dict(left=72,right=72,top=72,bottom=72,header=36,footer=36)
    margins.update(fields(spec.get('margins',{}),MARGINS))
    for key,n in MARGINS.items():
        doc=doc.put(n,num(margins[key],0,500),5)
    available=w-margins['left']-margins['right'],h-margins['top']-margins['bottom']
    require(min(available)>=90,'leave at least 90 points of usable text area')
    tx.update(1,doc)
    opts=doc.rid(7)
    properties=apply_doc(tx.d.body(opts,10012),spec)
    running=[running_options(spec,sec)[0] for sec in spec['sections']]
    for region,n,edge in [('header',2,'top'),('footer',3,'bottom')]:
        slots(spec.get(region))
        enabled=any(pair.get(region) for entry in running for pair in entry.values())
        if enabled:
            require(properties.get(1)==1 or (spec.get('mode')=='layout' and not spec.get('facing_pages')),
                    'use independent layout sheets for running matter')
            require(margins[region]+14<=margins[edge],f'leave space between {region} and body text')
        properties=properties.put(n,int(enabled))
    if 'locale' in spec:
        from .language import locale_id
        properties=properties.put(22,locale_id(spec['locale']))
    if 'notes' in spec:
        from .notes import apply
        properties=apply(properties,spec['notes'])
    tx.update(opts,properties)
    return (w,h),available


def add_section(styles,section,first,spec,page=None,drawings=None):
    """Section variants are independent header/footer stories. Reuse only the first section."""
    tx=styles.tx
    seed=runs_for(tx.d.body(tx.root),17)[0][1]
    original=tx.d.body(seed,10011)
    running,number_format,own=running_options(spec,section)
    from .section_art import make as make_art
    art=make_art(drawings,section,spec)
    independent=own or any(set(item)&{'header','footer','number_format','verso','section_art','first_page'} for item in spec['sections'])
    options={k:v for k,v in section.items() if k in ('hide_first','start_at','start_on')}
    if independent:options['match_previous']=False
    if running.get(24):options['different_sides']=True
    m=apply_section(original,options,spec.get('facing_pages',False))
    if running.get(23):m=m.put(18,1).put(17,0)
    if 'name' in section:m=m.put(26,string(section['name'],limit=120))
    chosen=tx.layout_pages.get(page)
    if 'background' in section:m=m.put(30,field(1,paint(section['background'])))
    elif chosen and chosen[2]:m=m.put(30,field(1,paint(chosen[2])))
    for n in (23,24,25):
        block=tx.d.body(original.rid(n),10143)
        assign=n==23 and chosen
        artwork=art if n==25 else []
        if first and not running.get(n) and not assign and not artwork:continue
        owners=[]
        for side,key in [(1,'header'),(2,'footer')]:
            ids=block.refs(side)
            require(len(ids)==3,'header/footer slot count changed')
            stories=[]
            values=running.get(n,{}).get(key,{})
            for oid,slot in zip(ids,SLOTS,strict=True):
                text=values.get(slot)
                if isinstance(text,dict):
                    from .inline_place import running as make_running
                    require(drawings is not None,'use ordinary sections for running drawings')
                    sid=make_running(drawings,text,values.get('style','Header & Footer'),key,oid if first else None)
                elif text:
                    body=Story(styles,1).header(text,values.get('style','Header & Footer'),number_format)
                    sid=put_story(tx,body,oid if first else None)
                elif first:sid=oid
                else:sid=put_story(tx,tx.d.body(oid,2001))
                stories.append(sid)
            owners.extend(stories)
            block=block.replace(side,map(ref,stories))
        if artwork:
            require(not block.all(3),'section seed already has drawings')
            block=block.replace(3,map(ref,artwork))
            owners.extend(artwork)
            if first:tx.update(original.rid(n),block,refs=owners)
        if assign:
            from .masters import set_assignment
            sid=original.rid(n) if first else tx.alloc()
            block=set_assignment(tx,page,block,sid)
            if first:tx.update(sid,block)
            else:m=m.put(n,ref(tx.add(10143,block,owners,oid=sid)))
        elif not first:
            m=m.put(n,ref(tx.add(10143,block,owners)))
    if first:
        tx.update(seed,m)
        return seed
    entry=tx.add(3047,Message())
    layer=tx.add(10016,Message().put(1,ref(0)+field(2,ref(entry))),[entry])
    m=m.put(29,ref(layer))
    return tx.add(10011,m,[m.rid(n) for n in (23,24,25,29)])


def body(styles,drawings,available,spec):
    from .contents import Contents
    s=Story(styles,0)
    contents=None
    breaks=1
    if any(isinstance(b,dict) and 'contents' in b for section in spec['sections']
           for b in section.get('blocks',[])):
        contents=Contents(styles)
    layout=spec.get('mode')=='layout'
    for index,section in enumerate(spec['sections']):
        if index:
            s.append('\x04')
            breaks+=1
        section_id=add_section(styles,section,index==0,spec,page=index+1,drawings=drawings)
        s.number_format=section.get('number_format',spec.get('number_format','decimal'))
        s.sections.append((s.pos,section_id))
        from .columns import encode
        value,cols,max_width=encode(section.get('columns',1),section.get('gap'),available[0])
        lid=styles.layout(value)
        s.layouts.append((s.pos,lid))
        if layout:
            s.begin()
            continue
        require(max_width>=55,'columns too narrow')
        s.drawing_context=drawings,(max_width,available[1])
        for i,raw in enumerate(section['blocks']):
            if isinstance(raw,str):
                block={'text':raw}
            else:
                require(isinstance(raw,dict),'each paragraph is a string or object')
                block=dict(raw)
            attached=block.get('break_before')=='inline'
            if attached:
                previous=section['blocks'][i-1]
                require(i and 'table' in block and 'style' not in block and
                        (isinstance(previous,str) or isinstance(previous,dict) and
                        ('text' in previous or 'runs' in previous)),
                        'inline tables follow a text paragraph and inherit its style')
                block.pop('break_before')
            elif not i:
                require('break_before' not in block,'sections start on a fresh page')
            else:
                how=enum(block.pop('break_before','paragraph'),BREAK)
                require(how!='column' or cols>1,'a column break requires multiple columns')
                breaks+=int(how=='page')
                s.append(BREAK[how])
            if 'contents' in block:
                require(cols==1,'place the table of contents in a single column')
                contents.insert(s,block)
            elif 'gallery' in block:
                from .gallery import make
                from .graph import prototype
                require(not set(block)&{'kind','items'},'use gallery for the inline list of items')
                width=num(block.get('width',min(max_width,396)),48,max_width)
                height=num(block.get('height',width*2/3),48,available[1]-36)
                s.begin(block.get('style','Body'))
                items=block.pop('gallery')
                oid=make(drawings,dict(block,kind='gallery',items=items),(0,0,width,height),inline=True)
                s.attach_field(styles.tx.add(2003,prototype(2003,1736323).body.put(1,ref(oid)),[oid]))
            elif 'movie' in block:
                from .media import make
                from .graph import prototype
                require(not set(block)&{'kind','asset'},'use movie for the inline asset key')
                s.begin(block.get('style','Body'))
                oid=make(drawings,{**{k:v for k,v in block.items() if k!='movie'},'kind':'movie','asset':block['movie']},
                         inline=(max_width,available[1]))
                aid=styles.tx.add(2003,prototype(2003,1736323).body.put(1,ref(oid)),[oid])
                s.attach_field(aid)
            elif 'image' in block or 'table' in block:
                if not attached:s.begin(block.get('style','Body'))
                aid=(drawings.inline_image(block,max_width,available[1]) if 'image' in block
                     else materialize(styles,block,max_width,available[1]))
                s.attach_field(aid)
            else:
                s.paragraph(block,restart=i==0)
                if contents:contents.collect(s,block,breaks)
    if contents:contents.build(available[0])
    if 'notes' in spec:
        require(s.notes,'provide a note run in a body paragraph')
        if spec['notes'].get('placement')=='document':
            s.append('\x04')
            s.sections.append((s.pos,add_section(styles,{},False,spec,drawings=drawings)))
            s.begin()
    put_story(styles.tx,s.build(),styles.tx.root)
    return breaks


@contextmanager
def build(spec,assets=None):
    seed=plan(spec)
    with control(seed) as d:
        tx=Transaction(d,created=True)
        if seed.endswith('.pages'):tx.drop_seed_view()
        canvas,available=settings(tx,spec)
        styles=Styles(tx,spec.get('styles',{}),spec.get('character_styles'))
        images=Assets(tx,assets or {})
        styles.assets=images
        from .lists import define as list_definitions,install
        from .util import flag as option
        if option(spec.get('style_menu',False)):
            for oid,name,_ in tx.new_styles:
                if name and tx.current(oid).kind in (2021,2022):install(tx,oid)
        if 'list_styles' in spec:list_definitions(tx,images,spec['list_styles'],styles.lists)
        graphics=Drawings(styles,images,canvas)
        from .masters import define
        instances=define(graphics,spec)
        minimum_pages=body(styles,graphics,available,spec)
        graphics.objects(spec.get('objects',[]),minimum_pages,instances)
        if 'chart_palette' in spec:
            from .charts import set_palette
            require(tx.chart_links,'chart_palette requires a chart')
            set_palette(tx,spec['chart_palette'])
        require(images.bindings.keys()==tx.used_assets,'extra --asset binding')
        if d.of_kind(6001):
            from .grid import refresh_count,commit
            require(len(tx.table_specs)==len(d.of_kind(6001)),'grid count changed while writing the body')
            commit(tx,tx.table_specs)
            refresh_count(tx)
        tx.seed=seed
        yield tx


def create(spec,destination,assets=None):
    with build(spec,assets) as tx:
        def verify(d):
            from .compare import against
            return against(tx,d)
        return tx.finish(destination,validate=verify)


def check_spec(d,spec,assets=None):
    from .compare import against
    with build(spec,assets) as tx:
        tx.prepare()
        result=structural(d,created=True)
        return {**result,**against(tx,d)}

