# SPDX-License-Identifier: MPL-2.0
"""Inline drawings in independent text boxes and running slots have their own story owners."""
from .wire import scalar
from .util import require
from .text import refs_for


def has_object(blocks):
    return isinstance(blocks,list) and any(isinstance(block,dict) and isinstance(block.get('runs'),list)
        and any(isinstance(r,dict) and ('equation' in r or 'inline' in r) for r in block['runs'])
        for block in blocks)


def box_area(box):
    require(len(box)==4 and min(box[2:])>16,'allow text insets around the attachment')
    return [box[2]-12,box[3]-12]


def textbox(drawings,spec,blocks,box,owner,placeholder_text,linked):
    from .story import Story
    require(spec['kind']=='textbox' and not (owner or placeholder_text or linked or drawings.in_run
            or drawings.next_wrap or spec.get('angle') or spec.get('flip_horizontal') or
            spec.get('locked') or spec.get('insets')),'insert inline material into a plain, independent text box')
    tx=drawings.tx
    sid=tx.alloc()
    story=Story(drawings.styles,3)
    story.inline_owner=sid
    story.drawing_context=(drawings,box_area(box))
    require(1<=len(blocks)<=1000,'use 1–1000 paragraphs per box')
    for i,block in enumerate(blocks):
        if i:story.append('\n')
        story.paragraph(block)
    m=story.build()
    return tx.add(2001,m,refs_for(m),oid=sid)


def running(drawings,template,style,region,existing):
    from .read import MARGINS
    from .story import Story,put_story
    from .wrapping import flow_item
    tx=drawings.tx
    root=tx.current(1).body
    edge='top' if region=='header' else 'bottom'
    margin=lambda key:scalar(root.get(MARGINS[key]))
    w=(drawings.canvas[0]-margin('left')-margin('right'))/3-12
    h=margin(edge)-margin(region)-8
    require(w>0 and h>0 and not root.get(39),'make room in a horizontal running margin')
    sid=existing if existing else tx.alloc()
    story=Story(drawings.styles,1)
    story.inline_owner=sid
    story.drawing_context=(drawings,[w,h])
    story.begin(style)
    flow_item(story,template)
    m=story.build()
    if existing:return put_story(tx,m,existing)
    return tx.add(2001,m,refs_for(m),oid=sid)


def area(editor,sid):
    """Accept one fully verified unrotated page text box with its own text storage."""
    tx=editor.tx
    ids=editor.owners.get(sid,[])
    require(len(ids)==1,'choose one independent text box')
    oid=ids[0]
    obj=editor.drawable(oid,('textbox',),fixed=True)
    r=tx.current(oid)
    require(obj.get('storage_id')==sid and not obj.get('thread_id') and len(r.payloads)==1
            and r.body.rid(2)==r.body.rid(4)==sid and r.body.get(6)==1 and obj.get('flags')==3
            and obj.get('angle')==0 and obj.get('wrap')=='none' and len(obj['pages'])==1
            and tx.current(sid).body.get(1,3)==3,
            'use a plain page text box with an independent horizontal story')
    return box_area(obj['box'])


def check_marker(editor,obj):
    """A text-box marker is not a body marker. Never send it through body placement edits."""
    from .text import runs_for,plain,utf16slice
    tx=editor.tx
    require(obj['placement']=='inline' and len(obj['anchors'])==1,'expected one inline text box attachment')
    a=obj['anchors'][0]
    sid=a['storage_id']
    key=a['attachment_id']
    story=tx.current(sid).body
    r=tx.current(key)
    m=r.body
    require(obj.get('parent')==sid and r.kind==2003 and len(r.payloads)==1 and
            [f.n for f in m.fields]==[1,2,3,4,5] and m.rid(1)==obj['id'] and
            m.get(2)==m.get(4)==0 and scalar(m.get(3))==scalar(m.get(5))==0 and
            r.infos[0].packed(5)==[obj['id']] and not r.infos[0].packed(6) and
            [k for k,v in runs_for(story,9) if v==key]==[a['offset']] and
            utf16slice(plain(story),a['offset'],a['offset']+1)=='\ufffc' and
            [q.oid for q in tx.d.objects.values() if any(key in i.packed(5) for i in q.infos)]==[sid],
            'ambiguous or nonstandard text-box anchor')
    return sid


