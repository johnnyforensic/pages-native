# SPDX-License-Identifier: MPL-2.0
"""Narrow copy-on-write drawing changes. Other drawings may share the source style."""
from __future__ import annotations
from .drawing import point,read_path,encode_path
from .read import frame_of,draw_path,color
from .util import require,fields,box_of,num,paint,string
from .wire import Message,ref,scalar


def recent(tx):
    from .check import identity
    require(identity(tx.d)[0].get('fileFormatVersion','').startswith(('26.','27.')),
            'this operation needs a tested recent Pages format')


def solid(m,expected):
    current=color(m)
    require(current and current['space']=='rgb' and current['alpha']==1 and
            current.get('hex')==expected and
            {f.n for f in m.fields}<={1,3,4,5,6,12,13},
            'select an opaque RGB color and verify its exact #RRGGBB value')


def fill(editor,op):
    """Detach a shape's style, including when other objects share it."""
    keys={'op','object','from','to'}
    fields(op,keys|{'inside'},keys)
    tx=editor.tx
    recent(tx)
    oid=op['object']
    editor.drawable(oid,('shape','textbox'),fixed=True,grouped=True,inside=op.get('inside'))
    r=tx.current(oid)
    style_id=r.body.sub(1).rid(2)
    require(style_id in tx.d.objects,'change each fill at most once')
    base=tx.d.objects[style_id]
    style=base.body
    root=style.sub(1,1)
    require(base.kind==2025 and root.rid(5)==tx.sheet and root.string(2)
            and not root.get(3) and not root.get(4) and not base.infos[0].packed(6)
            and {f.n for f in style.sub(1,11,1).fields}=={1},
            'use a standalone named solid shape style')
    solid(style.sub(1,11,1,1),op['from'])
    require(op['from']!=string(op['to']).upper(),'fill unchanged')
    ident='pages-lab-shape-'+str(tx.high+1)
    sheet=tx.d.body(tx.sheet,401)
    require(not any(item.string(1)==ident for item in map(Message,sheet.all(2))),
            'duplicate shape style identifier')
    m=style.within((1,1),lambda x:x.put(2,ident))
    m=m.within((1,11,1),lambda x:x.put(1,paint(op['to'])))
    new=tx.add_style(2025,m,base.infos[0].packed(5),proto=base,identifier=ident)
    refs=r.infos[0].packed(5)
    require(refs.count(style_id)==1,'expected exactly one reference to the shape style')
    tx.update(oid,r.body.within((1,),lambda x:x.put(2,ref(new))),
              refs=[new if i==style_id else i for i in refs])


def alt(editor,op):
    keys={'op','object','old','new'}
    fields(op,keys|{'inside'},keys)
    tx=editor.tx
    recent(tx)
    oid=op['object']
    editor.drawable(oid,('shape','textbox','image','audio','movie','model3d','group'),grouped=True,inside=op.get('inside'))
    r=tx.current(oid)
    path=draw_path(r.kind)
    draw=r.body.sub(*path)
    value=string(op['new'],limit=2048)
    require(draw.string(8)==op['old'] and op['old']!=value,'description differs or is unchanged')
    tx.update(oid,r.body.within(path,lambda x:x.put(8,value)))


def frame(editor,op):
    """Resize plain page layers. Leave the source JPEG/PNG and intrinsic image path alone."""
    keys={'op','object','from','to'}
    fields(op,keys,keys)
    tx=editor.tx
    recent(tx)
    oid=op['object']
    obj=editor.drawable(oid,('shape','textbox','image','model3d','group'),fixed=True)
    r=tx.current(oid)
    if obj['kind']=='model3d':
        from .scene import resize
        return resize(editor,r,op)
    path=draw_path(r.kind)
    draw=r.body.sub(*path)
    current=frame_of(draw)
    old=box_of(op['from'],editor.model['document']['size'])
    target=box_of(op['to'],editor.model['document']['size'])
    require(current and old!=target and all(abs(a-b)<.01 for a,b in zip(old,current,strict=True))
            and not scalar(draw.sub(1).get(4)) and draw.sub(1).get(3)==3 and not obj.get('title')
            and not obj.get('caption') and (obj.get('wrap')=='none' or obj['kind']=='group'),
            'frame mismatch or transformed, wrapped or captioned object')
    if obj['kind']=='group':
        from .groups import resize
        return resize(editor,obj,current,target)
    shape_frame(tx,r,current,target,obj)


