# SPDX-License-Identifier: MPL-2.0
"""Section layout objects. Native variant 10143 owns drawings separately from page layers."""
from collections import defaultdict

from .wire import Message,ref
from .util import require,fields,num,pair_of
from .running import owners


def describe(d,settings,parts,objects):
    """Link a section object only when its exact slot, strong owner and placement agree."""
    occurrences=defaultdict(list)
    for part in parts:
        for num_key,slot in part['variants'].items():
            rec=d.objects[slot['id']]
            values=rec.body.all(3)
            if not values:continue
            slot['layout_objects']=[]
            for raw in values:
                try:
                    i=Message(raw).get(1)
                    require(type(i) is int and raw==ref(i) and i in objects and
                            i in rec.infos[0].packed(5),'unrecognized layout reference')
                except (ValueError,TypeError,IndexError):
                    slot['unmodeled_layout']=True
                    continue
                slot['layout_objects'].append(i)
                occurrences[i].append((slot,part['id'],int(num_key)))
    if not occurrences:return
    by=defaultdict(set)
    for r in d.objects.values():
        for info in r.infos:
            for k in info.packed(5):
                if k in occurrences:by[k].add(r.oid)
    scopes=owners(parts)
    for i,rows in occurrences.items():
        obj=objects[i]
        slot,part,variant=rows[0]
        if (len(rows)!=1 or by[i]!={slot['id']} or obj['placement']!='unassigned' or
                obj.get('parent') or obj.get('thread_id') or settings['mode']!='flow'):
            for slot,_,_ in rows:slot['unmodeled_layout']=True
            continue
        obj.update(placement='section',section_id=part,variant=variant,layout_id=slot['id'],
                   section_scope=scopes.get(part,[]))


def make(drawings,section,spec):
    """Construct native section decorations that never enter the fixed page layer."""
    if 'section_art' not in section:return []
    items=section['section_art']
    require(isinstance(items,list) and 1<=len(items)<=32,'provide 1–32 section drawings')
    require(not spec.get('facing_pages') and 'hide_first' not in section and not spec.get('vertical'),
            'use an ordinary horizontal section without special page variants')
    result=[]
    for item in items:
        require(isinstance(item,dict) and item.get('kind') in ('line','textbox','rectangle','ellipse','image')
                and not set(item)&{'page','wrap','locked','angle','flip_horizontal','title','caption','blocks',
                    'mask','adjustments','endpoints','parameters','contours'},
                'use simple unrotated section text, lines, shapes or images without captions')
        result.append(drawings.item(item))
    return result


def change(editor,op):
    """Move a single independent drawing with an explicit full inherited section scope."""
    from .drawing import point
    from .read import draw_path,frame_of
    from .object_edit import recent
    from .line_style import edge_check
    tx=editor.tx
    recent(tx)
    keys={'op','object','section','scope','from','to'}
    fields(op,keys,keys)
    i=num(op['object'],1,2**63-1,integer=True)
    part=num(op['section'],1,2**63-1,integer=True)
    m=editor.model
    doc=m['document']
    obj=m['objects'].get(i)
    require(obj and obj['placement']=='section' and obj['kind'] in ('shape','textbox','image') and
            obj['section_id']==part and obj['variant']==25 and obj['section_scope'] and
            isinstance(op['scope'],list) and all(type(x) is int for x in op['scope']) and
            obj['section_scope']==op['scope'] and not obj.get('locked') and not obj.get('mask_id') and
            obj.get('flags')==3 and obj.get('angle')==0 and obj.get('wrap')=='none' and
            not doc['facing_pages'] and not doc['vertical'] and i not in m['layer_order'],
            'choose an ordinary unlocked section drawing and specify its entire scope')
    for section in m['sections']:
        if section['id'] not in obj['section_scope']:continue
        require(section['settings']['18']==0 and not section['pagination']['hide_first'] and
                not section['pagination']['different_sides'] and
                all(not v.get('unmodeled_layout') for v in section['variants'].values()),
                'check special first, side or unknown variants in Pages')
    r=tx.current(i)
    require(len(r.payloads)==1,'unknown section drawing extension')
    path=draw_path(r.kind)
    draw=r.body.sub(*path)
    box=frame_of(draw)
    w,h=doc['size']
    old=pair_of(op['from'],w,h)
    target=pair_of(op['to'],w,h)
    require(box and all(abs(x-y)<.001 for x,y in zip(old,box[:2])) and
            any(abs(x-y)>.001 for x,y in zip(target,box[:2])) and
            min(box[2:])>=0 and max(box[2:])>0 and
            target[0]+box[2]<=w+.001 and target[1]+box[3]<=h+.001,
            'unexpected old origin or invalid new section frame')
    if obj.get('geometry_kind')=='line':
        require('line_style' in obj,'inspect unknown line styles in Pages')
        edge_check(target+box[2:],doc['size'],obj['line_style'])
    tx.update(i,r.body.within((*path,1),lambda g:g.put(1,point(*target))))


def verify(d,m,created,warnings):
    for part in m['sections']:
        for slot in part['variants'].values():
            if slot.get('unmodeled_layout'):warnings.append('unresolved section layout '+str(slot['id']))
            if not created or 'layout_objects' not in slot:continue
            ids=slot['layout_objects']
            expected=slot['header']+slot['footer']+ids
            rec=d.objects[slot['id']]
            require(ids and len(set(expected))==len(expected) and 'unmodeled_layout' not in slot and
                    rec.infos[0].packed(5)==expected and
                    all(m['objects'][i]['section_scope']==[part['id']] and
                        m['objects'][i]['variant']==25 and i not in m['layer_order'] for i in ids),
                    'section drawings need a single independent owner')


def verify_frames(model,pages,sequence):
    """Check the expected words inside each section text frame on every active sheet."""
    from .proof import compact_text,in_region,display_text
    require(sequence is not None,'supply the physical start pages of sections with repeated artwork')
    sections=model['sections']
    checked=[]
    expected=[]
    for oid,obj in model['objects'].items():
        if obj['placement']!='section' or not obj.get('storage_id'):continue
        st=model['stories'][obj['storage_id']]
        text=compact_text(display_text(model,st))
        if not text:continue
        require(obj['variant']==25 and obj['section_scope'] and obj.get('box') and
                obj.get('angle',0)==0 and not model['document']['facing_pages'] and
                all(s['settings']['18']==0 and not s['pagination']['hide_first'] and
                    not s['pagination']['different_sides'] for s in sections if s['id'] in obj['section_scope']),
                'inspect the position and variants of this section artwork in Pages')
        expected.append(oid)
        for i,state in sequence.items():
            if sections[state['owner']]['id']!=obj['section_id']:continue
            actual=compact_text(in_region(pages[i-1],obj['box']))
            require(actual==text,f'section frame {oid} differs on page {i}')
            checked.append(dict(object=oid,page=i))
    require(checked and set(expected)=={r['object'] for r in checked},'no section text or missing owner pages')
    return checked

