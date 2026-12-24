# SPDX-License-Identifier: MPL-2.0
"""Blank chart style groups and local color sets. Never edit a group in place."""
from functools import lru_cache
from .graph import source_records
from .util import enum,num,require
from .wire import Message,ref

SET_NAMES=('Blue Green','Spectrum','Classic','Showroom','Blue','Green',
           'Jade','Blue Violet','Gray','Brown','Earth Tone','Mid Century')
ROOTS=tuple(1731912+44*i for i in range(6))
THEME_MAP={9:1,11:2,13:3,15:4,17:5,20:6}
COLOR_KEY='|TSCHColorFillSet'


def family(get,q,strict=False):
    k=q.rid(4)
    root=get(k)
    if root and root.kind==5020 and k in ROOTS:
        tag=ROOTS.index(k)
        chart=get(root.body.rid(1))
        if chart and chart.body.sub(1).string(2)==f'chart-{tag}-chart':
            if strict:
                require(q.refs(17)==root.body.refs(5) and q.refs(11)==root.body.refs(2)
                        and q.sub(10005).rid(3)==root.body.sub(10000).rid(1),
                        'mixed chart style group')
            return tag+1
    require(not strict,'use a measured Blank chart style')
    return None


def reset(plan,target):
    """Use the exact linked preset including dormant styles, retaining live settings."""
    from .chart_format import overrides,Plot
    require(plan.kind=='pie','use Pages for unmeasured style resets')
    q=plan.q
    key=ROOTS[num(target,1,6,integer=True)-1]
    base=plan.getter(key)
    expected=source_records('layout.template')
    require(base and base.kind==5020 and [len(base.body.all(k)) for k in range(1,7)]==[1,1,2,1,6,30],
            'incomplete chart preset')
    # Keep the old records in the stylesheet. Reject any unknown local overrides
    # or custom roots for which this explicit visual reset has not been measured.
    for k in {key,q.rid(4)}:
        theme=plan.getter(k).body
        for index in (1,2,3,4,5,6):
            for i in theme.refs(index):
                value=plan.getter(i)
                require(i in expected and value and value.kind==expected[i].kind
                        and value.body.raw==expected[i].body.raw,'preserve custom theme definitions')
    require(all(f.n in {13,14,8} for f in plan.style.current.fields),'unmeasured plot style override')
    for s in style_slots(plan).values():
        require(all(f.n in {17,43,52,128,129,130} for f in s.current.fields),
                'unmeasured pie style override')
    for n in (13,15):
        require(q.refs(n)==plan.getter(q.rid(4)).body.refs(THEME_MAP[n]),
                'preserve unmeasured axis overrides')
    q=q.put(4,ref(key))
    for link,slot in THEME_MAP.items():q=q.replace(link,base.body.all(slot))
    q=q.put(18,overrides({})).put(10005,q.sub(10005).put(3,base.body.sub(10000).get(1)))
    Plot.__init__(plan,plan.getter,q,plan.kind,writing=True)
    require(plan.preset==target,'style assignment failed')


def style_slots(plot):
    return {**{i:s for i,(s,_) in plot.by_index.items()},**plot.spares}


@lru_cache(maxsize=len(SET_NAMES))
def colors(label):
    from .chart_format import override_map
    index=SET_NAMES.index(enum(label,SET_NAMES))
    name=f"{784+index}-pie-{label.lower().replace(' ','-')}.pages"
    data=source_records(name)
    chart,=(r for r in data.values() if r.kind==5021)
    q=chart.body.sub(10000)
    ids=override_map(q,18)
    require(q.string(10004)==label+COLOR_KEY and list(ids)==list(range(6)),
            'unexpected chart swatch control')
    return tuple(data[i].body.sub(10000).get(17) for i in ids.values())


def history(plot):
    label=plot.q.string(10004)
    if not label:return None
    return label.removesuffix(COLOR_KEY)


def current(plot):
    slot=style_slots(plot)
    active={i:s.current.get(17) for i,s in slot.items() if s.current.get(17)}
    if not active:return None
    label=history(plot)
    if label not in SET_NAMES or set(active)!=set(range(6)):return 'custom'
    return label if tuple(active[i] for i in range(6))==colors(label) else 'custom'


def apply(plan,label):
    from .chart_format import Style,ordered
    require(plan.kind=='pie' and len(plan.by_index)<=6,'choose one to six pie wedges for color sets')
    require(current(plan)!='custom','preserve unrecognized local fills')
    palette=plan.q.refs(17)
    for i,value in enumerate(colors(label)):
        if i not in plan.by_index and i not in plan.spares:
            plan.spares[i]=Style(plan.getter,palette[i],5028,
                    f'chart-{plan.preset-1}-series_{i}',root=palette[i])
        style_slots(plan)[i].set(17,value)
    plan.q=ordered(plan.q.put(10004,label+COLOR_KEY))
    require(current(plan)==label,'local color set differs')