def shape_frame(tx,r,current,target,obj=None):
    oid=r.oid
    path=draw_path(r.kind)
    x,y,w,h=target
    m=r.body.within(path+(1,),lambda g:g.put(1,point(x,y)).put(2,point(w,h)))
    if r.kind==3005:
        require(not obj.get('mask_id') and set(obj.get('assets',{}))=={'image'}
                and all(abs(a-b)<.01 for a,b in zip(obj['local_size'],current[2:],strict=True))
                and abs(h-w*obj['source_size'][1]/obj['source_size'][0])<.25,
                'keep the original aspect ratio of a single unmasked image')
        m=m.put(4,point(w,h))
    else:
        path_m=m.sub(1,3)
        if tuple(target[2:])==tuple(current[2:]) and not path_m.get(5) and r.kind==2011:
            from .paths import _known_source
            _known_source(path_m,current[2:])
            tx.update(oid,m)
            return
        shape=read_path(path_m)
        require(shape and all(abs(a-b)<.01 for a,b in zip(shape['natural_size'],current[2:],strict=True))
                and {f.n for f in path_m.fields}=={1,2,5} and
                not path_m.get(1) and not path_m.get(2) and
                {f.n for f in path_m.sub(5).fields}=={2,3} and
                encode_path(shape['commands'])==path_m.sub(5).get(3),
                'use an unscaled, simple native drawing')
        commands=[]
        for k,*coords in shape['commands']:
            values=[]
            for i,v in enumerate(coords):
                original=current[2+i%2]
                require(-.001<=v<=original+.001,'path control point outside the source box')
                values.append(v*target[2+i%2]/original)
            commands.append([k,*values])
        m=m.within((1,3,5),lambda t:t.put(2,point(w,h)).put(3,encode_path(commands)))
    tx.update(oid,m)


def background(editor,op):
    keys={'op','section','from','to'}
    fields(op,keys,keys)
    tx=editor.tx
    recent(tx)
    oid=num(op['section'],1,2**63-1,integer=True)
    require(sum(s['id']==oid for s in editor.model['sections'])==1,'section unknown or shared')
    m=tx.current(oid).body
    require(len(m.all(30))<=1 and (not m.get(30) or [f.n for f in m.sub(30).fields]==[1]),
            'use a solid section background')
    if m.get(30):solid(m.sub(30,1),op['from'])
    else:require(op['from'] is None,'background precondition mismatch')
    require(op['from']!=string(op['to']).upper(),'background unchanged')
    tx.update(oid,m.within((30,),lambda x:x.put(1,paint(op['to']))))



