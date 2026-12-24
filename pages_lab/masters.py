# SPDX-License-Identifier: MPL-2.0
"""Layout templates, page-specific instantiation and tagged text placeholders.

Master identity in a page descriptor is a UUID, not the master record number.
Template definitions and page objects have separate native story identities.
"""
from __future__ import annotations
from .wire import Message, field, ref, FormatError
from .util import require, fields, string, paint, flag, box_of, num
from .text import runs_for, reference_table


def assignments(d,ids):
    """Map raw master UUID pairs to their unique numeric object IDs."""
    result={}
    wanted=set(ids)
    for component in map(Message,d.body(2,11006).all(3)):
        for item in map(Message,component.all(11)):
            if item.get(1) not in wanted:continue
            uid=item.get(2)
            result[uid]=item.get(1) if uid not in result else None
    return result


def describe(d,settings,parts,objects):
    from .read import color
    masters=[]
    refs=assignments(d,settings['masters'])
    for oid in settings['masters']:
        m=d.body(oid)
        entry={'id':oid,'name':m.string(1),'objects':[]}
        if m.get(6):
            fill=color(m.sub(6,1))
            if fill:entry['background']=fill
            else:entry['unmodeled_fill']=True
        for item in map(Message,m.all(3)):
            child=item.rid(2)
            node={'id':child,'tag':item.string(1),'order':item.get(3)}
            if child in objects and objects[child].get('parent')==oid:
                obj=objects[child]
                obj.update(template_id=oid,template_tag=node['tag'])
                if obj['placement']=='unassigned':obj['placement']='template'
            else:node['unverified_owner']=True
            entry['objects'].append(node)
        masters.append(entry)
    for sec in parts:
        for v in sec['variants'].values():
            entry=d.body(v['id'])
            if entry.get(4):
                val=refs.get(entry.sub(4).get(1))
                v['template_id']=val
                if settings['mode']=='layout':
                    if 'template_id' not in sec:sec['template_id']=val
                    elif sec['template_id']!=val:sec['template_id']=None
    layer=d.body(d.body(1).rid(3))
    for row in map(Message,layer.sub(2).all(1)):
        oid=row.rid(2)
        if oid in objects:objects[oid]['template_tag']=row.string(1)
    return masters


def add_marker(tx):
    from .graph import fresh_uuid, source_records
    proto=source_records('155-template-placeholder.pages')[1733555]
    return tx.add(2031,Message().put(1,field(1,fresh_uuid())).put(2,0),proto=proto)


def placeholder(tx,m):
    """Add a single all-story placeholder with an independent native marker."""
    marker=add_marker(tx)
    require(not m.get(11) and m.string(3),'choose a nonempty plain placeholder')
    return m.put(11,reference_table([(0,marker)]))


def define(draw,spec):
    """Build local layout templates and materialize in-page object instances."""
    tx=draw.tx
    entries=spec.get('page_templates',[])
    require(isinstance(entries,list) and len(entries)<=32,'use at most 32 page templates')
    require(spec.get('mode')=='layout' or 'page_templates' not in spec,'templates require page layout')
    if not entries:
        require(not any(set(s)&{'template','values'} for s in spec['sections']),'define the page template first')
        return []
    catalog={}
    names={'blank'}
    doc=tx.current(1)
    master_ids=[]
    for plan in entries:
        fields(plan,{'name','background','objects'},{'name'})
        name=string(plan['name'],limit=64)
        require(name.strip()==name and name.casefold() not in names,'duplicate or invalid template name')
        names.add(name.casefold())
        members=plan.get('objects',[])
        require(isinstance(members,list) and len(members)<=60,'use up to 60 objects on each template')
        helper=tx.add(3047,Message())
        master=tx.alloc()
        base=Message().put(1,name).put(4,1).put(5,0).put(7,ref(helper))
        if 'background' in plan:base=base.put(6,field(1,paint(plan['background'])))
        used=set()
        objects=[]
        shape_ids=[]
        for raw in members:
            require(isinstance(raw,dict) and 'tag' in raw,'every page template object needs a tag')
            item=dict(raw)
            tag=string(item.pop('tag'),limit=64)
            require(tag.strip()==tag and tag.casefold() not in used,'ambiguous tag within template')
            used.add(tag.casefold())
            marker=flag(item.pop('placeholder',False))
            if marker:
                require(item.get('kind')=='textbox' and isinstance(item.get('text'),str)
                        and item['text'],'use a single plain textbox for a placeholder')
            require(not (set(item)&{'page','caption','title','mask'}) and
                    item.get('kind') not in ('chart','group'),'use a plain fixed template drawing')
            oid=draw.item(item,owner=master,placeholder_text=marker)
            shape_ids.append(oid)
            objects.append(field(1,tag)+field(2,ref(oid))+field(3,len(objects)))
        objects.sort(key=lambda row:Message(row).string(1).encode('utf-16-be'))
        tx.add(10017,base.replace(3,objects),[*shape_ids,helper],oid=master)
        master_ids.append(master)
        uid=next(Message(r).get(2) for r in tx.uuid[1] if Message(r).get(1)==master)
        catalog[name]=(master,uid,plan)
    tx.update(1,doc.body.replace(48,[*doc.body.all(48),*map(ref,master_ids)]),
              refs=[*doc.infos[0].packed(5),*master_ids])
    instances=[]
    for page,section in enumerate(spec['sections'],1):
        if 'template' not in section:
            require('values' not in section,'values require a page template')
            continue
        name=string(section['template'],limit=64)
        require(name in catalog,'select a named page template')
        master,uid,plan=catalog[name]
        tx.layout_pages[page]=(master,uid,plan.get('background'))
        values=section.get('values',{})
        fields(values,{item['tag'] for item in plan.get('objects',[]) if item.get('placeholder')})
        for item in plan.get('objects',[]):
            obj={**item,'page':page}
            tag=obj.pop('tag')
            marker=obj.pop('placeholder',False)
            if tag in values:obj['text']=string(values[tag],limit=4096)
            instances.append((obj,tag,marker and tag not in values))
    return instances


def set_assignment(tx,page,block,sid):
    assignment=tx.layout_pages.get(page)
    if not assignment:return block
    master,uid,_=assignment
    tx.page_assignments[sid]=master
    return block.put(4,field(1,uid))


def verify_assignments(tx,d):
    if not tx.page_assignments:return
    refs=assignments(d,d.body(1).refs(48))
    for sid,mid in tx.page_assignments.items():
        require(refs.get(d.body(sid,10143).sub(4).get(1))==mid,'wrong page template assignment')


def rename(editor,op):
    keys={'op','template','old','new'}
    fields(op,keys,keys)
    tx=editor.tx
    oid=num(op['template'],1,2**63-1,integer=True)
    ids=editor.model['document']['masters']
    require(editor.model['document']['mode']=='layout' and ids.count(oid)==1 and
            tx.current(oid).kind==10017,'choose a layout template by ID')
    m=tx.current(oid).body
    new=string(op['new'],limit=64)
    require(m.string(1)==string(op['old']) and new==new.strip() and
            new.casefold() not in {tx.current(k).body.string(1).casefold() for k in ids},
            'wrong name or duplicate page template')
    tx.update(oid,m.put(1,new))

