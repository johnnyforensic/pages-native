# SPDX-License-Identifier: MPL-2.0
"""Chart series settings in the Blank family. Native controls 657–691 and 723–746.

The sparse series style is a child of the palette entry. The numeric overrides
are settings owned by just one plot, not attributes of its embedded data grid.
"""
from .util import enum,fields,flag,num,require,string
from .wire import Message,field,scalar

POSITIONS={'middle':0,'top':4,'outside':6,'bottom':8}
LINE_POSITIONS={'center':0,'above':4,'below':8,'left':16,'right':32,'above_left':20,
                'above_right':36,'below_left':24,'below_right':40}
SYMBOLS=('none','circle','triangle','inverted_triangle','square','diamond')
LINES={'straight':1,'curved':2}
FORMATS={'number':(2,256),'currency':(3,257),'percentage':(4,258),
         'scientific':(5,259),'fraction':(8,262)}
MODELS=('none','linear','logarithmic','polynomial','power','exponential','moving_average')
SIDES=('none','both','positive','negative')
CALCULATIONS=('unused','fixed','percentage','standard_deviation','standard_error')


def name(values,n):
    if isinstance(values,dict):
        return next((k for k,x in values.items() if x==n),'other')
    return values[n] if type(n) is int and 0<=n<len(values) else 'other'


def label_fields(kind):
    if kind=='line':return 42,91,LINE_POSITIONS
    if kind=='radar':return 162,185,LINE_POSITIONS
    return 39,88,POSITIONS


def describe(style,settings,kind):
    fmt=settings.sub(21)
    fmt_type=(settings.get(23,2),fmt.get(1,256))
    digits=fmt.get(2,253)
    show,position,positions=label_fields(kind)
    labels=dict(visible=bool(settings.get(show)),format=name(FORMATS,fmt_type),
                position=name(positions,style.get(position)),auto_fit=not style.get(100,0),
                decimals=None if digits==253 else digits,thousands_separator=bool(fmt.get(5,1)),
                prefix=fmt.string(10000,''),suffix=fmt.string(10001,''))
    if fmt.get(3):labels['currency']=fmt.string(3)
    if kind=='radar':
        from .chart_radar import properties
        return properties(style,settings,labels)
    if kind=='3d-column':
        labels.pop('auto_fit')
        return dict(labels=labels)
    trend=dict(type=name(MODELS,settings.get(62,0)),equation=bool(settings.get(59)),
               r_squared=bool(settings.get(61)),show_name=bool(settings.get(60)),
               name=settings.text(54,''),order=settings.get(55,2),period=settings.get(56,2))
    bars=dict(direction=name(SIDES,settings.get(10,0)),
              calculation=name(CALCULATIONS,settings.get(14,1)),
              fixed=scalar(settings.get(6,10)),percentage=scalar(settings.get(8)),
              deviations=scalar(settings.get(12)),auto_fit=not style.get(98,0))
    result=dict(labels=labels,trendline=trend,error_bars=bars)
    if kind=='line':
        size=scalar(style.get(71))
        result.update(symbol=name(SYMBOLS,settings.get(48,1)) if settings.get(33) else 'none',
                      symbol_size=None if size is None or size>1e37 else size,
                      line=name(LINES,settings.get(18,1)))
    return result


def number_format(settings,props,*,segment=False):
    m=settings.current
    native,kind,compat=(22,24,99) if segment else (21,23,98)
    default,code=(4,258) if segment else (2,256)
    old=m.sub(native)
    require(m.get(native)==m.get(compat) and all(f.n in (1,2,3,4,5,6,11,10000,10001) for f in old.fields)
            and len(set(f.n for f in old.fields))==len(old.fields)
            and old.get(4,0)==0 and old.get(6,0)==0 and old.string(3,'USD')=='USD'
            and old.get(11,4294967293)==4294967293,'edit custom data formats in Pages')
    current=name(FORMATS,(m.get(kind,default),old.get(1,code)))
    require(current!='other','unknown native series format')
    fmt=enum(props.get('format',current),FORMATS)
    if fmt=='number' and set(props)=={'format'} and current=='number':return
    code,ftype=FORMATS[fmt]
    data=Message(field(1,ftype))
    if fmt=='fraction':
        require(not {'decimals','thousands_separator'} & props.keys(),
                'fraction uses its native denominator precision')
        data=data.put(11,4294967293)
    else:
        places=props.get('decimals',old.get(2,0 if segment else None))
        if 'decimals' not in props and places==253:places=None
        places=253 if places is None else num(places,0,10,integer=True)
        if fmt=='currency' and places==253:places=2
        data=data.put(2,places)
        if fmt=='currency':data=data.put(3,'USD')
        grouping=flag(props.get('thousands_separator',bool(old.get(5,int(fmt!='scientific')))))
        data=data.put(4,0).put(5,int(grouping))
        if fmt=='currency':data=data.put(6,0)
    for key,k in [('prefix',10000),('suffix',10001)]:
        v=string(props.get(key,old.string(k,'')),allow_empty=True,limit=32)
        if v:data=data.put(k,v)
    settings.set(native,data)
    settings.set(kind,code)
    settings.set(compat,data)


