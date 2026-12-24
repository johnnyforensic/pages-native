# SPDX-License-Identifier: MPL-2.0
"""Use a real Pages-rendered pose. A USDZ, rotation, outline and PNG travel together."""
from __future__ import annotations
import math
from hashlib import sha256
from pathlib import Path,PurePosixPath
from zipfile import ZipFile,ZIP_STORED,BadZipFile
from io import BytesIO
from .wire import Message,ref,scalar,FormatError
from .util import require,num,fields,string,box_of
from .archive import Document
from .resources import inspect,checksum
from .snapshot import fingerprint
from .graph import source_records,packed
from .drawing import point

SEED='214-model.pages'

def angles(m):
    return [round(math.degrees(scalar(m.sub(3).get(n))),5) for n in (2,1,3)]

def bounds(m):
    from .read import pair
    return [*pair(m.sub(4,1)),*pair(m.sub(4,2))]

def frame(g,crop):
    x,y,w,h=g
    u,v,a,b=crop
    return [x+w*u,y+h*v,w*a,h*b]

def describe(m,box):
    model=m.sub(200)
    crop=bounds(model)
    return dict(kind='model3d',style_id=m.rid(19),assets=dict(model=model.rid(1),render=m.rid(15)),
                box=frame(box,crop),render_box=box,model=dict(rotation=angles(model),crop=crop,
                outline_sha256=sha256(model.get(7,b'')).hexdigest(),outline_segments=len(model.sub(7).all(1)),
                flags=[model.get(2),model.get(6)]))

def eligible(r):
    q=r.body.sub(200)
    if (len(r.payloads)!=1 or {f.n for f in r.body.fields}!={1,15,19,20,21,200} or
            {f.n for f in q.fields}!={1,2,3,4,6,7} or q.get(2)!=0 or q.get(6)!=0 or
            not 1<=len(q.sub(7).all(1))<=20000):return False
    if set(r.infos[0].packed(6))!={q.rid(1),r.body.rid(15)}:return False
    desc=[k for k in map(Message,r.infos[0].all(4)) if k.sub(1).packed(1)==[200]]
    return len(desc)==1 and desc[0].packed(5)==[q.rid(1)]

def validate_usdz(blob):
    """Read the archive directory only. Never resolve a model's references or extract paths."""
    require(len(blob)<=64*1024**2 and blob[:4]==b'PK\x03\x04','use a local USDZ package up to 64 MiB')
    try:
        with ZipFile(BytesIO(blob)) as z:
            parts=z.infolist()
            require(1<=len(parts)<=1024 and parts[0].header_offset==0 and
                    Path(parts[0].filename).suffix.lower() in ('.usd','.usdc','.usda'),
                    'missing USD root layer')
            paths=set()
            for f in parts:
                p=PurePosixPath(f.filename)
                require(f.compress_type==ZIP_STORED and not (f.flag_bits&1) and
                        not p.is_absolute() and '\\' not in f.filename and '..' not in p.parts and
                        ':' not in f.filename and str(p)==f.filename and str(p).casefold() not in paths and
                        ((f.external_attr>>16)&0o170000) in (0,0o100000),'unsupported USDZ member')
                paths.add(str(p).casefold())
                i=f.header_offset
                n=int.from_bytes(blob[i+26:i+28],'little')
                k=int.from_bytes(blob[i+28:i+30],'little')
                require((i+30+n+k)%64==0,'unaligned USD data')
            require(z.testzip() is None,'invalid USDZ payload')
    except (BadZipFile,UnicodeError,RuntimeError) as exc:
        raise FormatError('invalid USDZ resource') from exc

def bytes_for(d,aid,ext):
    row,=[m for m in map(Message,d.body(2).all(4)) if m.get(1)==aid]
    require({f.n for f in row.fields}=={1,2,3,4,18} and row.string(4,'').lower().endswith(ext),
            'unsupported model resource')
    data=d.read('Data/'+row.string(4))
    require(len(data)==row.get(18) and checksum(data)==row.get(2),'damaged model resource')
    return data

def donor(tx,bindings,spec):
    keys={'asset','object','sha256','rotation'}
    fields(spec,keys,keys)
    key=string(spec['asset'],limit=64)
    oid=num(spec['object'],1,2**63-1,integer=True)
    require(key in bindings,'bind a Pages model donor with --asset')
    path=Path(bindings[key])
    require(path.suffix.lower()=='.pages','insert the model into a disposable Pages document first')
    before=fingerprint(path)
    with Document(path) as d:
        raw=d.body(oid,3007)
        require(eligible(d.objects[oid]),'use a supported static model from Pages')
        scene=raw.sub(200)
        data=bytes_for(d,scene.rid(1),'.usdz')
        require(sha256(data).hexdigest()==spec['sha256'],'unexpected 3D source')
        validate_usdz(data)
        preview=bytes_for(d,raw.rid(15),'.png')
        picture=inspect(preview)
        require(picture.size==(4096,4096),'use a native 4096-square model rendering')
        guard_rotation(scene,spec['rotation'])
        area=bounds(scene)
        require(0<=min(area) and max(area[0]+area[2],area[1]+area[3])<=1.001 and
                min(area[2:])>.0001,'unexpected normalized model crop')
        # Keep the original shape and its cached outline in the same pose.
        check_outline(scene)
    require(before==fingerprint(path),'model donor changed')
    tx.used_assets.add(key)
    return scene,data,preview

