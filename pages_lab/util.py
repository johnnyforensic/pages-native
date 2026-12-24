# SPDX-License-Identifier: MPL-2.0
"""Small validators shared by reading, authoring and editing."""
from __future__ import annotations
from pathlib import Path
import json
import math
import re
from .wire import FormatError, Message, field

def require(condition, message):
    if not condition:
        raise FormatError(message)

def unique_dict(items):
    obj={}
    for key,val in items:
        require(key not in obj, f"duplicate JSON key {key!r}")
        obj[key]=val
    return obj

def finite(value):
    num=float(value)
    require(math.isfinite(num),"use a finite number")
    return num

def load(path):
    from .snapshot import regular
    with regular(Path(path)) as f:
        data=f.read(16*1024**2+1)
    require(len(data)<=16*1024**2,"specification exceeds 16 MiB")
    return json.loads(data.decode('utf-8'),object_pairs_hook=unique_dict,
                      parse_constant=finite,parse_float=finite)

def dump(obj):
    return (json.dumps(obj,ensure_ascii=False,allow_nan=False,indent=2)+'\n').encode('utf-8')

def fields(obj,allowed,required=()):
    require(isinstance(obj,dict),'expected a JSON object')
    extra=set(obj)-set(allowed)
    missing=set(required)-obj.keys()
    require(not extra, f"unsupported fields {sorted(extra)}")
    require(not missing, f"missing fields {sorted(missing)}")
    return obj

def num(n,low,high,*,integer=False):
    require((type(n) is int or (not integer and type(n) is float))
            and low<=n<=high and math.isfinite(n),
            f"expected {'an integer' if integer else 'a number'} from {low} to {high}")
    return n

def flag(value):
    require(type(value) is bool,"expected true or false")
    return value

def enum(value,allowed):
    require(isinstance(value,str) and value in allowed, f"choose one of {sorted(allowed)}")
    return value

def string(value,*,allow_empty=False,multiline=False,limit=100000,soft=False):
    require(isinstance(value,str) and (allow_empty or bool(value)) and len(value)<=limit,
            f"expected a string of at most {limit} characters")
    require(not any((ord(c)<32 and c!='\t' and not (c=='\n' and multiline)) or
                    0xD800<=ord(c)<=0xDFFF or (c=='\u2028' and not soft) or c in '\u2029\ufffc\ufffe\uffff'
                    for c in value),"use plain text without object markers or control characters")
    return value

def bindings(items):
    result={}
    for raw in items:
        key,sep,path=raw.partition('=')
        require(sep and re.fullmatch(r'[a-zA-Z][A-Za-z0-9._-]{0,63}',key) and path and key not in result,
                'use a distinct --asset NAME=LOCAL_PATH for every input')
        result[key]=Path(path)
    return result

def rgb(value):
    require(isinstance(value,str) and re.fullmatch(r'#[a-f0-9A-F]{6}',value),'use #RRGGBB')
    return tuple(x/255 for x in bytes.fromhex(value[1:]))

def paint(value):
    m=Message(field(1,1))
    for n,component in enumerate(rgb(value),3):
        m=m.put(n,component,5)
    return m.put(6,1.0,5).put(12,1).put(13,1.,5)

def pair_of(values,w,h):
    require(isinstance(values,list) and len(values)==2,'expected [x,y]')
    return [num(values[0],0,w),num(values[1],0,h)]

def box_of(value,canvas):
    require(isinstance(value,list) and len(value)==4,'use [left, top, width, height] in points')
    x,y=pair_of(value[:2],*canvas)
    w,h=pair_of(value[2:],*canvas)
    require(min(w,h)>0 and x+w<=canvas[0]+0.001 and y+h<=canvas[1]+0.001,
            'box is empty or crosses a page edge')
    return (x,y,w,h)
