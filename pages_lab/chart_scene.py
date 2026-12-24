# SPDX-License-Identifier: MPL-2.0
"""Three-dimensional column settings, lighting, camera and series shadows.

Pages' depth slider fits the 3D plot into a new drawing frame. Direct changes
fix the existing frame, preserving independent X and Y geometry and scale.
"""
from functools import lru_cache
from . import chart_polar,chart_axis
from .effects import shadow
from .graph import source_records
from .wire import Message,scalar
from .util import enum,fields,require,num

PRESETS=('Soft Light','Soft Fill','Medium Center','Default','Medium Right','Medium Left','Glossy')
OPTIONS={'scene','shadow','column_gap','group_gap','value_axis','category_axis','series',
         'show_title','title','legend','text'}
SHAPES={'rectangle':0,'cylinder':1}
AXIS={'show_title','title','major_grid'}
CATEGORY=AXIS|{'series_names','interval'}
VALUE=AXIS|{'minimum','maximum','major_steps','show_minimum','scale','decades'}|chart_axis.DIGITS


@lru_cache(maxsize=len(PRESETS))
def lighting(name):
    i=PRESETS.index(enum(name,PRESETS))
    if not i:data=source_records('layout.template')[1731869].body.sub(10000,4)
    else:
        data=source_records(f"{836+i}-scene-{name.lower().replace(' ','-')}.pages")
        c,=(x for x in data.values() if x.kind==5021)
        data=data[c.body.sub(10000).rid(9)].body.sub(10000,4)
    require(data.string(1)==name and data.all(2),'missing lights')
    return data.raw


def depth_value(m):
    x,y,z,default=(scalar(m.get(i)) for i in (1,2,3,4))
    require(min(x,y,z,default)>0,'invalid scene dimensions')
    return round((1.5*z/x-.25)/.035,5)


def scene(plan):
    from .chart_series import name
    s=plan.settings
    rotation=s.sub(4)
    x,y=(scalar(rotation.get(k)) for k in (1,2))
    light=plan.style.sub(4).string(1)
    if light not in PRESETS or lighting(light)!=plan.style.get(4):light='custom'
    return dict(x=x,y=y,lighting=light,shape=name(SHAPES,s.get(1)),depth=depth_value(s.sub(7)))


def shadows(plan):
    info=chart_polar.describe_shadow(plan,32,group=False)
    if info['mode']=='none':
        style=plan.by_index[0][0]
        info.update(chart_polar.shadow_options(style.base.sub(32)) or {})
    return info


def update_shadow(plan,target):
    fields(target,{'mode','angle','blur','opacity'})
    old=shadows(plan)
    require(target and old['mode']!='mixed' and old['offset']==0 and old['color']=='#000000',
            'use Pages for a nonstandard scene shadow')
    values={**old,**target}
    mode=enum(values.pop('mode'),('none','on'))
    require(mode=='on' or set(target)=={'mode'},'enable the scene shadow before styling it')
    for s,_ in plan.by_index.values():
        m=s.sub(32)
        if m.fields:require(m.raw==shadow(chart_polar.shadow_options(m)).raw,'unknown scene shadow')
        s.set(32,b'' if mode=='none' else shadow(values))


def update(plan,data):
    from .chart_format import assert_unique
    if 'shadow' in data:update_shadow(plan,data['shadow'])
    if 'scene' not in data:return
    opts=data['scene']
    fields(opts,{'x','y','shape','lighting','depth'})
    require(opts,'select a 3D scene property')
    s=plan.settings
    if 'lighting' in opts:
        require(scene(plan)['lighting']!='custom','preserve the custom lighting')
        plan.style.set(4,lighting(opts['lighting']))
    if 'shape' in opts:s.set(1,SHAPES[enum(opts['shape'],SHAPES)])
    rot=s.sub(4)
    assert_unique(rot)
    for k,n,limit in [('x',1,90),('y',2,180)]:
        if k in opts:
            require(len(rot.all(n))==1 and len(rot.get(n))==4,'missing rotation')
            rot=rot.put(n,num(opts[k],-limit,limit),5)
    if 'x' in opts or 'y' in opts:s.set(4,rot)
    if 'depth' in opts:
        require(s.get(1)==0,'set the depth only on rectangular columns')
        m=s.sub(7)
        require([(f.n,f.wire) for f in m.fields]==[(i,5) for i in (1,2,3,4)],
                'unknown scene sizing')
        value=num(opts['depth'],0,100)
        target=scalar(m.get(1))*(.25+.035*value)/1.5
        size=m.put(3,target,5)
        require(abs(depth_value(size)-value)<.0001,'depth conversion failed')
        s.set(7,size)


def axis(style,instance,category):
    original=chart_axis.describe(style,instance,category)
    data={k:v for k,v in original.items() if k in (CATEGORY if category else VALUE)}
    data['major_grid']=chart_polar.outline(style.sub(3 if category else 4))
    return data


def edit_axis(style,instance,changes,plot,category):
    fields(changes,CATEGORY if category else VALUE)
    require(changes,'choose one axis property')
    rest={k:v for k,v in changes.items() if k!='major_grid'}
    if rest:chart_axis.update(style,instance,rest,plot,category)
    if 'major_grid' in changes:
        key=3 if category else 4
        opts=changes['major_grid']
        fields(opts,{'visible','color','width','pattern'})
        old=chart_polar.outline(style.sub(key))
        require(opts and chart_polar.outline_data(old).raw==style.get(key),'unsupported 3D grid')
        values={**old,**opts}
        if not values['visible']:
            require(set(opts)=={'visible'},'enable a grid before styling it')
            values['pattern']='solid'
        style.set(key,chart_polar.outline_data(values))

