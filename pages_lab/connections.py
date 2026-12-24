# SPDX-License-Identifier: MPL-2.0
"""Live Pages 3009 connection lines. Validate both the weak links and their UUIDs.

The stored selection rectangle can remain the original 100 pt square even
after both endpoints move. Never treat that rectangle as rendered bounds.
"""
from __future__ import annotations
from math import hypot,isfinite
from .wire import Message,field,ref,scalar
from .util import fields,require,num,enum
from .drawing import read_path,encode_path,point
from . import line_style

PROTOTYPES={'straight':'961-connect-line.pages','curve':'969-connect-new-curve.pages',
            'corner':'970-connect-new-corner.pages'}


def identity_map(rows):
    keys={}
    seen=set()
    for raw in rows:
        row=Message(raw)
        oid=row.get(1)
        val=row.sub(2)
        require(oid and oid not in keys and val.raw not in seen and
                [(f.n,f.wire) for f in val.fields]==[(1,0),(2,0)],'ambiguous endpoint identity map')
        keys[oid]=val.raw
        seen.add(val.raw)
    return keys


def identities(d):
    return identity_map(raw for c in map(Message,d.body(2,11006).all(3)) for raw in c.all(11))


def links(m,keys):
    start,end=m.rid(2),m.rid(3)
    require(start!=end and start in keys and end in keys and
            keys[start]==m.get(5) and keys[end]==m.get(4),'unverified endpoint UUID or target')
    return start,end


def routing(raw):
    path=read_path(Message(field(5,raw.get(1))))
    require(path and [p[0] for p in path['commands']]==[1,2,2] and
            all(isfinite(v) for p in path['commands'] for v in p[1:]) and
            raw.get(2) in (0,1),'unverified connection path')
    (_,x,y),(_,a,b),(_,u,v)=path['commands']
    span=hypot(u-x,v-y)
    require(span>0,'coincident connection endpoints')
    distance=abs((u-x)*(b-y)-(v-y)*(a-x))/span
    return ('corner' if raw.get(2) else 'straight' if distance<.001 else 'curve'),path


def bend_point(path,first,last):
    """Map the three saved routing points to the live center-to-center segment."""
    (_,x,y),(_,a,b),(_,u,v)=path['commands']
    center=lambda box:complex(box[0]+box[2]/2,box[1]+box[3]/2)
    start,end=center(first),center(last)
    z=start+(end-start)*complex(a-x,b-y)/complex(u-x,v-y)
    return [z.real,z.imag]


def describe(d,objects):
    routed=[o for o in objects.values() if o['kind']=='connector']
    if not routed:return
    try:keys=identities(d)
    except (TypeError,ValueError):keys={}
    for o in routed:
        m=d.body(o['id'],3009)
        o['style_id']=m.sub(1).rid(2)
        o['frame_source']='fallback'
        try:
            start,end=links(m,keys)
            src=m.sub(1,3,7)
            route,path=routing(src)
            gaps=[scalar(src.get(n)) for n in (3,4)]
            require(all(x is not None and isfinite(x) and x>=0 for x in gaps),'unverified offset')
            attrs=line_style.inspect(d,o['style_id'])
            require(attrs['pattern'] is not None,'missing connection stroke')
            require(len(o['pages'])==1 and not o['anchors'] and not o.get('parent') and
                    all(objects[i]['placement']=='fixed' and objects[i]['pages']==o['pages'] and
                        objects[i]['kind'] in ('shape','textbox','image') for i in (start,end)),
                    'expected two fixed targets on one page')
            o['connection']=dict(start=start,end=end,route=route,start_gap=gaps[0],end_gap=gaps[1],
                                 control_path=path,uuid_match=True)
            if route=='curve' and all(not objects[i].get('angle') and objects[i].get('box') for i in (start,end)):
                o['connection']['bend']=bend_point(path,objects[start]['box'],objects[end]['box'])
            o['line_style']=attrs
        except (KeyError,ValueError,TypeError,OverflowError):
            o['unverified_connection']=True


