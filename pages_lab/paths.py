# SPDX-License-Identifier: MPL-2.0
"""Native 2011 path sources, open strokes, compound contours and guarded path edits."""
from __future__ import annotations
from hashlib import sha256
from math import isfinite,sqrt,copysign
from .drawing import point, read_path, encode_path, shape_commands
from .masks import path_info, preset
from .util import require, fields, enum, num, flag
from .wire import field, Message, scalar, FormatError

CLOSED=('rectangle','ellipse','polygon','path','compound','node_path','rounded','triangle','right_triangle',
        'arrow','double_arrow','diamond','bubble','callout','star','regular_polygon')
OPEN=('line','curve','polyline')


def xy(m):
    out=[scalar(m.get(k)) for k in (1,2)]
    require(all(v is not None and isfinite(v) for v in out),'invalid native point')
    return out


def control_points(source):
    section=source.sub(8)
    out=[]
    require(len(section.all(1))<=256,'too many path contours')
    for contour in map(Message,section.all(1)):
        anchors=[]
        require(len(contour.all(1))<=4096,'too many anchors')
        for pt in map(Message,contour.all(1)):
            anchors.append(dict(anchor=xy(pt.sub(2)),incoming=xy(pt.sub(1)),
                                outgoing=xy(pt.sub(3)),node_code=pt.get(4)))
        out.append(dict(closed=bool(contour.get(2)),nodes=anchors))
    return dict(natural_size=xy(section.sub(2)),contours=out)


def node_data(path):
    """Encode explicitly inspected anchor and control values, preserving the measured node codes."""
    local=Message()
    groups=[]
    for contour in path['contours']:
        nodes=[]
        for p in contour['nodes']:
            nodes.append(field(1,point(*p['incoming']))+field(2,point(*p['anchor']))+
                         field(3,point(*p['outgoing']))+field(4,p['node_code']))
        groups.append(Message().replace(1,nodes).put(2,int(contour['closed'])))
    local=local.replace(1,groups).put(2,point(*path['natural_size']))
    return Message(field(1,0)+field(2,0)+field(8,local))


def classify(source,p):
    if source.get(8):
        return 'control_path'
    if p:
        ops=[v[0] for v in p['commands']]
        if ops==[1,2]:return 'line'
        if 5 not in ops and ops.count(1)==1:
            return 'curve' if 3 in ops or 4 in ops else 'polyline'
        if ops.count(5)>1:return 'compound'
        return 'closed_path' if 5 in ops else 'other'
    return path_info(source).get('shape','other')


def details(source,p):
    out=dict(path_sha256=sha256(bytes(source)).hexdigest())
    try:
        out['geometry_kind']=classify(source,p)
        if source.get(8):out['control_path']=control_points(source)
    except (ValueError,TypeError,OverflowError):
        out['geometry_kind']='unmodeled'
    return out


def path_data(w,h,commands):
    return Message(field(1,0)+field(2,0)+field(5,field(2,point(w,h))+field(3,encode_path(commands))))


