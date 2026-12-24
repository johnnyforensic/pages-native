# SPDX-License-Identifier: MPL-2.0
"""Style and instance properties of the primary axes in Pages 16 category charts."""
from .chart_series import name
from .chart_polar import DEFAULT_SHADOW,shadow_options
from .effects import shadow
from .util import enum,fields,flag,num,require,string
from .wire import Message,field,scalar

TICKS=('none','inside','center','outside')
SCALES={'linear':1,'logarithmic':2}
NEGATIVE={'minus':0,'parentheses':2}
DIGITS={'thousands_separator','decimals','negative','prefix','suffix'}


def digits(instance):
    d=instance.sub(2)
    return dict(thousands_separator=bool(d.get(5)),decimals=None if d.get(2)==253 else d.get(2),
                negative=name(NEGATIVE,d.get(4)),
                prefix=d.string(10000,''),suffix=d.string(10001,''))


def number_settings(instance,props):
    from .chart_format import assert_unique,ordered
    d=instance.sub(2)
    assert_unique(d)
    require(instance.get(2)==instance.get(42) and d.get(1)==256 and
            [(f.n,f.wire) for f in d.fields if f.n<10000]==[(1,0),(2,0),(4,0),(5,0)]
            and all(f.n<10000 or (f.n in (10000,10001) and f.wire==2) for f in d.fields),
            'edit custom numeric axis types with Pages')
    if 'decimals' in props:
        n=props['decimals']
        d=d.put(2,253 if n is None else num(n,0,10,integer=True))
    if 'negative' in props:d=d.put(4,NEGATIVE[enum(props['negative'],NEGATIVE)])
    if 'thousands_separator' in props:d=d.put(5,int(flag(props['thousands_separator'])))
    for k,j in [('prefix',10000),('suffix',10001)]:
        if k in props:
            text=string(props[k],limit=32,allow_empty=True)
            d=d.put(j,text) if text else d.replace(j,[])
    for j in (2,42):instance.set(j,ordered(d))


def describe(style,instance,category=False):
    from .chart_format import describe_stroke
    if category:
        return dict(show_title=bool(instance.get(13)),title=instance.text(15),line=bool(style.get(24)),
                    series_names=bool(instance.get(12)),angle=scalar(style.get(9)),interval=style.get(5))
    return dict(show_title=bool(instance.get(14)),title=instance.text(16),line=bool(style.get(25)),
                maximum=scalar(instance.sub(17).get(1)),minimum=scalar(instance.sub(18).get(1)),
                major_steps=instance.get(5),minor_steps=instance.get(6),show_minimum=bool(style.get(31)),
                **digits(instance),scale=name(SCALES,instance.get(8)),decades=instance.get(4),
                major_grid=describe_stroke(style.sub(17),style.get(28)),
                minor_grid=describe_stroke(style.sub(23),style.get(33)),
                major_shadow=bool(style.sub(15).fields),
                ticks=name(TICKS,style.get(37)) if style.get(30) else 'none')


def simple_shadow(style,key,enabled):
    old=style.sub(key)
    if old.fields:
        require(shadow(shadow_options(old)).raw==old.raw,'unrecognized grid shadow')
    if flag(enabled)!=bool(old.fields):
        style.set(key,shadow(DEFAULT_SHADOW) if enabled else b'')


def positive(instance,grid):
    # A logarithmic scale hides non-positive data and does not admit a zero limit.
    # Inspect even the currently hidden range when the scale changes.
    if instance.get(8)==2:
        limits=[scalar(instance.sub(k).get(1)) for k in (17,18)]
        require(all(x is None or x>0 for x in limits) and min(map(min,grid['values']))>0,
                'use strictly positive chart data and limits on logarithmic scales')


def update(style,instance,props,plot,category=False):
    from .chart_format import paint_line
    fields(props,describe(style,instance,category))
    require(props,'supply at least one axis property')
    if 'show_title' in props:instance.set(13 if category else 14,int(flag(props['show_title'])))
    if 'title' in props:instance.set(15 if category else 16,string(props['title'],limit=128))
    if 'line' in props:style.set(24 if category else 25,int(flag(props['line'])))
    if category:
        if 'series_names' in props:instance.set(12,int(flag(props['series_names'])))
        if 'interval' in props:style.set(5,num(props['interval'],0,100,integer=True))
        if 'angle' in props:
            angle=num(props['angle'],0,359,integer=True)
            require(angle in (0,45,90,270,315),'use a horizontal, diagonal or vertical category label')
            plot.set(124,1)
            style.set(9,angle,5)
        return
    for k,j in [('maximum',17),('minimum',18)]:
        if k in props:
            old=instance.sub(j)
            require(not old.fields or [(f.n,f.wire) for f in old.fields]==[(1,1)],'unknown axis units')
            instance.set(j,None if props[k] is None else field(1,num(props[k],-1e12,1e12),1))
    limits=[scalar(instance.sub(n).get(1)) for n in (18,17)]
    require(None in limits or limits[0]<limits[1],'axis minimum must be below maximum')
    if 'scale' in props:instance.set(8,SCALES[enum(props['scale'],SCALES)])
    if 'decades' in props:instance.set(4,num(props['decades'],1,12,integer=True))
    for k,j in [('major_steps',5),('minor_steps',6)]:
        if k in props:instance.set(j,num(props[k],1,100,integer=True))
    if 'show_minimum' in props:style.set(31,int(flag(props['show_minimum'])))
    if DIGITS&props.keys():number_settings(instance,props)
    for k,j,l in [('major_grid',28,17),('minor_grid',33,23)]:
        if k in props:paint_line(style,j,l,props[k])
    if 'major_shadow' in props:simple_shadow(style,15,props['major_shadow'])
    if 'ticks' in props:
        position=TICKS.index(enum(props['ticks'],TICKS))
        style.set(30,int(position!=0))
        if position:style.set(37,position)

