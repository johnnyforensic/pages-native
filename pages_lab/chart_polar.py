# SPDX-License-Identifier: MPL-2.0
"""Native donut and pie label, shadow and geometry controls."""
from .chart_series import FORMATS,name,number_format
from .cell_styles import _describe_rgb,_describe_fill,_paint,_rgb
from .effects import shadow
from . import line_ends
from .util import require,enum,fields,flag,num
from .wire import scalar,Message

DONUT={'title_position','inner_radius','rotation','segments','leader_type','shadow'}
PLOT={'rotation','segments','leader_type','shadow'}
DATA={'format','decimals','thousands_separator','prefix','suffix'}
DEFAULT_SHADOW=dict(color='#000000',angle=45,offset=6,blur=10,opacity=.75)


def wedge_fill(m):
    if m.get(1):
        alpha=scalar(m.sub(1).get(6))
        if alpha!=1:
            return dict(type='solid',color=_describe_rgb(m.sub(1).put(6,1,5)),opacity=alpha)
    return _describe_fill(m)


def fill_data(value):
    if isinstance(value,dict) and value.get('type')=='solid':
        keys={'type','color','opacity'}
        fields(value,keys,keys)
        return Message().put(1,_rgb(value['color']).put(6,num(value['opacity'],0,1),5))
    return _paint(value)


def outline(m):
    from .chart_format import describe_stroke
    visible=m.sub(6).get(1)!=2
    return describe_stroke(m if visible else m.within((6,),lambda d:d.put(1,1)),visible)


def outline_data(values):
    from .chart_format import stroke_data
    stroke=stroke_data(values)
    if flag(values['visible']):return stroke
    require(values['pattern']=='solid','choose a visible border for a dash pattern')
    return stroke.within((6,),lambda d:d.put(1,2))


def appearance(style,spec):
    from .chart_axis import simple_shadow
    if 'fill' in spec:
        old=style.sub(17)
        require(fill_data(wedge_fill(old)).raw==old.raw,'preserve an unfamiliar wedge fill')
        style.set(17,fill_data(spec['fill']))
    if 'border' in spec:
        values=spec['border']
        fields(values,{'visible','width','color','pattern'})
        old=outline(style.sub(52))
        require(values and outline_data(old).raw==style.get(52),'preserve an unfamiliar wedge border')
        target={**old,**values}
        if not target['visible']:
            require(set(values)=={'visible'},'enable the wedge border before styling')
            target['pattern']='solid'
        style.set(52,outline_data(target))
    if 'shadow' in spec:simple_shadow(style,43,spec['shadow'])


def segment(style,settings,plan):
    from .chart_format import describe_stroke
    donut=plan.kind=='donut'
    base=50+50*scalar(plan.settings.get(27)) if donut else 67
    n=settings.sub(22)
    count=n.get(2,0)
    digits=None if count==253 else count
    dist=scalar(settings.get(147 if donut else 16))
    if dist is None:dist=base
    line=describe_stroke(style.sub(128),settings.get(102,2))
    line.update(left_end=line_ends.describe(style.get(129)),right_end=line_ends.describe(style.get(130)))
    result=dict(names=bool(settings.get(31)),values=bool(settings.get(44,1)),distance=dist,
                leader=line,format=name(FORMATS,(settings.get(24,4),n.get(1,258))),
                decimals=digits,thousands_separator=bool(n.get(5,1)),
                prefix=n.string(10000,''),suffix=n.string(10001,''))
    if not donut:
        result.update(separation=round(scalar(settings.get(63,0))*100,5),
                      fill=wedge_fill(style.sub(17)),border=outline(style.sub(52)),
                      shadow=bool(style.sub(43).fields))
    return result


def shadow_options(m):
    if not m.fields:return None
    require(m.get(7)==0 and m.get(6)==1,'other chart shadow kind')
    return dict(angle=(-scalar(m.get(2)))%360,offset=scalar(m.get(3)),blur=m.get(4),
                opacity=scalar(m.get(5)),color=_describe_rgb(m.sub(1)))


def describe(plan):
    from .chart_format import percent
    options=plan.settings
    result=dict(rotation=scalar(options.get(19)),leader_type='angled' if options.get(111) else 'straight')
    if plan.kind=='donut':
        result.update(title_position='center' if options.get(28) else 'top',inner_radius=percent(options.get(27)))
    result['segments']={str(i+1):segment(s,a,plan) for i,(s,a) in plan.by_index.items()}
    result['shadow']=describe_shadow(plan)
    return result


def describe_shadow(plan,slot=43,*,group=True):
    shadows=[s.get(slot,b'') for s,_ in plan.by_index.values()]
    if len(set(shadows))>1:return dict(mode='mixed')
    m=Message(shadows[0])
    if not m.fields:return dict(mode='none',**DEFAULT_SHADOW)
    mode=('grouped' if plan.style.get(13) else 'individual') if group else 'on'
    return dict(mode=mode,**shadow_options(m))