def check_outline(scene):
    for cmd in map(Message,scene.sub(7).all(1)):
        require({f.n for f in cmd.fields}<={1,2} and
                len(cmd.all(2))=={1:1,2:1,3:2,4:3,5:0}.get(cmd.get(1)),'unsupported model path')
        for vec in map(Message,cmd.all(2)):
            for n in (1,2):num(scalar(vec.get(n)),-4096,8192)

def guard_rotation(scene,r):
    require(isinstance(r,list) and len(r)==3 and
            all(abs(got-num(want,-360,360))<.0002 for want,got in zip(r,angles(scene))),
            'expected the exact [x,y,z] model rotation in degrees')

def make(drawings,spec,box):
    from .media import embed
    fields(spec,{'kind','page','box','source','alt'},{'kind','box','source'})
    tx=drawings.tx
    pose,model,render=donor(tx,drawings.assets.bindings,spec['source'])
    drawings.assets.total+=len(model)+len(render)
    require(drawings.assets.total<=200*1024**2,'combined media input exceeds 200 MiB')
    x,y,w,h=box
    ox,oy,cw,ch=bounds(pose)
    dim=min(w/cw,h/ch)
    require(48<=dim<=4096,'model render size outside the supported range')
    square=(x+w/2-dim*(ox+cw/2),y+h/2-dim*(oy+ch/2),dim,dim)
    # Changing the pose changes the visible frame while retaining the square projection.
    aid=embed(drawings.assets,model,'Specimen','usdz')
    rid=embed(drawings.assets,render,'Specimen_usdz - thumbnail','png')
    oid=tx.alloc()
    proto=source_records(SEED)[1732754]
    m=proto.body
    base,refs=drawings.base(m.sub(1),oid,square,spec,False)
    style=m.rid(19)
    require(tx.current(style) and tx.current(style).body.sub(1).string(2)=='movie-0-movieStyle',
            'seed has no compatible scene style')
    info=proto.infos[0]
    tags=[packed(k,5,[aid]) if k.sub(1).packed(1)==[200] else k for k in map(Message,info.all(4))]
    proto=proto.changed(m,info=info.replace(4,tags))
    m=m.put(1,base).put(15,ref(rid)).put(200,pose.put(1,ref(aid)))
    return tx.add(3007,m,refs+[style],oid=oid,proto=proto,data=[aid,rid])

def resize(editor,r,op,*,move=False):
    """Use the silhouette's visible origin, not the origin of its transparent square."""
    from .read import frame_of
    from .util import pair_of
    old=r.body.sub(1)
    require(eligible(r) and old.sub(1).get(3)==3 and not scalar(old.sub(1).get(4)) and
            old.sub(3).get(1)==5,'use an untransformed model with no wrap')
    square=frame_of(old)
    require(square and abs(square[2]-square[3])<.01,'asymmetrical projection')
    area=bounds(r.body.sub(200))
    current=frame(square,area)
    canvas=editor.model['document']['size']
    parse=lambda arg:pair_of(arg,*canvas)+current[2:] if move else box_of(arg,canvas)
    source=parse(op['from'])
    target=parse(op['to'])
    require(all(abs(a-b)<.01 for a,b in zip(source,current,strict=True)) and
            any(abs(a-b)>.01 for a,b in zip(current,target,strict=True)),'model frame changed or no edit')
    x,y,w,h=box_of(list(target),canvas)
    u,v,cw,ch=area
    require(cw>.0001 and ch>.0001,'invalid model crop')
    dim=square[2] if move else w/cw
    require(48<=dim<=4096 and abs(h-dim*ch)<.01,'keep the model’s visible aspect ratio')
    editor.tx.update(op['object'],r.body.within((1,1),
                    lambda g:g.put(1,point(x-u*dim,y-v*dim)).put(2,point(dim,dim))))


def change(editor,op):
    from .media import update_data
    from .object_edit import recent
    recent(editor.tx)
    keys={'op','object','from','source'}
    fields(op,keys,keys)
    oid=op['object']
    obj=editor.drawable(oid,('model3d',),fixed=True)
    r=editor.tx.current(oid)
    require(eligible(r) and obj['flags']==3 and obj['angle']==0,'unsupported transformed model')
    old=r.body.sub(200)
    guard_rotation(old,op['from'])
    src,data,image=donor(editor.tx,editor.assets,op['source'])
    require(data==bytes_for(editor.d,old.rid(1),'.usdz'),'pose belongs to a different model')
    require(src.get(3)!=old.get(3),'unchanged orientation')
    from .read import frame_of
    box_of(frame(frame_of(r.body.sub(1)),bounds(src)),editor.model['document']['size'])
    update_data(editor,oid,r.body.rid(15),image,'png')
    out=old
    for k in (3,4,7):out=out.put(k,src.get(k))
    editor.tx.update(oid,r.body.put(200,out))