def check_anchor(editor,obj):
    return area(editor,check_marker(editor,obj))


def validate_inside(editor,obj,inside):
    """Changes to a non-body picture or shape require its complete visible owner."""
    from .object_edit import recent
    from .util import fields,num
    from .running import owners,REGIONS
    from .text import plain
    tx=editor.tx
    recent(tx)
    sid=check_marker(editor,obj)
    a=obj['anchors'][0]
    keys={'storage','at','attachment'}
    box=sid in editor.owners and editor.owners[sid]
    keys.add('textbox' if box else 'scope')
    fields(inside,keys,keys)
    require(obj['kind'] in ('image','shape') and obj.get('flags')==3 and not obj.get('angle') and
            obj.get('wrap')=='inline' and sid!=tx.root and tx.d.location[obj['id']]==tx.document and
            num(inside['storage'],1,2**63-1,integer=True)==sid and
            num(inside['at'],0,8_000_000,integer=True)==a['offset'] and
            num(inside['attachment'],1,2**63-1,integer=True)==a['attachment_id'] and
            [r.oid for r in tx.d.objects.values() if any(obj['id'] in x.packed(5) for x in r.infos)]
                ==[a['attachment_id']],'expected one uniquely owned unrotated inline shape or image')
    refs=[r.oid for r in tx.d.objects.values() if any(sid in x.packed(5) for x in r.infos)]
    if box:
        expected=num(inside['textbox'],1,2**63-1,integer=True)
        require(refs==list(box)==[expected],'verify the containing text box ID')
        area(editor,sid)
        return
    doc=editor.model['document']
    sections=editor.model['sections']
    matches=[(s,v,block,name) for s in sections for v,block in s['variants'].items()
             for name in REGIONS if sid in block[name]]
    require(len(matches)==1 and not tx.current(1).body.get(39),'select a single horizontal running slot')
    part,v,block,name=matches[0]
    scope=inside['scope']
    require(refs==[block['id']] and block[name].count(sid)==1 and doc[name+'_enabled'] and
            tx.current(sid).body.get(1)==1 and plain(tx.current(sid).body)=='\ufffc' and
            isinstance(scope,list) and scope and all(type(x) is int for x in scope) and
            scope==owners(sections).get(part['id']) and
            (v=='25' or (v=='24' and doc['facing_pages'] and part['pagination']['different_sides']) or
             (v=='23' and not doc['facing_pages'] and part['settings']['18']==1 and
              not part['pagination']['hide_first'] and doc['mode']=='flow')),
            'choose an enabled running picture and confirm all inheriting sections')


def verify(d,m,created):
    """Check independent 2003→drawable→weak story owner cycles where we authored them."""
    if not created:return
    for obj in m['objects'].values():
        if obj['placement']!='inline' or not obj['anchors']:continue
        a=obj['anchors'][0]
        if a['storage_id']==m['document']['body_id']:continue
        sid=a['storage_id']
        owner=m['stories'][sid]
        r=d.objects[a['attachment_id']]
        require(len(obj['anchors'])==1 and owner['kind'] in (1,3) and obj['parent']==sid
                and obj['kind'] in ('equation','shape','image') and r.kind==2003 and
                r.body.rid(1)==obj['id'] and obj['id'] not in m['layer_order'] and
                sid not in d.objects[obj['id']].infos[0].packed(5) and
                r.infos[0].packed(5)==[obj['id']] and r.oid in d.objects[sid].infos[0].packed(5),
                'invalid non-body attachment owner or dependency')

