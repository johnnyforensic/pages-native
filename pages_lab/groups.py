# SPDX-License-Identifier: MPL-2.0
"""Groups and visible layer order. Use local coordinates for descendants."""
from __future__ import annotations
from .graph import source_records,prototype
from .read import frame_of,draw_path
from .wire import Message,ref,field,scalar
from .util import fields,require,num,box_of
from .drawing import point

SEED='220-group.pages'

def proto():return source_records(SEED)[1732742]

def extent(boxes):
    x,y=(min(b[i] for b in boxes) for i in (0,1))
    return [x,y,max(b[0]+b[2] for b in boxes)-x,max(b[1]+b[3] for b in boxes)-y]

def matches(a,b):
    return len(a)==len(b) and all(abs(v-w)<.01 for v,w in zip(a,b))

def describe(objects):
    """Record ancestry and derive page bounds only across plain translations."""
    for oid,o in objects.items():
        if o.get('placement')!='grouped':continue
        cur=o
        chain=[]
        while cur.get('group_id') and len(chain)<64:
            n=cur['group_id']
            if n in chain or n==oid:break
            chain.append(n)
            cur=objects[n]
        if cur.get('group_id'):
            o['unresolved_group']=True
            continue
        o['group_path']=list(reversed(chain))
        if len(cur.get('pages',[]))!=1:continue
        o['containing_page']=cur['pages'][0]
        if not o.get('box') or any(objects[p].get('flags')!=3 or objects[p].get('angle')!=0 or
                 not objects[p].get('box') for p in chain):continue
        box=list(o['box'])
        for axis in (0,1):
            if not all(type(objects[p]['box'][axis]) in (int,float) for p in [oid,*chain]):break
            box[axis]+=sum(objects[p]['box'][axis] for p in chain)
        else:o['page_box']=box

def group_record(tx,oid,base,items):
    m=proto().body.put(1,base).replace(2,map(ref,items))
    return tx.add(3008,m,[base.rid(11),base.rid(10),*items],oid=oid,proto=proto())

def make(drawings,spec,owner=None,depth=1):
    """Compose a group inside a fixed page or an outer group."""
    from .read import doc_settings
    fields(spec,{'kind','items','page','box','alt','locked'},{'kind','items','box'})
    items=spec['items']
    require(depth<=8 and isinstance(items,list) and 2<=len(items)<=256,'use 2–256 objects per group and at most eight levels')
    tx=drawings.tx
    box=box_of(spec['box'],drawings.canvas)
    boxes=[]
    for item in items:
        require(isinstance(item,dict) and item.get('kind') not in
                ('chart','model3d','movie','audio','gallery','callout','bubble') and
                not set(item)&{'angle','page','title','caption','flip_horizontal','mask','locked'},
                'use ordinary unrotated shapes, text, unmasked pictures or groups in local coordinates')
        boxes.append(box_of(item.get('box'),box[2:]))
    require(matches(extent(boxes),[0,0,*box[2:]]),'the group box must exactly enclose its members')
    drawings.grouped_count=getattr(drawings,'grouped_count',0)+len(items)
    require(drawings.grouped_count<=1000,'too many group members')
    oid=tx.alloc()
    base,_=drawings.base(proto().body.sub(1),oid,box,spec,False,owner)
    if doc_settings(tx.d)['mode']=='layout':base=base.within((3,),lambda x:x.put(1,4))
    ids=[make(drawings,k,oid,depth+1) if k['kind']=='group' else drawings.item(k,owner=oid)
         for k in items]
    return group_record(tx,oid,base,ids)

def members(editor,obj,*,strict=False):
    """Reject cycles, missing children, shared or transformed geometry and locked descendants."""
    tx=editor.tx
    seen=set()
    def walk(q,depth):
        oid=q['id']
        require(depth<=16 and oid not in seen and len(seen)<=4096,'invalid group tree')
        seen.add(oid)
        r=tx.current(oid)
        require(len(r.payloads)==1 and r.kind in (2011,3005,3008) and
                q['kind'] in ('shape','textbox','image','group') and not q.get('mask_id') and 'thread_id' not in q,
                'choose ordinary shapes, text, pictures and plain groups')
        draw=r.body.sub(*draw_path(r.kind))
        g=draw.sub(1)
        require(g.get(3)==3 and scalar(g.get(4))==0 and not draw.get(5) and
                not q.get('title') and not q.get('caption') and
                draw.sub(3).get(1) in ((4,5) if r.kind==3008 else (5,)),
                'transformed, captioned, locked or wrapped member')
        if strict:require(not q.get('description') or depth or r.kind!=3008,'preserve group descriptions in Pages')
        if r.kind!=3008:return
        kids=q.get('children',[])
        require(2<=len(kids)<=256 and r.body.refs(2)==kids and
                r.infos[0].packed(5)==[draw.rid(11),draw.rid(10),*kids],'unsupported group references')
        boxes=[]
        for k in kids:
            child=editor.model['objects'].get(k,{})
            require(child.get('group_id')==oid and child.get('placement')=='grouped' and
                    not child.get('unresolved_group') and not child['anchors'] and not child['pages'],
                    'missing or ambiguous child')
            walk(child,depth+1)
            rec=tx.current(k)
            boxes.append(frame_of(rec.body.sub(*draw_path(rec.kind))))
        require(matches(extent(boxes),[0,0,*frame_of(draw)[2:]]),'children outside the group')
    walk(obj,0)
    return seen

