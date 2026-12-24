# SPDX-License-Identifier: MPL-2.0
"""Glyph fills in 11.46. Color field 7 is only a fallback for non-solid text."""
from hashlib import sha256
from math import tau
from .wire import Message,field,scalar
from .util import require,num,fields
from .effects import gradient,describe


def inspect(c):
    if not c.get(46):return {}
    f=c.sub(46)
    if len(f.fields)==1 and f.get(1):return {}
    info=describe(Message().put(1,f))
    if info.get('gradient') and len(f.fields)==1:
        g=info['gradient']
        stops=f.sub(2).all(2)
        return dict(text_gradient=g,fallback_matches_first=bool(stops and
                    c.get(7)==Message(stops[0]).get(1)))
    if info.get('picture_fill') and len(f.fields)==1:
        return dict(text_picture_fill=info['picture_fill'])
    return dict(unmodeled_text_fill=sha256(f.raw).hexdigest())


def simple(c):
    """A complete measured two-stop linear paint, including its fallback color."""
    from .read import color
    f=c.sub(46)
    g=f.sub(2)
    require(f.raw==field(2,g) and g.get(1)==0 and g.get(4)==0 and
            len(g.all(2))==2 and scalar(g.get(3))==1 and c.get(47) in (None,0),
            'use Pages for advanced text fills')
    angle=num(scalar(g.sub(5).get(2)),0,tau+.000001)
    stops=[]
    for i,raw in enumerate(g.all(2)):
        s=Message(raw)
        swatch=color(s.sub(1))
        require(swatch and swatch.get('hex') and swatch['alpha']==1 and
                s.raw==field(1,s.get(1))+field(2,i,5)+field(3,.5,5) and
                (i or c.get(7)==s.get(1)),'unsupported glyph gradient stops or fallback')
        stops.append(s.raw)
    expected=Message().put(1,0).replace(2,stops).put(3,1.,5).put(4,0).put(5,field(2,angle,5))
    require(g.raw==expected.raw,'unrecognized text gradient metadata')
    return g


def supported(c):
    if not c.get(46):return
    f=c.sub(46)
    if f.get(2):simple(c)
    else:require(f.get(1) and f.raw==field(1,f.get(1)),'use Pages for other character fills')


def change(c,spec):
    supported(c)
    require('color' not in spec,'choose a solid text color or a text gradient')
    raw=fields(spec['text_gradient'],{'type','angle','stops'},{'type','stops'})
    fill=gradient(raw)
    g=fill.sub(2)
    require(raw['type']=='linear' and not g.get(4),'use a two-stop linear text gradient with centered blend')
    c=c.put(7,Message(g.all(2)[0]).get(1)).put(46,fill)
    simple(c)
    return c