def verify_ids(tx,d):
    if tx.d.of_kind(3009):
        from .read import project
        objs=project(d)['objects']
        values=identities(d)
        for r in tx.d.of_kind(3009):
            item=objs.get(r.oid,{})
            require(item.get('connection') and links(d.body(r.oid,3009),values)==(r.body.rid(2),r.body.rid(3)),
                    'an existing live connection would be detached')
    candidates=[r for r in tx.by_id.values() if r.kind==3009]
    if candidates:
        values=identities(d)
        for r in candidates:
            body=d.body(r.oid,3009)
            require(links(body,values)==(r.body.rid(2),r.body.rid(3)),
                    'connection has different targets')


def normalized(r):
    """Only for newly authored connections. verify_ids separately verifies both UUIDs."""
    return r.changed(r.body.put(4,b'').put(5,b'')).encode()


def pair_of_shapes(tx,start,end):
    from .read import frame_of
    out=[]
    require(start!=end,'choose two different targets')
    for key in (start,end):
        r=tx.current(key)
        require(r and r.kind==2011 and not r.body.get(6) and not r.body.get(3),
                'connect two ordinary shapes')
        draw=r.body.sub(1,1)
        from .paths import classify,OPEN
        source=r.body.sub(1,3)
        require(classify(source,read_path(source)) not in (*OPEN,'other') and not draw.rid(2)
                and draw.sub(3).get(1)==5 and draw.sub(1).get(3)==3 and
                not scalar(draw.sub(1).get(4)) and not draw.get(5),
                'connect unlocked, unrotated, fixed closed shapes')
        x,y,w,h=frame_of(draw)
        require(min(w,h)>0,'invalid target frame')
        out.append((x+w/2,y+h/2,w,h))
    (x,y,w,h),(u,v,l,t)=out
    sep=max(abs(x-u)-(w+l)/2,abs(y-v)-(h+t)/2)
    require(sep>=6,'connection targets overlap or touch')
    return out,sep


def new_path(route,form,centers,canvas,bend=None):
    require(route=='curve' or bend is None,'a bend point requires a curved route')
    if route!='curve':return form
    (x,y,*_),(u,v,*_)=centers
    if bend is None:
        a,b=(x+u)/2+(y-v)/4,(y+v)/2-(x-u)/4
    else:
        from .util import pair_of
        a,b=pair_of(bend,*canvas)
    # Fresh Pages control 969 stores the opposite endpoint first. Mapping
    # the saved baseline to the live start/end rotates all three points by
    # 180 degrees. Reflect the requested page-space bend before writing it.
    ops=[(1,u,v),(2,x+u-a,y+v-b),(2,x,y)]
    w,h=[max(axis)-min(axis) for axis in ((x,a,u),(y,b,v))]
    require(min(w,h)>.1 and 0<=a<=canvas[0] and 0<=b<=canvas[1],'bend outside the page')
    p=field(2,point(w,h))+field(3,encode_path(ops))
    value=form.put(1,p)
    require(routing(value)[0]==route,'curved connector requires a noncollinear bend')
    return value


def make(drawings,spec,page):
    from .graph import source_records
    required={'kind','start','end','route'}
    fields(spec,required|{'page','alt','start_gap','end_gap','bend','stroke','endpoints'},required)
    tx=drawings.tx
    order=drawings.fixed[page]
    start,end=[order[num(spec[key],1,len(order),integer=True)-1] for key in ('start','end')]
    keys=identity_map(tx.uuid[1])
    require(start in keys and end in keys,'missing endpoint identities')
    centers,sep=pair_of_shapes(tx,start,end)
    route=enum(spec['route'],PROTOTYPES)
    donor=source_records(PROTOTYPES[route])[1732694]
    require(donor.kind==3009 and len(donor.payloads)==1,'invalid native connection control')
    m=donor.body
    width,height=drawings.canvas
    box=[(width-100)/2,(height-100)/2,100,100]
    require(min(box)>=0,'small canvas')
    gaps=[num(spec.get(name,0),0,144) for name in ('start_gap','end_gap')]
    style=fields(spec.get('stroke',{'width':2}),{'width','pattern','color'},{'width'})
    tips=fields(spec.get('endpoints',{}),{'start','end'})
    spacing(sep,gaps,dict(style,**tips))
    src=new_path(route,m.sub(1,3,7),centers,drawings.canvas,spec.get('bend'))
    src=src.put(3,gaps[0],5).put(4,gaps[1],5)
    oid=tx.alloc()
    draw,refs=drawings.base(m.sub(1,1),oid,box,spec,False)
    sid=m.sub(1).rid(2)
    require(tx.current(sid).kind==2025 and tx.current(sid).body.sub(1,1).string(2)=='line-0-shapestyle',
            'missing native line style')
    props=line_style.apply_endpoints(Message(),spec.get('endpoints',{}))
    if 'stroke' in spec:
        from .effects import stroke
        require(isinstance(spec['stroke'],dict),'specify a connection stroke')
        props=props.put(2,stroke(spec['stroke']))
    if props.fields:
        props=Message(b''.join(f.raw for f in sorted(props.fields,key=lambda f:f.n)))
        body=line_style.override(sid,tx.sheet,props)
        if body.raw not in drawings.connector_styles:
            drawings.connector_styles[body.raw]=tx.add_style(
                2025,body,[sid],proto=tx.current(sid),parent=sid)
        sid=drawings.connector_styles[body.raw]
    m=m.within((1,),lambda s:s.put(1,draw).put(2,ref(sid)).within((3,),lambda x:x.put(7,src)))
    m=m.put(2,ref(start)).put(3,ref(end)).put(4,keys[end]).put(5,keys[start])
    return tx.add(3009,m,[*refs,sid],oid=oid,proto=donor)