def child(editor,obj):
    """Only edit text or paint within unambiguous, editable, page-fixed groups."""
    require(obj.get('group_path') and obj.get('containing_page') and obj.get('page_box'),
            'check where the group is placed')
    top=editor.model['objects'][obj['group_path'][0]]
    require(top['placement']=='fixed' and not top.get('parent') and obj['id'] in members(editor,top),
            'nested object unavailable')

def resize(editor,obj,source,target):
    """Recompute local frames and native path coordinates recursively."""
    from .object_edit import shape_frame
    tx=editor.tx
    members(editor,obj)
    def scale(oid,before,after):
        r=tx.current(oid)
        x,y,w,h=after
        if r.kind==2011:
            shape_frame(tx,r,before,after)
            return
        require(r.kind==3008,'resize picture groups in Pages')
        for k in r.body.refs(2):
            rec=tx.current(k)
            raw=frame_of(rec.body.sub(*draw_path(rec.kind)))
            result=[v*after[2+j%2]/before[2+j%2] for j,v in enumerate(raw)]
            require(min(result[2:])>.05,'group member too small')
            scale(k,raw,result)
        tx.update(oid,r.body.within((1,1),lambda g:g.put(1,point(x,y)).put(2,point(w,h))))
    scale(obj['id'],source,target)

def layer_arrays(editor,page):
    """Resolve both layer indexes. Don't reorder unknown entries or discard template tags."""
    tx=editor.tx
    page=num(page,1,100000,integer=True)
    ids=editor.model['fixed_pages'].get(page,[])
    p,o=(tx.current(tx.d.body(1).rid(n)) for n in (3,20))
    require(ids and p.kind==10010 and o.kind==10015 and len(p.payloads)==len(o.payloads)==1 and
            len(ids)==len(set(ids)),'missing or ambiguous page')
    rows=list(map(Message,p.body.all(1)))
    j,=[i for i,b in enumerate(rows) if b.get(1)==page-1]
    require(rows[j].all(4)==[field(1,ref(k)) for k in ids] and not p.body.get(2),
            'layer order changed or page template associations are active')
    order=o.body.refs(1)
    require(len(order)==len(set(order)) and o.body.all(1)==list(map(ref,order)) and
            [i for i in order if i in ids]==ids and p.infos[0].packed(5)==
            [Message(k).rid(1) for row in rows for k in row.all(4)] and o.infos[0].packed(5)==order,
            'inconsistent layer records or unsupported references')
    def publish(after):
        require(after!=ids and len(after)==len(set(after)),'unchanged or duplicated layer')
        rows[j]=rows[j].replace(4,(field(1,ref(i)) for i in after))
        if set(after)==set(ids):
            it=iter(after)
            order2=[next(it) if i in ids else i for i in order]
        else:
            start=order.index(ids[0])
            require(order[start:start+len(ids)]==ids,'discontinuous page layers')
            order2=order[:start]+after+order[start+len(ids):]
        tx.update(p.oid,p.body.replace(1,rows),refs=[Message(k).rid(1) for row in rows for k in row.all(4)])
        tx.update(o.oid,o.body.replace(1,map(ref,order2)),refs=order2)
    return ids,publish

def check_ids(v):
    require(isinstance(v,list) and all(type(i)is int and i>0 for i in v) and
            len(v)==len(set(v)),'provide unique object IDs')
    return v

def relocate(tx,oid,delta,parent=None):
    r=tx.current(oid)
    path=draw_path(r.kind)
    draw=r.body.sub(*path)
    x,y=frame_of(draw)[:2]
    draw=draw.within((1,),lambda g:g.put(1,point(x+delta[0],y+delta[1])))
    draw=draw.replace(2,[ref(parent)] if parent else [])
    tx.update(oid,r.body.within(path,lambda _:draw))

