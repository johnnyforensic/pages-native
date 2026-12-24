# SPDX-License-Identifier: MPL-2.0
"""Measured Pages shape and image properties. Angles exposed in inspector degrees."""
from __future__ import annotations

from hashlib import sha256
from math import radians, degrees, sin, cos, isfinite
from .wire import Message, scalar, field, FormatError
from .util import fields, num, enum, flag, paint, require

EFFECTS = {'opacity', 'stroke', 'reflection', 'shadow'}
KINDS = ('drop', 'contact', 'curved')


def gradient(spec):
    fields(spec, {'type','stops','angle'}, {'type','stops'})
    kind = enum(spec['type'],('linear','radial'))
    stops = spec['stops']
    require(isinstance(stops,list) and 2 <= len(stops) <= 12,'use 2 to 12 gradient stops')
    angle = num(spec.get('angle',270 if kind=='linear' else 315),0,360)
    previous = -1
    data = []
    advanced = kind=='radial' or len(stops)>2
    for stop in stops:
        fields(stop,{'color','position','midpoint'},{'color','position'})
        color = paint(stop['color'])
        pos = num(stop['position'],0,1)
        mid = num(stop.get('midpoint',.5),.05,.95)
        require(pos-previous>=.0001,'gradient stops must increase')
        require(previous!=-1 or pos==0,'start at position 0')
        require(pos!=1 or mid==.5,'the last stop has no next blend')
        previous = pos
        advanced |= (mid!=.5)
        data.append(field(1,color)+field(2,pos,5)+field(3,mid,5))
    require(previous==1,'end at position 1')
    g = Message().put(1,int(kind=='radial')).replace(2,data).put(3,1.,5).put(4,int(advanced))
    return Message().put(2,g.put(5,field(2,radians(angle%360),5)))


def fill(spec):
    if isinstance(spec,dict):return gradient(spec)
    return Message().put(1,paint(spec)) if spec is not None else Message()


DASHES={'solid':(0,0),'short':(1,1),'medium':(2,2),'long':(6,6),'rounded':(.001,2)}
BRUSHES={'chalk':'Chalk2','feathered':'Feathered Brush','calligraphy':'Calligraphy',
         'dry_brush':'Dry Brush','pen':'Pen'}
STROKES=(*DASHES,*BRUSHES)


def stroke(value):
    if value is None:return Message()
    fields(value, {'color','width','pattern'}, {'color','width'})
    line=enum(value.get('pattern','solid'),STROKES)
    width=num(value['width'],.1,36)
    lengths=[*DASHES.get(line,(0,0)),0,0,0,0]
    solid=not any(lengths)
    dashes=Message().put(1,int(solid)).put(2,0,5).put(3,0 if solid else 2)
    cap=int(line=='rounded' or line in BRUSHES and line!='calligraphy')
    m=(Message().put(1,paint(value['color'])).put(2,width,5).put(3,cap).put(4,int(line=='rounded')).put(5,4,5)
       .put(6,dashes.replace(4,lengths,5)))
    return m.put(7,field(2,BRUSHES[line])) if line in BRUSHES else m


def shadow(value):
    if value is None:return Message()
    fields(value, {'type','color','opacity','angle','offset','blur'})
    kind = KINDS.index(enum(value.get('type','drop'), KINDS))
    require(kind==0 or not {'angle','offset'}&value.keys(),'only drop shadows expose angle and offset')
    angle = num(value.get('angle',(270,0,270)[kind]),0,360)
    offset = num(value.get('offset',(2,0,1)[kind]),0,100)
    blur = num(value.get('blur',(5,28,15)[kind]),0,100,integer=True)
    alpha = num(value.get('opacity',(.5,.75,1)[kind]),0,1)
    base = (Message().put(1,paint(value.get('color','#000000'))).put(2,(-angle)%360,5)
            .put(3,offset,5).put(4,blur).put(5,alpha,5).put(6,1).put(7,kind))
    if kind==1:base=base.put(9,field(2,sin(radians(10)),5))
    if kind==2:base=base.put(10,field(1,-.123095,5))
    return base