def editable(tx,obj):
    from .graph import source_records
    r=tx.current(obj['id'])
    c=obj.get('connection')
    require(r.kind==3009 and len(r.payloads)==1 and c and obj.get('wrap')=='none' and
            obj.get('flags')==3 and not obj.get('angle') and not obj.get('title') and not obj.get('caption'),
            'use an ordinary connector with verified targets')
    p=source_records(PROTOTYPES['straight'])[1732694]
    m=r.body
    form=m.sub(1,3,7)
    require([f.n for f in form.fields]==[1,2,3,4] and
            m.sub(1,3).raw==p.body.sub(1,3).put(7,form).raw and
            sorted(f.n for f in form.sub(1).fields)==[2,3] and
            form.sub(1).get(3)==encode_path(c['control_path']['commands']) and
            r.infos[0].packed(5)==[m.sub(1,1).rid(11),m.sub(1,1).rid(10),obj['style_id']] and
            not r.infos[0].packed(6),'unrecognized connection or link metadata')
    return pair_of_shapes(tx,c['start'],c['end'])


def spacing(separation,gaps,style):
    exposed=separation-sum(gaps)
    tips=sum(style.get(key,'none')!='none' for key in ('start','end'))
    require(exposed>=(2+6*tips)*num(style['width'],.1,36),'insufficient room for the connector')


def change(editor,op):
    from .object_edit import recent
    from .graph import source_records
    from .graphics import geometry
    tx=editor.tx
    recent(tx)
    keys={'op','object','from','to'}
    fields(op,keys,keys)
    obj=editor.drawable(op['object'],('connector',),fixed=True)
    centers,sep=editable(tx,obj)
    old=obj['connection']
    keys={'start_gap','end_gap','route'}
    before=fields(op['from'],keys)
    after=fields(op['to'],keys|{'bend'})
    require(before and before.keys()==after.keys()-{'bend'} and
            all(type(v)!=bool and old[k]==v for k,v in before.items()) and
            ('bend' not in after or after.get('route')=='curve' and after['bend'] is not None),
            'guard changed offsets or routing and check the requested bend')
    target=dict(old,**after)
    gaps=[num(target[k],0,144) for k in ('start_gap','end_gap')]
    route=enum(target['route'],PROTOTYPES)
    spacing(sep,gaps,obj['line_style'])
    oid=obj['id']
    r=tx.current(oid)
    m=r.body
    src=m.sub(1,3,7)
    if route!=old['route'] or 'bend' in after:
        width,height=canvas=editor.model['document']['size']
        require(min(canvas)>=100,'small canvas')
        p=source_records(PROTOTYPES[route])[1732694]
        src=new_path(route,p.body.sub(1,3,7),centers,canvas,after.get('bend'))
        box=[(width-100)/2,(height-100)/2,100,100]
        m=m.within((1,1,1),lambda g:geometry(g,box))
    src=src.put(3,gaps[0],5).put(4,gaps[1],5)
    m=m.within((1,3),lambda s:s.put(7,src))
    require(m.raw!=r.body.raw,'connection unchanged')
    tx.update(oid,m)