def group(editor,op):
    fields(op,{'op','page','objects'},{'op','page','objects'})
    tx=editor.tx
    require(editor.model['document']['mode']=='layout','group in page-layout mode or use native Arrange')
    ids,publish=layer_arrays(editor,op['page'])
    items=check_ids(op['objects'])
    require(2<=len(items)<=256 and items[0] in ids,'choose adjacent, unlocked page layers')
    i=ids.index(items[0])
    require(ids[i:i+len(items)]==items,'supply adjacent layer IDs from back to front')
    boxes=[]
    for k in items:
        o=editor.drawable(k,('group','shape','textbox','image'),fixed=True)
        members(editor,o)
        boxes.append(o['box'])
    box=box_of(extent(boxes),editor.model['document']['size'])
    oid=tx.alloc()
    base=proto().body.sub(1).within((1,),lambda g:g.put(1,point(*box[:2])).put(2,point(*box[2:])))
    for n in (10,11):base=base.put(n,ref(tx.add(3097,Message())))
    group_record(tx,oid,base,items)
    for k in items:relocate(tx,k,[-box[0],-box[1]],oid)
    selection(tx,items,[oid])
    publish(ids[:i]+[oid]+ids[i+len(items):])

def selection(tx,old,new):
    """Handle the two native selection caches only for a plain page-object selection."""
    root=tx.d.body(1).sub(15).rid(5)
    if not root:return
    part=tx.parts[root]
    require(part.string(2)=='ViewState','unknown view state')
    edges=[Message(k) for k in part.all(6)]
    if not any(e.get(2) in old for e in edges):return
    selected=[e.get(2) for e in edges]
    require(len(selected)==len(set(selected)) and
            all(bytes(e)==ref(1)+field(2,e.get(2))+field(3,1) for e in edges),
            'unmodeled view edges')
    viewed=tx.d.components[tx.d.location[root]]
    updated=[]
    for kind,n in ((3061,2),(10132,7)):
        rows=[r for r in viewed if r.kind==kind and r.body.get(n)]
        require(len(rows)==1,'ambiguous view selection')
        r=rows[0]
        ids=r.body.refs(n)
        require(len(r.payloads)==1 and len(ids)==len(selected) and set(ids)==set(selected)
                and r.body.all(n)==list(map(ref,ids)) and not r.infos[0].packed(5)
                and not r.infos[0].packed(6),'unexpected selected object references')
        seq=list(dict.fromkeys(k for i in ids for k in (new if i in old else [i])))
        require(not updated or seq==updated,'view selection mismatch')
        updated=seq
        tx.update(r.oid,r.body.replace(n,map(ref,seq)))
    tx.parts[root]=part.replace(6,[ref(1)+field(2,q)+field(3,1) for q in sorted(updated,reverse=True)])

def discard_container(tx,oid):
    """Consume only the known empty wrapper and its two inert title/caption markers."""
    r=tx.current(oid)
    draw=r.body.sub(1)
    require({f.n for f in r.body.fields}=={1,2} and
            {f.n for f in draw.fields}=={1,3,5,7,10,11,12,13} and
            {f.n for f in draw.sub(1).fields}=={1,2,3,4} and
            all(len(draw.all(n))==1 for n in (1,3,5,7,10,11,12,13)) and
            bytes(draw.sub(3))==bytes(proto().body.sub(1,3)) and
            not any(draw.get(n) for n in (5,7,12,13)) and not r.infos[0].packed(6) and
            bytes(proto().infos[0].replace(3,[]).replace(5,[]))==
            bytes(r.infos[0].replace(3,[]).replace(5,[])),'unmodeled group metadata')
    discard={oid,draw.rid(10),draw.rid(11)}
    require(len(discard)==3,'shared title or caption')
    for q in discard:
        obj=tx.d.objects[q]
        require(tx.d.location[q]==tx.document and (q==oid or
                (obj.kind==3097 and obj.payloads==(b'',) and
                 bytes(obj.header)==bytes(prototype(3097).changed(obj.body,q).header))),
                'unknown group helper')
    roots={tx.d.body(1).rid(3),tx.d.body(1).rid(20)}
    for r in tx.d.objects.values():
        for info in r.infos:
            links=discard.intersection(info.packed(5))
            if not links:continue
            require((r.oid in roots and links=={oid}) or (r.oid==oid and links==discard-{oid}),
                    'external reference to group')
    require(not any(Message(k).get(2) in discard for c in tx.parts.values() for k in c.all(6)),
            'external dependency on group')
    part=tx.parts[1]
    kept=[]
    seen=set()
    for k in part.all(11):
        row=Message(k)
        q=row.get(1)
        if q not in discard:
            kept.append(k)
            continue
        require(q not in seen and [f.n for f in row.fields]==[1,2] and
                [f.n for f in row.sub(2).fields]==[1,2],'unsupported group UUID metadata')
        seen.add(q)
    require(seen==discard,'unregistered group IDs')
    tx.parts[1]=part.replace(11,kept)
    tx.consumed.update(discard)