def decorate(props,spec,*,image=False):
    fields(spec,EFFECTS)
    offset = int(not image)
    if 'stroke' in spec:
        require(spec['stroke'] is not None,'choose a stroke')
        props = props.put(1+offset,stroke(spec['stroke']))
    if 'opacity' in spec:props=props.put(2+offset,num(spec['opacity'],0,1),5)
    if 'shadow' in spec:props=props.put(3+offset,shadow(spec['shadow']))
    if 'reflection' in spec:
        value=spec['reflection']
        props=props.put(4+offset,b'' if value is None else field(1,num(value,0,1),5))
    return props


def describe(props,*,image=False):
    """Preserve unsupported paints as explicit flags and a local hash."""
    from .read import color
    result={}
    offset=int(not image)
    try:
        if not image and props.get(1) is not None:
            f=props.sub(1)
            if f.get(1):result['fill']=color(f.sub(1))
            elif f.get(2):
                g=f.sub(2)
                theta=scalar(g.sub(5).get(2))
                stops=[{'color':color(row.sub(1)),'position':scalar(row.get(2)),
                        'midpoint':scalar(row.get(3))} for row in map(Message,g.all(2))]
                result['gradient']={'type':{0:'linear',1:'radial'}.get(g.get(1),'other'),
                    'angle':round(degrees(theta),5) if theta is not None and isfinite(theta) else None,
                    'advanced':bool(g.get(4)),'stops':stops}
            elif f.get(3):
                from .picture_fill import describe as image_fill
                result['picture_fill']=image_fill(f.sub(3))
            elif not f.fields:result['no_fill']=True
            else:result['unmodeled_fill_sha256']=sha256(bytes(f)).hexdigest()
        if props.get(offset+1):
            s=props.sub(offset+1)
            pattern=s.sub(6)
            codes=pattern.get(1)
            dashes=[scalar(x) for x in pattern.all(4)]
            count=pattern.get(3,0)
            name={2:'none',1:'solid',0:'dash'}.get(codes,'other')
            if name=='dash' and count==2 and len(dashes)>=2:
                for key,(p,q) in DASHES.items():
                    if p and abs(dashes[0]-p)<.000001 and dashes[1]==q:name=key
            if s.get(7):
                name=next((key for key,v in BRUSHES.items() if s.get(7)==field(2,v)),'other')
            result['stroke']=dict(pattern=name,width=scalar(s.get(2)),color=color(s.sub(1)),
                                  dashes=dashes[:count],cap=s.get(3),join=s.get(4))
        if props.get(offset+2) is not None:result['opacity']=scalar(props.get(offset+2))
        if props.get(offset+3):
            s=props.sub(offset+3)
            kind=s.get(7,0)
            theta=scalar(s.get(2))
            result['shadow']={'type':KINDS[kind] if kind in (0,1,2) else 'other',
                'enabled':bool(s.get(6)),'opacity':scalar(s.get(5)),'color':color(s.sub(1)),
                'offset':scalar(s.get(3)),'angle':(-theta)%360 if theta is not None else None,
                'blur':s.get(4)}
        if props.get(offset+4):result['reflection']=scalar(props.sub(offset+4).get(1))
    except (FormatError,TypeError,OverflowError,ValueError):
        result['unmodeled_effects_sha256']=sha256(bytes(props)).hexdigest()
    return result


def transform(draw,spec,box,canvas):
    if 'locked' in spec:draw=draw.put(5,int(flag(spec['locked'])))
    if not {'angle','flip_horizontal'} & spec.keys():return draw
    g=draw.sub(1)
    require(g.get(3) in (3,7),'unsupported geometry flags')
    angle=num(spec.get('angle',scalar(g.get(4)) or 0),0,360)%360
    flip=flag(spec.get('flip_horizontal',g.get(3)==7))
    x,y,w,h=box
    c,s=abs(cos(radians(angle))),abs(sin(radians(angle)))
    for center,span,axis in [(x+w/2,w*c+h*s,canvas[0]),(y+h/2,h*c+w*s,canvas[1])]:
        require(center-span/2>=-.001 and center+span/2<=axis+.001,'rotated object crosses a page edge')
    return draw.put(1,g.put(4,angle,5).put(3,7 if flip else 3))