def appearance(editor,op):
    """Clone a self-contained style. The old property bytes are a required precondition."""
    from .effects import decorate,fill as new_fill
    from hashlib import sha256
    fields(op,{'op','object','style','sha256','effects','fill'},{'op','object','style','sha256'})
    tx=editor.tx
    recent(tx)
    oid=op['object']
    obj=editor.drawable(oid,('shape','textbox','image'))
    image=obj['kind']=='image'
    r=tx.current(oid)
    base_path=() if image else (1,)
    slot=3 if image else 2
    style=r.body.sub(*base_path).rid(slot)
    require(style==num(op['style'],1,2**63-1,integer=True) and style in tx.d.objects,
            'check the style ID and update an object style once per transaction')
    proto=tx.d.objects[style]
    root=proto.body.sub(*base_path,1)
    require(proto.kind==(3016 if image else 2025) and len(proto.payloads)==1 and
            not root.get(3) and not root.get(4) and root.string(2) and root.rid(5)==tx.sheet,
            'choose a named independent image or shape style')
    props=proto.body.sub(*base_path,11)
    data=[]
    from .picture_fill import is_picture,build as picture,checked
    if not image and props.sub(1).get(3):
        data=checked(proto)
        require(editor.model['media'].get(data[0],{}).get('available'),'choose a local picture fill')
    else:require(not proto.infos[0].packed(6),'unexpected graphic style resource')
    require(sha256(bytes(props)).hexdigest()==op['sha256'],'appearance precondition failed')
    if obj.get('geometry_kind') in ('line','polyline','curve'):
        require('fill' not in op,'open paths cannot be filled')
        if 'stroke' in op.get('effects',{}):
            from .line_style import editable,edge_check
            editable(tx,obj)
            require(not obj['angle'] and obj['flags']==3 and obj['placement']=='fixed',
                    'use a fixed, untransformed line')
            target=dict(obj['line_style'],pattern='solid')
            target.update(op['effects']['stroke'])
            edge_check(obj['box'],editor.model['document']['size'],target)
    attrs=decorate(props,op.get('effects',{}),image=image)
    if 'fill' in op:
        require(not image and {f.n for f in props.sub(1).fields} <= {1,2,3}
                and len(props.sub(1).fields)<=1,'unsupported graphic fill or photo style')
        if is_picture(op['fill']):
            from .resources import Assets
            if not hasattr(editor,'picture_assets'):editor.picture_assets=Assets(tx,editor.assets)
            value,data=picture(op['fill'],editor.picture_assets)
        else:
            data=[]
            value=new_fill(op['fill'])
        attrs=attrs.put(1,value)
    require(bytes(props)!=bytes(attrs),'appearance unchanged')
    ident='pages-lab-appearance-'+str(tx.high+1)
    require(not any(item.string(1)==ident for item in map(Message,tx.current(tx.sheet).body.all(2))),
            'duplicate style name')
    m=proto.body.within(base_path+(1,),lambda x:x.put(2,ident))
    m=m.within(base_path,lambda x:x.put(11,attrs))
    sid=tx.add_style(proto.kind,m,proto.infos[0].packed(5),proto=proto,identifier=ident,data=data)
    refs=r.infos[0].packed(5)
    require(refs.count(style)==1,'expected an unambiguous graphic style')
    tx.update(oid,r.body.within(base_path,lambda x:x.put(slot,ref(sid))),
              refs=[sid if i==style else i for i in refs])


def transform(editor,op):
    """Apply an absolute angle and horizontal flip to a fixed shape or still image."""
    from .effects import transform as rotate
    from .util import flag
    keys={'op','object','from','to'}
    fields(op,keys,keys)
    tx=editor.tx
    recent(tx)
    oid=op['object']
    obj=editor.drawable(oid,('shape','textbox','image'),fixed=True)
    require('thread_id' not in obj,'transform a linked thread in Pages')
    require(not obj.get('mask_id') and obj.get('wrap')=='none','choose an unmasked, unwrapped drawing')
    r=tx.current(oid)
    path=draw_path(r.kind)
    draw=r.body.sub(*path)
    old=fields(op['from'],{'angle','flip_horizontal'},{'angle','flip_horizontal'})
    target=fields(op['to'],{'angle','flip_horizontal'})
    g=draw.sub(1)
    require(abs((scalar(g.get(4)) or 0)-num(old['angle'],0,360))<.001 and
            g.get(3)==(7 if flag(old['flip_horizontal']) else 3),'angle or flip precondition failed')
    new=rotate(draw,target,frame_of(draw),editor.model['document']['size'])
    require(target and bytes(new)!=bytes(draw),'transform unchanged')
    tx.update(oid,r.body.within(path,lambda _:new))


def lock(editor,op):
    """Set the native object lock after editing. Unlock existing locks explicitly in Pages."""
    keys={'op','object','from','to'}
    fields(op,keys,keys)
    require(op['from'] is False and op['to'] is True,'lock only unlocked objects')
    tx=editor.tx
    recent(tx)
    oid=op['object']
    o=editor.drawable(oid,('shape','textbox','image','group','model3d'),fixed=True)
    require('thread_id' not in o,'use thread_lock to lock the whole thread')
    r=tx.current(oid)
    tx.update(oid,r.body.within(draw_path(r.kind),lambda x:x.put(5,1)))