def ungroup(editor,op):
    required={'op','page','object','children'}
    fields(op,required,required)
    require(editor.model['document']['mode']=='layout','ungroup in page-layout mode or use Pages')
    ids,publish=layer_arrays(editor,op['page'])
    oid=op['object']
    obj=editor.drawable(oid,('group',),fixed=True)
    require(oid in ids and check_ids(op['children'])==obj['children'],'check the group and ordered children')
    members(editor,obj,strict=True)
    selection(editor.tx,[oid],obj['children'])
    discard_container(editor.tx,oid)
    i=ids.index(oid)
    for k in obj['children']:relocate(editor.tx,k,obj['box'][:2])
    publish(ids[:i]+obj['children']+ids[i+1:])

def arrange(editor,op):
    """Align a fixed selection or space its centers between explicitly ordered endpoints."""
    from .util import enum
    from .object_edit import recent
    recent(editor.tx)
    keys={'op','page','objects','from','method'}
    fields(op,keys,keys)
    ids=check_ids(op['objects'])
    require(1<=len(ids)<=1000 and isinstance(op['from'],list) and len(ids)==len(op['from']),
            'match each object ID with a current [x,y,w,h] frame')
    page=num(op['page'],1,100000,integer=True)
    canvas=editor.model['document']['size']
    coords=[]
    for oid,source in zip(ids,op['from']):
        obj=editor.drawable(oid,('shape','textbox','image','group'),fixed=True)
        require(obj['pages']==[page] and obj.get('flags')==3 and obj.get('angle')==0 and
                not any(k in obj for k in ('title','caption','mask_id')),
                'use untransformed items on the same page')
        if obj['kind']=='group':members(editor,obj)
        r=editor.tx.current(oid)
        draw=r.body.sub(*draw_path(r.kind))
        box=frame_of(draw)
        require(matches(box_of(source,canvas),box) and draw.sub(1).get(3)==3 and
                scalar(draw.sub(1).get(4))==0,'object frame has changed')
        coords.append(box)
    modes={'left':(0,0),'center':(0,.5),'right':(0,1),'top':(1,0),'middle':(1,.5),'bottom':(1,1)}
    move=enum(op['method'],(*modes,'horizontal','vertical','line'))
    targets=[list(v[:2]) for v in coords]
    if move in modes:
        if len(ids)==1:
            require(editor.model['document']['mode']=='layout','single-item alignment requires page layout')
            rect=[0,0,*canvas]
        else:rect=extent(coords)
        axis,f=modes[move]
        for v,pt in zip(coords,targets):pt[axis]=rect[axis]+f*(rect[axis+2]-v[axis+2])
    else:
        require(len(ids)>=3,'space at least three objects')
        for axis in ((0,1) if move=='line' else (int(move=='vertical'),)):
            centers=[v[axis]+v[axis+2]/2 for v in coords]
            if move!='line':
                require(centers==sorted(centers) and centers[-1]>centers[0],
                        'supply objects in order of increasing center coordinate')
            for j in range(1,len(ids)-1):
                targets[j][axis]=(centers[0]+j*(centers[-1]-centers[0])/(len(ids)-1)
                                  -coords[j][axis+2]/2)
    changed=False
    for oid,u,v in zip(ids,coords,targets):
        if matches(u[:2],v):continue
        editor.move({'op':'move','object':oid,'from':u[:2],'to':v})
        changed=True
    require(changed,'selection already arranged')

def layers(editor,op):
    required={'op','page','from','to'}
    fields(op,required,required)
    ids,publish=layer_arrays(editor,op['page'])
    require(check_ids(op['from'])==ids and sorted(check_ids(op['to']))==sorted(ids),'expected a full page permutation')
    for k in ids:
        editor.drawable(k,('shape','textbox','image','group','chart','model3d','audio','movie','gallery'),fixed=True)
    publish(op['to'])