def labels(style,settings,props,kind):
    show,position,positions=label_fields(kind)
    fmt={'format','decimals','thousands_separator','prefix','suffix'}
    fields(props,fmt|{'visible','auto_fit','position'})
    require(props,'choose at least one label setting')
    if 'visible' in props:settings.set(show,int(flag(props['visible'])))
    if 'auto_fit' in props:style.set(100,int(not flag(props['auto_fit'])))
    if 'position' in props:style.set(position,positions[enum(props['position'],positions)])
    if fmt&props.keys():number_format(settings,{k:v for k,v in props.items() if k in fmt})


def trendline(settings,props,values):
    flags={'equation':59,'r_squared':61,'show_name':60}
    fields(props,{*flags,'type','name','order','period'})
    require(props,'choose at least one trendline setting')
    old=settings.current
    require(bool(old.get(37))==bool(old.get(62)),'unrecognized trendline state')
    model=enum(props.get('type',name(MODELS,old.get(62,0))),MODELS)
    if 'type' in props:
        settings.set(37,int(model!='none'))
        settings.set(62,MODELS.index(model))
    for key,k in flags.items():
        if key in props:settings.set(k,int(flag(props[key])))
    if 'name' in props:
        label=string(props['name'],limit=128,allow_empty=True)
        settings.set(54,label or None)
    if 'order' in props:
        require(model=='polynomial','order applies to polynomial fits')
        settings.set(55,num(props['order'],2,min(6,len(values)-1),integer=True))
    if 'period' in props:
        require(model=='moving_average','period applies to moving averages')
        settings.set(56,num(props['period'],2,len(values)-1,integer=True))
    check_trend(settings.current,values)
    if model=='moving_average':
        require(not any(props.get(k) for k in ('equation','r_squared')),
                'Pages hides equation and R-squared on moving averages')


def check_trend(m,values):
    model=enum(name(MODELS,m.get(62,0)),MODELS)
    if model=='none':return
    require(len(values)>=2,'fit at least two values per series')
    if model in ('power','exponential'):
        require(min(values)>0,'power and exponential fits require positive data')
    if model=='polynomial':num(m.get(55,2),2,min(6,len(values)-1),integer=True)
    if model=='moving_average':num(m.get(56,2),2,len(values)-1,integer=True)


def errors(style,settings,props):
    fields(props,{'direction','calculation','fixed','auto_fit','percentage','deviations'})
    require(props,'choose an error bar setting')
    if 'direction' in props:
        direction=SIDES.index(enum(props['direction'],SIDES))
        settings.set(10,direction)
        settings.set(27,int(bool(direction)))
    if 'calculation' in props:
        k=CALCULATIONS.index(enum(props['calculation'],CALCULATIONS[1:]))
        settings.set(14,k)
    if 'fixed' in props:
        require(settings.current.get(14,1)==1,'fixed range needs the fixed calculation')
        settings.set(6,num(props['fixed'],0,1e9),5)
    for key,j,setting,limit in [('percentage',8,2,100),('deviations',12,3,10)]:
        if key in props:
            require(settings.current.get(14,1)==setting,'choose the matching error calculation')
            settings.set(j,num(props[key],.01,limit),5)
    if 'auto_fit' in props:style.set(98,int(not flag(props['auto_fit'])))


def line_settings(style,settings,spec):
    if 'line' in spec:settings.set(18,LINES[enum(spec['line'],LINES)])
    if 'symbol' in spec:
        symbol=SYMBOLS.index(enum(spec['symbol'],SYMBOLS))
        settings.set(33,int(bool(symbol)))
        if symbol and symbol!=settings.get(48,1):settings.set(48,symbol)
    if 'symbol_size' in spec:
        size=spec['symbol_size']
        require(settings.get(33),'select a visible symbol before changing its size')
        style.set(71,None if size is None else num(size,1,64),5)


def apply(style,settings,spec,values,kind):
    if kind=='radar':
        from .chart_radar import apply as radar
        return radar(style,settings,spec)
    if kind=='3d-column':
        fields(spec,{'labels'},{'labels'})
        require(type(spec['labels']) is dict and 'auto_fit' not in spec['labels'],'choose a supported 3D label property')
        return labels(style,settings,spec['labels'],kind)
    keys={'labels','trendline','error_bars'}
    if kind=='line':keys.update(('symbol','symbol_size','line'))
    fields(spec,keys)
    if kind=='line':line_settings(style,settings,spec)
    require(spec,'choose series properties')
    if 'labels' in spec:labels(style,settings,spec['labels'],kind)
    if 'trendline' in spec:trendline(settings,spec['trendline'],values)
    if 'error_bars' in spec:errors(style,settings,spec['error_bars'])

