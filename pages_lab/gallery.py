# SPDX-License-Identifier: MPL-2.0
"""Pages image galleries, native slides, independent descriptions and caption modes."""
from __future__ import annotations
from io import BytesIO
from .util import fields,require,string,enum,num
from .wire import Message,ref,field,FormatError
from .story import put_story,shape_story
from .graph import control,packed,source_records
from .drawing import point

SEED='206-gallery-two-descriptions.pages'
MODES=('hidden','each','shared')

def labels(g):
    return [g['shared_id']]+[i['caption_id'] for i in g['slides']]

def visible(g):
    if g['mode']=='shared':return g['shared_id']
    if g['mode']=='each' and g['slides']:return g['slides'][0]['caption_id']

def describe(d,m):
    group=m.sub(200)
    mode=group.get(2)
    result=dict(mode=MODES[mode] if mode in range(3) else 'unknown',shared_id=group.rid(3),slides=[])
    for i in group.refs(1):
        row=d.body(i,623)
        assets={k:row.rid(n) for k,n in [('image',3),('thumbnail',4)] if row.rid(n)}
        result['slides'].append(dict(id=i,assets=assets,caption_id=row.rid(8),description=row.string(9)))
    result['pdf_caption_id']=visible(result)
    return result

def supported(d,obj):
    g=obj.get('gallery')
    if not g or g['mode']=='unknown' or not g['slides']:return False
    sids=labels(g)
    ids=[s['id'] for s in g['slides']]
    if not (len(set(sids))==len(sids) and len(set(ids))==len(ids)
            and all(s in d.objects and d.objects[s].kind==2001 for s in sids)):return False
    if g['slides'][0]['assets']!=obj['assets']:return False
    r=d.objects[obj['id']]
    if not (len(r.payloads)==1 and all(f.n in (1,2,3) for f in r.body.sub(200).fields)
            and set(r.infos[0].packed(6))==set(obj['assets'].values())):return False
    ext=[v for v in map(Message,r.infos[0].all(4)) if v.sub(1).packed(1)==[200]]
    if len(ext)!=1 or ext[0].packed(4)!=ids+[g['shared_id']]:return False
    for slide in g['slides']:
        item=d.objects[slide['id']]
        if (not all(v.n in (3,4,8,9) for v in item.body.fields) or len(item.payloads)!=1
                or slide['caption_id'] not in item.infos[0].packed(5)
                or set(slide['assets'].values())!=set(item.infos[0].packed(6))
                or 'image' not in slide['assets']):return False
    return True

def descriptor(proto,ids,shared):
    """The archive descriptor also stores the order and shared caption reference."""
    info=proto.infos[0]
    ext=[]
    replaced=0
    for row in map(Message,info.all(4)):
        if row.sub(1).packed(1)==[200]:
            row=packed(row,4,[*ids,shared])
            replaced+=1
        ext.append(row)
    require(replaced==1,'missing gallery descriptor')
    return proto.changed(proto.body,info=info.replace(4,ext))

def thumb(assets,im):
    from PIL import Image
    from .media import embed
    with Image.open(BytesIO(im.blob)) as img:
        scale=min(1,256/max(im.size))
        size=tuple(max(1,round(d*scale)) for d in im.size)
        image=img.convert('RGBA' if 'A' in img.getbands() or 'transparency' in img.info else 'RGB')
        out=BytesIO()
        image.resize(size,Image.Resampling.LANCZOS).save(out,format='PNG')
        return embed(assets,out.getvalue(),'Slide-small','png')

def caption(drawings,value):
    from .masters import placeholder
    m=shape_story(drawings.styles,[string(value,limit=2048) if value is not None else 'Caption'],'Object Caption')
    m=m.put(24,source_records(SEED)[1732757].body.sub(24))
    if value is None:m=placeholder(drawings.tx,m)
    return put_story(drawings.tx,m)

def make(drawings,spec,box,*,inline=False):
    opts={'kind','items','captions','shared','title'}
    fields(spec,opts|({'width','height','style'} if inline else {'page','box'}),{'items','kind'})
    items=spec['items']
    require(isinstance(items,list) and 1<=len(items)<=24,'use 1–24 local gallery images')
    mode=enum(spec.get('captions','each'),MODES)
    require(mode!='shared' or 'shared' in spec,'provide the shared gallery caption')
    require(min(box[2:])>=48,'leave room for gallery controls')
    x,y,w,h=box
    if not inline:
        if 'title' in spec:require(y>=32,'leave space above the gallery title')
        if mode!='hidden':require(y+h+32<=drawings.canvas[1],'leave space below for the caption')
    tx=drawings.tx
    proto=source_records(SEED)[1732754]
    with control(SEED) as donor:tx.object_container(donor)
    style=source_records(SEED)[1732774]
    sid=tx.add(3016,style.body,component=61,proto=style)
    tx.gallery_links.append(sid)
    oid=tx.alloc()
    base,refs=drawings.base(proto.body.sub(1),oid,box,spec,inline)
    shared=caption(drawings,spec.get('shared'))
    row=source_records(SEED)[1732801]
    ids=[]
    cache={}
    first=None
    for item in items:
        fields(item,{'asset','alt','caption'},{'asset'})
        require(mode!='each' or 'caption' in item,'provide each gallery caption')
        label=caption(drawings,item.get('caption'))
        aid,im=drawings.assets.get(item['asset'])
        if aid not in cache:
            require(max(im.size)>256,'use gallery art larger than a thumbnail')
            cache[aid]=thumb(drawings.assets,im)
            # Unique, neutral labels distinguish slides without copying local filenames.
            records=[]
            for r in map(Message,tx.new_data):
                if r.get(1)==aid:
                    filename=f'Slide{aid}.{im.extension}'
                    name=f'Slide{aid}-{aid}.{im.extension}'
                    if r.string(4)!=name:
                        require('Data/'+name not in tx.d.source and 'Data/'+name not in tx.extra,
                                'duplicate slide name')
                        tx.extra['Data/'+name]=tx.extra.pop('Data/'+r.string(4))
                        r=r.put(3,filename).put(4,name)
                records.append(bytes(r))
            tx.new_data=records
        tid=cache[aid]
        require(aid!=tid,'thumbnail must be independent')
        if first is None:first=(aid,tid,im.size)
        m=Message().put(3,ref(aid)).put(4,ref(tid)).put(8,ref(label))
        if 'alt' in item:m=m.put(9,string(item['alt'],limit=2048))
        ids.append(tx.add(623,m,[label],data=[aid,tid],proto=row))
    holder=Message().replace(1,map(ref,ids)).put(2,MODES.index(mode)).put(3,ref(shared))
    aid,tid,size=first
    m=(proto.body.put(1,base).put(3,ref(sid)).put(4,point(*size)).put(9,point(*size))
       .put(11,ref(aid)).put(12,ref(tid)).put(200,holder))
    return tx.add(3005,m,[*refs,*ids,shared,sid],data=[aid,tid],oid=oid,proto=descriptor(proto,ids,shared))

