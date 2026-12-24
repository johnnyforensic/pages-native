# SPDX-License-Identifier: MPL-2.0
"""Exact Pages endpoint paths measured in the native line style picker.

The label alone does not describe a line end. Its cubic path, longitudinal
offset, transverse anchor and fill flag are part of the active vector geometry.
"""
from functools import lru_cache
from .graph import source_records
from .util import enum,require
from .wire import Message

NAMES=('simple_arrow','filled_circle','filled_diamond','open_arrow','filled_arrow',
       'filled_square','open_square','open_circle','inverted_arrow','line')


@lru_cache(maxsize=len(NAMES))
def geometry(key):
    from .chart_format import override_map
    index=NAMES.index(enum(key,NAMES))
    data=source_records(f"{764+index}-pie-{key.replace('_','-')}.pages")
    chart,=(r for r in data.values() if r.kind==5021)
    paths={data[i].body.sub(10000).get(130) for i in override_map(chart.body.sub(10000),18).values()}
    require(len(paths)==1,'ambiguous line-ending geometry')
    value,=paths
    require(value and Message(value).string(5)==key.replace('_',' '),'unexpected endpoint control')
    return value


def describe(value):
    if not value:return 'none'
    key=Message(value).string(5,'').replace(' ','_')
    return key if key in NAMES and value==geometry(key) else 'other'


def endpoint(old,target):
    require(describe(old)!='other','preserve the unrecognized line endpoint')
    if enum(target,('none',*NAMES))=='none':return None
    return geometry(target)

