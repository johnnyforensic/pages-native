# SPDX-License-Identifier: MPL-2.0
"""TSP.Path support for closed fills and the local font families used in Pages."""
from __future__ import annotations
import math
from .wire import FormatError, Message, field, scalar

FONTS={
    'Helvetica Neue':('HelveticaNeue','HelveticaNeue-Bold','HelveticaNeue-Italic','HelveticaNeue-BoldItalic'),
    'Avenir Next':('AvenirNext-Regular','AvenirNext-Bold','AvenirNext-Italic','AvenirNext-BoldItalic'),
    'Georgia':('Georgia','Georgia-Bold','Georgia-Italic','Georgia-BoldItalic'),
    'Arial':('ArialMT','Arial-BoldMT','Arial-ItalicMT','Arial-BoldItalicMT'),
    'Baskerville':('Baskerville','Baskerville-Bold','Baskerville-Italic','Baskerville-BoldItalic'),
    'Courier New':('CourierNewPSMT','CourierNewPS-BoldMT','CourierNewPS-ItalicMT','CourierNewPS-BoldItalicMT'),
    'Gill Sans':('GillSans','GillSans-Bold','GillSans-Italic','GillSans-BoldItalic'),
    'Iowan Old Style':('IowanOldStyle-Roman','IowanOldStyle-Bold','IowanOldStyle-Italic','IowanOldStyle-BoldItalic'),
    'Menlo':('Menlo-Regular','Menlo-Bold','Menlo-Italic','Menlo-BoldItalic'),
    'Optima':('Optima-Regular','Optima-Bold','Optima-Italic','Optima-BoldItalic'),
    'Palatino':('Palatino-Roman','Palatino-Bold','Palatino-Italic','Palatino-BoldItalic'),
    'Times New Roman':('TimesNewRomanPSMT','TimesNewRomanPS-BoldMT','TimesNewRomanPS-ItalicMT','TimesNewRomanPS-BoldItalicMT'),
    'Trebuchet MS':('TrebuchetMS','TrebuchetMS-Bold','TrebuchetMS-Italic','Trebuchet-BoldItalic'),
    'Verdana':('Verdana','Verdana-Bold','Verdana-Italic','Verdana-BoldItalic'),
}

def typeface(spec):
    family=spec.get('font','Helvetica Neue')
    if not isinstance(family,str) or family not in FONTS:
        raise FormatError('available font families: '+', '.join(sorted(FONTS)))
    bold=spec.get('bold',False)
    italic=spec.get('italic',False)
    if type(bold) is not bool or type(italic) is not bool:
        raise FormatError("bold and italic must be booleans")
    return FONTS[family][int(bold)+2*int(italic)]

def point(x,y):
    return field(1,x,5)+field(2,y,5)

def shape_commands(kind,w,h,points=None):
    """Use local point coordinates. Ellipses use four cubic Bézier segments."""
    if kind=='path':
        if not isinstance(points,list) or not 3<=len(points)<=512:
            raise FormatError('path requires a start and 2 to 511 line or cubic commands')
        commands=[]
        for i,p in enumerate(points):
            if (not isinstance(p,list) or len(p) not in ((2,) if i==0 else (2,6))
                    or not all(type(x) in (int,float) and 0<=x<=1 for x in p)):
                raise FormatError('start at [x,y], then use a line [x,y] or cubic [x1,y1,x2,y2,x,y]')
            commands.append((1 if i==0 else 2 if len(p)==2 else 4,
                             *(v*(h if j%2 else w) for j,v in enumerate(p))))
        for axis in range(2):
            values=[x for p in points for x in p[axis::2]]
            if min(values)!=0 or max(values)!=1:
                raise FormatError('path control points must span a unit box')
        return [*commands,(5,),commands[0]]
    if kind=='ellipse':
        k=4/3*(math.sqrt(2)-1)
        a=w/2
        b=h/2
        return [(1,a,0),(4,a*(1+k),0,w,b*(1-k),w,b),
                (4,w,b*(1+k),a*(1+k),h,a,h),(4,a*(1-k),h,0,b*(1+k),0,b),
                (4,0,b*(1-k),a*(1-k),0,a,0),(5,),(1,a,0)]
    if kind=='polygon':
        if (not isinstance(points,list) or not 3<=len(points)<=256 or
                not all(isinstance(p,list) and len(p)==2 and
                        all(type(x) in (int,float) and 0<=x<=1 for x in p) for p in points)):
            raise FormatError("polygon requires 3 to 256 normalized [x,y] vertices")
        if any((min(axis),max(axis))!=(0,1) for axis in zip(*points)):
            raise FormatError("polygon must span the full unit bounding box")
        signed_area=sum(x*ny-y*nx for (x,y),(nx,ny) in zip(points,points[1:]+points[:1]))
        if abs(signed_area)<1e-6:
            raise FormatError('polygon must have nonzero signed area')
        start=points[0]
        return [(1,start[0]*w,start[1]*h),*((2,x*w,y*h)for x,y in points[1:]),
                (5,),(1,start[0]*w,start[1]*h)]
    return [(1,0,0),(2,w,0),(2,w,h),(2,0,h),(5,),(1,0,0)]

def encode_path(commands):
    return b''.join(field(1,field(1,row[0])+b''.join(field(2,point(x,y)) for x,y in zip(row[1::2],row[2::2])))
                    for row in commands)

def read_path(path_source):
    if not path_source.get(5):
        return None
    try:
        path=path_source.sub(5)
        commands=[]
        for entry in map(Message,path.sub(3).all(1)):
            kind=entry.get(1)
            points=entry.all(2)
            if len(points)!={1:1,2:1,3:2,4:3,5:0}.get(kind,-1) or len(commands)>=8192:
                return None
            coords=[scalar(p.get(i)) for p in map(Message,points) for i in (1,2)]
            if any(v is None or not math.isfinite(v) for v in coords):
                return None
            commands.append([kind,*coords])
        if commands:
            return dict(natural_size=[scalar(path.sub(2).get(i)) for i in (1,2)],commands=commands)
    except (FormatError,TypeError,OverflowError):
        return None
    return None