def owners(tx,oid,prior,next_ids):
    """Transfer the cached front slide's extra resource ownership, preserving other owners."""
    main=tx.parts[1]
    entries=[]
    seen=set()
    for raw in main.all(7):
        m=Message(raw)
        aid=m.get(1)
        if aid in prior|next_ids:
            require(aid not in seen,'duplicate gallery resource owner')
            seen.add(aid)
            owners=[x for x in m.all(2) if Message(x).get(1)==oid]
            exact=ref(oid)+field(2,1)
            require(owners==([exact] if aid in prior else []),'gallery resource owner mismatch')
            if aid in prior-next_ids:m=m.replace(2,[x for x in m.all(2) if x!=exact])
            if aid in next_ids-prior:m=m.replace(2,[*m.all(2),exact])
            require(m.all(2),'orphaned image')
        entries.append(m)
    require(seen==prior|next_ids,'missing gallery asset owner')
    tx.parts[1]=main.replace(7,entries)

def unique(editor,oid):
    from .object_edit import recent
    recent(editor.tx)
    obj=editor.drawable(oid,('gallery',))
    require(supported(editor.d,obj) and editor.d.location[oid]==editor.tx.document,'unknown gallery variant')
    return obj

def alt(editor,op):
    keys={'op','object','item','old','new'}
    fields(op,keys,keys)
    obj=unique(editor,op['object'])
    uid=num(op['item'],1,2**63-1,integer=True)
    require(uid in [s['id'] for s in obj['gallery']['slides']]
            and [v.oid for v in editor.d.objects.values() if any(uid in info.packed(5) for info in v.infos)]==[op['object']],
            'choose one unshared gallery item')
    m=editor.tx.current(uid).body
    new=string(op['new'],limit=2048)
    require(m.string(9)==op['old'] and op['old']!=new,'description changed or unchanged input')
    editor.tx.update(uid,m.put(9,new))

def change(editor,op):
    from .resources import inspect
    keys={'op','object','from','to'}
    fields(op,keys,keys)
    options={'order','captions'}
    before=fields(op['from'],options)
    after=fields(op['to'],options)
    require(before and before.keys()==after.keys() and before!=after,'change matched gallery keys')
    oid=op['object']
    unique(editor,oid)
    tx=editor.tx
    r=tx.current(oid)
    m=r.body
    group=m.sub(200)
    old=group.refs(1)
    shared=group.rid(3)
    if 'captions' in before:
        require(MODES[group.get(2)]==before['captions'],'wrong caption mode')
        group=group.put(2,MODES.index(enum(after['captions'],MODES)))
    if 'order' in before:
        ids=after['order']
        require(before['order']==old and isinstance(ids,list) and all(type(i)==int for i in ids)
                and sorted(ids)==sorted(old),'use the current IDs and a complete permutation')
        if old[0]!=ids[0]:
            first=tx.current(ids[0]).body
            aid,tid=first.rid(3),first.rid(4)
            require(tid and m.rid(12) and {x.n for x in m.fields}=={1,3,4,9,11,12,200},
                    'front-slide changes need a simple gallery with thumbnails')
            media=editor.model['media'][aid]
            size=inspect(tx.d.read(media['member'])).size
            owners(tx,oid,{m.rid(11),m.rid(12)},{aid,tid})
            m=m.put(11,ref(aid)).put(12,ref(tid)).put(4,point(*size)).put(9,point(*size))
        group=group.replace(1,map(ref,ids))
        targets=r.infos[0].packed(5)
        expected=[m.sub(1).rid(11),m.sub(1).rid(10),*old,shared,m.rid(3)]
        require(targets==expected,'gallery has additional references')
        updated=descriptor(r,ids,shared)
        tx.changed[oid]=updated
        tx.update(oid,m.put(200,group),refs=[*targets[:2],*ids,shared,m.rid(3)],data=[m.rid(11),m.rid(12)])
    else:tx.update(oid,m.put(200,group))

