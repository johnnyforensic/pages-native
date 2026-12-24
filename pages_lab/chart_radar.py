# SPDX-License-Identifier: MPL-2.0
"""Radar controls use distinct series fields and a radial category axis."""
from . import chart_axis,chart_polar,chart_series
from .util import fields,require,enum,flag,num
from .wire import scalar

OPTIONS={'title','legend','show_title','text','border','background','grid_shape','rotation',
         'value_axis','category_axis','series'}
CATEGORY={'distance','angle','extend','radial_lines','shadow','ticks','interval'}
ANGLES={1:'parallel',2:'perpendicular'}
STYLES=('stroke','fill','both')


def describe(plan):
    return dict(grid_shape='curved' if plan.style.get(29) else 'straight',
                rotation=scalar(plan.settings.get(29)))


def update(plan,opts):
    if 'grid_shape' in opts:
        plan.style.set(29,int(enum(opts['grid_shape'],('straight','curved'))=='curved'))
    if 'rotation' in opts:plan.settings.set(29,num(opts['rotation'],0,359),5)


def axis(style,instance,category):
    if not category:
        data=chart_axis.describe(style,instance)
        return {k:v for k,v in data.items() if k not in ('show_title','title')}
    from .chart_format import describe_stroke,percent
    return dict(angle=ANGLES.get(style.get(46),scalar(style.get(9))),interval=style.get(5),
                distance=percent(instance.get(23)),extend=bool(style.get(47)),
                radial_lines=describe_stroke(style.sub(16),style.get(44)),
                shadow=bool(style.sub(14).fields),
                ticks=chart_series.name(chart_axis.TICKS,style.get(36)) if style.get(29) else 'none')


def edit_axis(style,instance,props,plot,category):
    from .chart_format import paint_line
    fields(props,axis(style,instance,category))
    require(props,'supply at least one radar axis option')
    if not category:return chart_axis.update(style,instance,props,plot)
    if 'distance' in props:instance.set(23,num(props['distance'],0,100)/100,5)
    if 'extend' in props:style.set(47,int(flag(props['extend'])))
    if 'interval' in props:style.set(5,num(props['interval'],0,100,integer=True))
    if 'angle' in props:
        v=props['angle']
        if isinstance(v,str):
            style.set(46,1 if enum(v,('parallel','perpendicular'))=='parallel' else 2)
        else:
            angle=num(v,0,359,integer=True)
            require(angle in (0,45,90,270,315),'choose a native radar label angle')
            style.set(9,angle,5)
            # An explicit zero also requests the numeric reset seen after the
            # native parallel/perpendicular sequence. Do not add a mode to an
            # initial nonzero angle (897). Keep an existing numeric override.
            if not angle or style.get(46) is not None:style.set(46,0)
    if 'radial_lines' in props:
        opts=props['radial_lines']
        fields(opts,{'visible','width','color','pattern'})
        if not style.get(44) and opts.get('visible') is True:
            opts=dict({'pattern':'solid','width':1,'color':'#000000'},**opts)
        require(opts.get('visible',bool(style.get(44))) or set(opts)=={'visible'},
                'enable radial lines before styling them')
        paint_line(style,44,16,opts)
    if 'shadow' in props:chart_axis.simple_shadow(style,14,props['shadow'])
    if 'ticks' in props:
        code=chart_axis.TICKS.index(enum(props['ticks'],chart_axis.TICKS))
        style.set(29,int(bool(code)))
        if code:style.set(36,code)


def display(style):
    if style.get(188):return 'both'
    filled=bool(style.sub(165).fields)
    stroke=style.sub(172).sub(6).get(1)!=2
    if filled!=stroke:return 'fill' if filled else 'stroke'
    return 'custom'


def restyle(style,mode):
    """The combined style derives its fill from the line. The explicit
    half-opacity fill used by Fill Only is a separate, non-shared color.
    """
    enum(mode,STYLES)
    if display(style)==mode:return
    require(display(style)!='custom','use Pages to replace a custom radar series')
    current=style.sub(172)
    outline=chart_polar.outline(current)
    require(outline['pattern']=='solid' and chart_polar.outline_data(outline).raw==current.raw,
            'preserve custom radar strokes')
    tint=style.sub(172).sub(1).put(6,.5,5)
    fill=style.base.sub(165).put(1,tint)
    require(style.get(165) in (b'',style.base.get(165),fill.raw),'preserve the custom radar fill')
    style.set(165,fill if mode=='fill' else b'')
    style.set(172,chart_polar.outline_data(dict(outline,visible=mode!='fill')))
    style.set(188,int(mode=='both'))


def properties(style,settings,labels):
    size=scalar(style.get(181))
    return dict(labels=labels,appearance=display(style),
                symbol=chart_series.name(chart_series.SYMBOLS,settings.get(163,1))
                         if settings.get(160) else 'none',
                symbol_size=None if size is None or size>1e37 else size,
                line=chart_series.name(chart_series.LINES,settings.get(189,1)))


def apply(style,settings,opts):
    fields(opts,{'labels','symbol','symbol_size','line','appearance'})
    require(opts,'choose radar properties')
    if 'appearance' in opts:restyle(style,opts['appearance'])
    if 'line' in opts:settings.set(189,chart_series.LINES[enum(opts['line'],chart_series.LINES)])
    if 'symbol' in opts:
        code=chart_series.SYMBOLS.index(enum(opts['symbol'],chart_series.SYMBOLS))
        settings.set(160,int(bool(code)))
        settings.set(163,code)
    if 'symbol_size' in opts:
        size=opts['symbol_size']
        require(settings.get(160),'enable radar symbols first')
        style.set(181,None if size is None else num(size,1,64),5)
    if 'labels' in opts:chart_series.labels(style,settings,opts['labels'],'radar')

