# SPDX-License-Identifier: MPL-2.0
"""Section and page field options established by controls 135–149."""
from .util import require, fields, flag, num, enum
from .text import runs_for, units, plain
from .wire import Message, field

DOC_FLAGS={'hyphenate':9,'show_ligatures':10,'facing_pages':34}
SECTION_FLAGS={'match_previous':17,'different_sides':19,'hide_first':28}
SIDE=('next','right','left')
FORMATS=('decimal','upper-roman','lower-roman','upper-alpha','lower-alpha')
NATIVE=FORMATS[:3]+('upper-alpha-symbolic','lower-alpha-symbolic')
SECTIONS={'start_on','start_at','hide_first','number_format','header','footer','verso','first_page'}


def number(n,kind):
    """Represent a verified logical page number for a local PDF test."""
    require(type(n) is int and n>=1,'invalid page number')
    if kind=='decimal':return str(n)
    enum(kind,FORMATS)
    if kind.endswith('alpha'):
        letters=''
        while n:n,place=divmod(n-1,26);letters=chr(65+place)+letters
        result=letters
    else:
        require(n<4000,'check large Roman page numbers in Pages')
        result=''
        for size,label in ((1000,'M'),(900,'CM'),(500,'D'),(400,'CD'),(100,'C'),
                           (90,'XC'),(50,'L'),(40,'XL'),(10,'X'),(9,'IX'),(5,'V'),(4,'IV'),(1,'I')):
            count,n=divmod(n,size)
            result+=label*count
    return result.lower() if kind.startswith('lower') else result


def page_field(total,kind):
    index=FORMATS.index(enum(kind,FORMATS))
    return Message().put(1,field(2,int(total))).put(2,index).put(4,NATIVE[index])


def format_name(m):
    k=m.get(2)
    return FORMATS[k] if isinstance(k,int) and 0<=k<len(FORMATS) and m.string(4)==NATIVE[k] else 'unknown'


def doc_values(opts):
    return {k:bool(opts.get(n)) if opts.get(n) in (0,1) else None for k,n in DOC_FLAGS.items()}


def section_values(m):
    info={k:bool(m.get(n)) if m.get(n) in (0,1) else None for k,n in SECTION_FLAGS.items()}
    info['start_on']=dict(enumerate(SIDE)).get(m.get(20),'unknown')
    info['start_at']=m.get(22) if m.get(21)==1 else None
    return info


def apply_doc(m,options):
    for key,tag in DOC_FLAGS.items():
        if key in options:m=m.put(tag,int(flag(options[key])))
    return m


def apply_section(m,options,facing):
    for key,tag in SECTION_FLAGS.items():
        if key in options:
            val=flag(options[key])
            if key=='different_sides' and val:require(facing,'different sides require facing pages')
            m=m.put(tag,int(val))
    if 'start_on' in options:
        value=SIDE.index(enum(options['start_on'],SIDE))
        require(facing or value==0,'a side-specific start requires facing pages')
        m=m.put(20,value)
    if 'start_at' in options:
        value=options['start_at']
        m=m.put(21,int(value is not None)).put(22,1 if value is None else num(value,1,3999,integer=True))
    return m


def running_options(spec,section):
    """Resolve exact variant content. An empty section override clears a slot family."""
    from .story import slots, SLOTS
    own=bool(set(section)&{'header','footer','number_format','verso'})
    base={k:slots(section.get(k,spec.get(k))) for k in ('header','footer')}
    both=section.get('verso',spec.get('verso'))
    if both is not None:
        require(spec.get('facing_pages') is True,'verso headers require facing pages')
        fields(both,{'header','footer'})
        left={k:slots(both[k]) if k in both else base[k] for k in base}
    else:left={}
    first={}
    if 'first_page' in section:
        require(spec.get('mode','flow')=='flow' and not spec.get('facing_pages') and
                not section.get('hide_first') and not section.get('section_art'),
                'use an ordinary flow section for a distinct first page')
        custom=fields(section['first_page'],{'header','footer'})
        require(custom,'supply a first-page header or footer')
        first={k:slots(custom[k]) if k in custom else base[k] for k in base}
        require(any(first.values()),'use hide_first to clear both first-page regions')
    kind=enum(section.get('number_format',spec.get('number_format','decimal')),FORMATS)
    for region in [base,left,first]:
        for key,data in region.items():
            if data:require(any(data.get(k) for k in SLOTS),'provide a nonempty '+key+' slot')
    return {25:base,24:left,23:first},kind,own