def apply_segment(style,settings,spec,plan):
    from .chart_format import paint_line
    fields(spec,DATA|{'names','values','distance','leader'}|({'separation','fill','shadow','border'} if plan.kind=='pie' else set()))
    if plan.kind=='pie':appearance(style,spec)
    if 'separation' in spec:
        percent=num(spec['separation'],0,100,integer=True)
        prior=scalar(settings.get(63,0))
        step=percent-round(prior*100)
        # One-point stepper changes accumulate the previous 32-bit value.
        # Entering an absolute percentage can differ by one ULP.
        ratio=prior+step/100 if abs(step)==1 and abs(prior*100-round(prior*100))<1e-5 else percent/100
        settings.set(63,ratio if 0<percent<100 else percent/100,5)
    require(spec,'specify a segment property')
    for k,n in [('names',31),('values',44)]:
        if k in spec:settings.set(n,int(flag(spec[k])))
    if 'distance' in spec:
        x=num(spec['distance'],0,150)
        settings.set(16,x,5)
        settings.set(147,x,5)
    if 'leader' in spec:
        values=spec['leader']
        fields(values,{'visible','width','color','pattern','left_end','right_end'})
        for k,slot in [('left_end',129),('right_end',130)]:
            if k in values:style.set(slot,line_ends.endpoint(style.get(slot),values[k]))
        require(values,'specify a leader setting')
        if 'visible' in values:settings.set(102,2 if flag(values['visible']) else 0)
        stroke={k:v for k,v in values.items() if k in {'width','color','pattern'}}
        if stroke:paint_line(style,None,128,stroke)
    if DATA&spec.keys():number_format(settings,{k:v for k,v in spec.items() if k in DATA},segment=True)


def update_shadow(plan,changes,slot=43,*,group=True):
    fields(changes,{'mode',*DEFAULT_SHADOW})
    old=describe_shadow(plan,slot,group=group)
    require(changes and old['mode']!='mixed','choose a uniform shadow')
    desired={**old,**changes}
    mode=enum(desired.pop('mode'),('none','individual','grouped') if group else ('none','on'))
    require(mode!='none' or len(changes)==1,'enable a shadow before styling it')
    require(mode!='none' or 'mode' in changes,'enable a shadow before styling it')
    for s,_ in plan.by_index.values():
        current=s.sub(slot)
        if current.fields:
            require(shadow(shadow_options(current)).raw==current.raw,'unsupported chart shadow')
        s.set(slot,shadow(desired) if mode!='none' else b'')
    if group:plan.style.set(13,int(mode=='grouped'))


def maximum(plan):
    return max(scalar(a.get(63,0)) for _,a in plan.by_index.values())


def resize(plan,old,new):
    """Pages rounds the *radius* down, then the expanded diameter up.

    Preserve the single-precision previous setting. A 357 pt pie at 5%
    becomes 359 pt at 6% because the recovered radius is just below 170.
    A new chart instead takes the requested final outer frame.
    """
    if plan.tx.created or new==old:return
    from math import floor
    from .graphics import geometry
    from .read import doc_settings,frame_of
    from .util import box_of
    g=plan.draw.sub(1)
    x,y,w,h=frame_of(plan.draw)
    require(w==h and g.get(3)==3 and not scalar(g.get(4)) and
            not plan.draw.rid(2) and plan.draw.sub(3).get(1)==5 and
            all(plan.getter(plan.draw.rid(k)).kind==3097 for k in (10,11)),
            'resize only an unrotated fixed square pie without an object title or caption')
    percent=round(new*100)
    require(abs(percent-new*100)<.00001 and 0<=old<=1 and 0<=percent<=100,
            'use whole percentages for wedge separation')
    diameter=(2*floor(w/2/(1+old))*(100+percent)+99)//100
    require(diameter>=130,'insufficient plot area after wedge separation')
    box=[x+(w-diameter)/2,y+(w-diameter)/2,diameter,diameter]
    box_of(box,doc_settings(plan.tx.d)['size'])
    plan.draw=plan.draw.put(1,geometry(g,box))


def update(plan,spec):
    options=plan.settings
    if 'inner_radius' in spec:
        old=scalar(options.get(27))
        ratio=num(spec['inner_radius'],10,90)/100
        options.set(27,ratio,5)
        # Pages stores explicit defaults on some series. Preserve a manual
        # distance, and leave implicit defaults absent on the other segments.
        for s,a in plan.by_index.values():
            if a.get(147) is not None and abs(scalar(a.get(147))-50*(1+old))<.0001:
                a.set(16,50*(1+ratio),5)
                a.set(147,50*(1+ratio),5)
    if 'title_position' in spec:
        options.set(28,int(enum(spec['title_position'],('center','top'))=='center'))
    if 'rotation' in spec:options.set(19,num(spec['rotation'],0,359),5)
    if 'leader_type' in spec:
        options.set(111,int(enum(spec['leader_type'],('straight','angled'))=='angled'))
    if 'shadow' in spec:update_shadow(plan,spec['shadow'])
    if 'segments' in spec:
        items=spec['segments']
        old=maximum(plan)
        fields(items,{'all',*(str(i+1) for i in plan.by_index)})
        require(items and ('all' not in items or len(items)==1),'choose all or individual segments')
        for i,(s,a) in plan.by_index.items():
            if 'all' in items or str(i+1) in items:
                apply_segment(s,a,items.get('all',items.get(str(i+1))),plan)
        if plan.kind=='pie':resize(plan,old,maximum(plan))