def _tokens(points,*,absolute=False,bounds=(1,1),closed=False):
    require(isinstance(points,list) and (3 if closed else 2)<=len(points)<=512,
            'give a start point and bounded line or curve segments')
    commands=[]
    current=None
    for i,row in enumerate(points):
        require(isinstance(row,list) and len(row) in ((2,) if not i else (2,4,6)),
                'expected an endpoint, quadratic control plus endpoint, or two cubic controls plus endpoint')
        vals=tuple(num(x,0,bounds[j%2] if absolute else 1) for j,x in enumerate(row))
        require(i==0 or len(vals)>2 or vals!=current,'duplicate line endpoint')
        # Pages 16 ignored quadratic commands in a mixed path on export.
        # Degree elevation is exact and keeps both endpoint tangents.
        if len(vals)==4:
            a,b=vals[:2]
            u,v=vals[2:]
            vals=((current[0]+2*a)/3,(current[1]+2*b)/3,(u+2*a)/3,(v+2*b)/3,u,v)
        current=vals[-2:]
        commands.append((1 if i==0 else 1+len(vals)//2,*vals))
    return commands


def _sides(commands):
    coords=[[x for row in commands for x in row[axis+1::2]] for axis in (0,1)]
    return [min(xs) for xs in coords]+[max(xs)-min(xs) for xs in coords]


def _extrema(values):
    """Return interior extrema of one Bézier coordinate using its derivative."""
    def value(t):
        row=values
        while len(row)>1:row=[u*(1-t)+v*t for u,v in zip(row,row[1:])]
        return row[0]
    diff=[v-u for u,v in zip(values,values[1:])]
    if len(diff)==1:return []
    if len(diff)==2:a,b,c=0,diff[1]-diff[0],diff[0]
    else:a,b,c=diff[2]-2*diff[1]+diff[0],2*(diff[1]-diff[0]),diff[0]
    if a==0:roots=[] if b==0 else [-c/b]
    else:
        disc=b*b-4*a*c
        if disc<0:return []
        q=-.5*(b+copysign(sqrt(disc),b))
        roots=[q/a,c/q] if q else [-b/(2*a)]
    return [value(t) for t in roots if 0<t<1]


def tight_box(commands):
    """Pages scales open path geometry to the curve, excluding off-curve handles."""
    limits=[]
    for axis in (0,1):
        hits=[]
        start=None
        previous=None
        for kind,*data in commands:
            if kind==5:
                previous=start
                continue
            coords=data[axis::2]
            if kind==1:start=coords[0]
            else:
                require(previous is not None and kind in (2,3,4),'expected a move followed by path segments')
                hits.extend(_extrema([previous,*coords]))
            previous=coords[-1]
            hits.append(previous)
        require(hits,'missing native path')
        limits.append((min(hits),max(hits)))
    return [a for a,b in limits]+[b-a for a,b in limits]


def open_path(kind,points,canvas,width):
    enum(kind,OPEN)
    width=num(width,.1,36)
    ops=_tokens(points,absolute=True,bounds=canvas)
    shape='line' if len(ops)==2 and ops[1][0]==2 else (
        'curve' if any(row[0] in (3,4) for row in ops) else 'polyline')
    require(shape==kind,'path kind does not match the open segments')
    x,y,w,h=tight_box(ops)
    require(max(w,h)>=1,'the stroke must span at least one point')
    require(min(x,y,canvas[0]-x-w,canvas[1]-y-h)>=width/2,'leave room on the page for the stroke')
    require(w>=.001 or not w,'tiny horizontal extent')
    require(h>=.001 or not h,'tiny vertical extent')
    if kind!='line':require(min(w,h)>=.01,'use a straight line for collinear geometry')
    local=[(op,*(v-(x if j%2==0 else y) for j,v in enumerate(vals))) for op,*vals in ops]
    return [x,y,w,h],path_data(w,h,local)


def compound(w,h,parts):
    require(isinstance(parts,list) and 2<=len(parts)<=64,'use 2 to 64 closed contours')
    rows=[]
    for part in parts:
        commands=_tokens(part,closed=True)
        require(min(_sides(commands)[2:])>0,'each contour must have width and height')
        require(commands[0][1:]!=commands[-1][-2:] or commands[-1][0]!=2,
                'the closing segment is automatic')
        rows.extend(commands)
        rows.append((5,))
        require(len(rows)<=4096,'too many contour segments')
    require(_sides(rows)==[0,0,1,1],'the contours must span the unit box')
    rows.append(commands[0])
    return path_data(w,h,[(op,*(v*(w if j%2==0 else h) for j,v in enumerate(vals))) for op,*vals in rows])


def node_shape(w,h,parts):
    """Create normalized, closed anchor loops using the explicit native handles."""
    require(isinstance(parts,list) and 1<=len(parts)<=64,'use 1 to 64 closed anchor contours')
    count=0
    contours=[]
    xs,ys=[],[]
    def pair(value):
        require(isinstance(value,list) and len(value)==2,'use two normalized coordinates')
        return [num(v,0,1) for v in value]
    def scaled(pos):return [pos[0]*w,pos[1]*h]
    for part in parts:
        require(isinstance(part,list) and 3<=len(part)<=512,'supply at least three nodes per contour')
        count+=len(part)
        require(count<=4096,'too many control points')
        nodes=[]
        for node in part:
            if isinstance(node,list):node={'anchor':node}
            fields(node,{'anchor','incoming','outgoing','node_code'},{'anchor'})
            a=pair(node['anchor'])
            b=pair(node.get('incoming',a))
            c=pair(node.get('outgoing',a))
            code=num(node.get('node_code',1),1,3,integer=True)
            require(code in (1,3),'use a measured node code')
            if code==3:
                dx,dy=b[0]-a[0],b[1]-a[1]
                ex,ey=c[0]-a[0],c[1]-a[1]
                require(abs(dx*ey-dy*ex)<1e-7 and dx*ex+dy*ey<0,
                        'smooth handles must lie on opposite sides of the anchor')
            xs.append(a[0])
            ys.append(a[1])
            nodes.append(dict(anchor=scaled(a),incoming=scaled(b),outgoing=scaled(c),node_code=code))
        points=[tuple(n['anchor']) for n in nodes]
        require(len(set(points))==len(nodes) and all(max(axis)>min(axis) for axis in zip(*points)),
                'a closed anchor contour needs distinct anchors and a nonzero extent')
        contours.append(dict(closed=True,nodes=nodes))
    require((min(xs),max(xs),min(ys),max(ys))==(0,1,0,1),'anchor points must span the unit box')
    return node_data(dict(natural_size=[w,h],contours=contours))


def closed(spec,box,canvas):
    fields(spec,{'kind','points','parameters','contours'},{'kind'})
    x,y,w,h=box
    kind=enum(spec['kind'],CLOSED)
    require(('points' in spec)==(kind in ('polygon','path')) and ('contours' in spec)==(kind in ('compound','node_path')),
            'match points or contours to the specified shape')
    if kind in ('compound','node_path','path','polygon','rectangle','ellipse'):
        require('parameters' not in spec,'no handles on this path type')
        if kind=='compound':return compound(w,h,spec['contours'])
        if kind=='node_path':return node_shape(w,h,spec['contours'])
        return path_data(w,h,shape_commands(kind,w,h,spec.get('points')))
    config=fields(spec.get('parameters',{}),{'points','inner','radius','handle','tail','tail_size'})
    result=preset('polygon' if kind=='regular_polygon' else kind,w,h,config)
    if kind in ('bubble','callout'):
        dx,dy=xy(result.sub(6,2))
        require(0<=x+dx<=canvas[0] and 0<=y+dy<=canvas[1],'callout tail would leave the page')
    return result


def _known_source(source,size):
    nums=[f.n for f in source.fields]
    require(len(nums)==3 and nums[:2]==[1,2] and source.get(1)==source.get(2)==0,
            'library, transformed or extended path. Use native editing')
    slot=nums[-1]
    sub=source.sub(slot)
    require(slot in (3,4,5,6,8),'unmodeled path form')
    if slot==8:
        path=control_points(source)
        natural=path['natural_size']
        require(path['contours'] and all(c['closed'] and c['nodes'] and
                all(n['node_code'] in (1,3) for n in c['nodes']) for c in path['contours']),
                'use measured, closed editable contours')
        expected=node_data(path)
    elif slot==5:
        p=read_path(source)
        require(p and encode_path(p['commands'])==sub.get(3),'unmodeled command attributes')
        natural=p['natural_size']
        expected=path_data(*natural,p['commands'])
    else:
        natural=xy(sub.sub({3:3,4:3,6:1}[slot]))
        if slot==3:
            require(sub.get(1) in (1,10,100),'unmodeled graphic handle')
            body=field(1,sub.get(1))+field(2,point(*xy(sub.sub(2))))+field(3,point(*natural))
        if slot==4:
            require(sub.get(1) in (0,1) and sub.get(4)==1-sub.get(1),'unmodeled radius or polygon')
            body=field(1,sub.get(1))+field(2,scalar(sub.get(2)),5)+field(3,point(*natural))+field(4,sub.get(4))
        if slot==6:
            require(sub.get(5) in (0,1),'unmodeled callout')
            body=(field(1,point(*natural))+field(2,point(*xy(sub.sub(2))))+
                  field(3,scalar(sub.get(3)),5)+field(4,scalar(sub.get(4)),5)+field(5,sub.get(5)))
        expected=Message(field(1,0)+field(2,0)+field(slot,body))
    require(bytes(expected)==bytes(source) and all(abs(a-b)<.01 for a,b in zip(natural,size,strict=True)),
            'choose an ordinary path at its original size')


def change(editor,op):
    from .object_edit import recent
    from .read import frame_of
    from .text import plain
    from .graphics import geometry
    tx=editor.tx
    recent(tx)
    keys={'op','object','from','to'}
    fields(op,keys,keys)
    oid=op['object']
    obj=editor.drawable(oid,('shape',),fixed=True)
    r=tx.current(oid)
    src=r.body.sub(1,3)
    draw=r.body.sub(1,1)
    box=frame_of(draw)
    canvas=editor.model['document']['size']
    require(not scalar(draw.sub(1).get(4)) and draw.sub(1).get(3)==3 and
            draw.sub(3).get(1)==5 and not obj.get('title') and not obj.get('caption') and
            r.body.rid(2)==r.body.rid(4) and r.body.rid(2) in tx.d.objects and
            not plain(tx.current(r.body.rid(2)).body),'use an untransformed, fixed empty shape without labels')
    require(sha256(bytes(src)).hexdigest()==op['from'],'path digest differs')
    _known_source(src,box[2:])
    config=op['to']
    data=r.body
    if op['op']=='line_points':
        require(classify(src,read_path(src)) in OPEN,'expected an open path')
        fields(config,{'kind','points'},{'kind','points'})
        from .line_style import editable,edge_check
        editable(tx,obj)
        style=obj['line_style']
        updated,path=open_path(config['kind'],config['points'],canvas,style['width'])
        edge_check(updated,canvas,style)
        data=data.within((1,1,1),lambda g:geometry(g,updated))
    else:
        require(classify(src,read_path(src)) not in OPEN and min(box[2:])>0,'expected closed geometry')
        path=closed(config,box,canvas)
    data=data.within((1,),lambda m:m.put(3,path))
    require(data.raw!=r.body.raw,'path and geometry unchanged')
    tx.update(oid,data)