def change(editor,op):
    tx=editor.tx
    doc=tx.current(1).body
    settings=doc.rid(7)
    opts=tx.current(settings).body
    require(opts.get(1)==1,'pagination edits require word processing')
    common={'op','from','to'}
    before,after=op['from'],op['to']
    require(before!=after,'setting unchanged')
    if op['op']=='page_format':
        fields(op,common|{'storage','at'},common|{'storage','at'})
        _,m=editor.storage(op)
        at=num(op['at'],0,units(plain(m)),integer=True)
        oid=dict(runs_for(m,9)).get(at)
        require(oid and tx.current(oid).kind==2043,'select an actual page or total field')
        require(sum(ref==oid for r in tx.d.of_kind(2001) for _,ref in runs_for(r.body,9))==1,
                'the selected page field is shared')
        field_value=tx.current(oid).body
        total=field_value.sub(1).get(2)
        require(total in (0,1) and bytes(field_value)==bytes(page_field(total,before)),
                'old page format or field data differs')
        tx.update(oid,page_field(total,after))
        return
    require(isinstance(before,dict) and isinstance(after,dict) and before and before.keys()==after.keys(),
            'match old and new setting keys')
    if any(o.get('placement')=='section' for o in editor.model['objects'].values()):
        require(not set(after)&{'facing_pages','match_previous','different_sides','hide_first'},
                'check inherited section artwork and page variants in Pages')
    if op['op']=='page_settings':
        fields(op,common,common)
        fields(before,DOC_FLAGS)
        apply_doc(opts,before)
        require(all(doc_values(opts)[k] is v for k,v in before.items()),'document option mismatch')
        if after.get('facing_pages') is False:
            for v in editor.model['sections']:
                s=tx.current(v['id']).body
                require(s.get(19)==0 and s.get(20)==0,'resolve side-specific sections first')
        tx.update(settings,apply_doc(opts,after))
        return
    keys=common|{'section'}
    fields(op,keys,keys)
    sid=num(op['section'],1,2**63-1,integer=True)
    require(sum(v['id']==sid for v in editor.model['sections'])==1,'choose one listed section')
    m=tx.current(sid).body
    fields(before,set(SECTION_FLAGS)|{'start_at','start_on'})
    require(all(m.get(n) in (0,1) for n in (*SECTION_FLAGS.values(),21)) and m.get(20) in (0,1,2),
            'unfamiliar section metadata')
    facing=opts.get(34)==1
    apply_section(m,before,facing)
    require(all(section_values(m)[k]==v for k,v in before.items()),'section value mismatch')
    tx.update(sid,apply_section(m,after,facing))


def proof_sequence(model,count,starts=None):
    """Infer physical section starts only when explicit breaks account for the pages.

    A proof can instead supply the actually observed first page of each section.
    Hidden first headers and mirrored pages are indexed by physical page.
    """
    parts=model['sections']
    settings=model['document']
    text=model['stories'][settings['body_id']]['text']
    segments=text.split('\x04')
    has_map=starts is not None
    if has_map:
        require(isinstance(starts,list) and len(starts)==len(parts) and
                all(type(i) is int and 1<=i<=count for i in starts)
                and starts==sorted(set(starts)),'supply the physical starting page of each section')
    elif len(parts)!=len(segments):return None
    inferred=[]
    fillers=set()
    page=1
    for i,s in enumerate(parts):
        rules=s['pagination']
        side=rules['start_on']
        if settings['facing_pages'] and ((side=='right' and not page%2) or (side=='left' and page%2)):
            fillers.add(page)
            page+=1
        inferred.append(page)
        if has_map:
            require(starts[i]>=page,'section begins before preceding explicit page breaks')
            page=starts[i]
        page+=1+(segments[i].count('\x05') if i<len(segments) else 0)
    if not has_map:
        starts=inferred
        if len(parts)>1 and page-1!=count:
            # A common header repeated for every section is still unambiguous.
            return None
    require(not starts or starts[-1]<=count,'expected more pages for the requested section starts')
    if starts!=inferred or page-1!=count:fillers.clear()
    indices={}
    group=-1
    totals={}
    for i,first in enumerate(starts):
        rules=parts[i]['pagination']
        start=rules['start_at']
        if i==0 or start is not None:group+=1
        if start is None:start=indices.get(first-1,{}).get('number',first-1)+1
        last=starts[i+1]-1 if i+1<len(starts) else count
        owner=i
        while owner and parts[owner]['pagination']['match_previous']:owner-=1
        for p in range(first,last+1):
            if p in fillers:continue
            totals[group]=start+p-first
            first_special=p==first and parts[owner].get('settings',{}).get('18')==1
            indices[p]={'number':start+p-first,'section':i,'owner':owner,'group':group,
                        'hidden':bool(p==first and rules['hide_first']),
                        'variant':'23' if first_special else '24' if settings['facing_pages'] and p%2==0 and
                            parts[owner]['pagination']['different_sides'] else '25'}
    for state in indices.values():state['total']=totals[state['group']]
    return indices

