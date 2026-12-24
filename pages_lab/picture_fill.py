# SPDX-License-Identifier: MPL-2.0
"""Picture fills in shape styles (2025). Keep graphic resources on the style component."""
from __future__ import annotations
from .wire import Message, ref, field
from .drawing import point
from .util import require,fields,enum,num,paint

# The mode labels follow the shared iWork structure. Only 1, 2 and 3
# occur in the Pages template controls that define the authoring subset.
MODES={0:'natural',1:'stretch',2:'tile',3:'fill',4:'fit'}


def is_picture(value):
    return isinstance(value,dict) and value.get('type')=='image'


def describe(m):
    from .read import color,pair
    result=dict(technique=m.get(2),mode_hint=MODES.get(m.get(2),'unknown'),
                size=pair(m.sub(4)),image=m.rid(6),auxiliary_flag=m.get(8))
    if m.get(3):result['tint']=color(m.sub(3))
    if m.get(7):result['original']=m.rid(7)
    if m.get(9):result['auxiliary_color']=color(m.sub(9))
    extra=sorted({f.n for f in m.fields}-{2,3,4,6,7,8,9})
    if extra:result['unmodeled_fields']=extra
    return result


def encode(code,size,aid,auxiliary,shade=None):
    body=Message().put(2,code)
    if shade is not None:body=body.put(3,shade)
    body=body.put(4,point(*size)).put(6,ref(aid)).put(8,1).put(9,auxiliary)
    return Message(field(3,body))


def build(value,assets):
    fields(value,{'type','asset','mode','auxiliary_color','tint'},{'type','asset','mode'})
    require(is_picture(value),'expected an image fill')
    technique=enum(value['mode'],('stretch','tile','fill'))
    code=next(i for i,v in MODES.items() if v==technique)
    shade=None
    if 'tint' in value:
        require(code==2,'use the tested tint layout with a tiled image')
        tint=fields(value['tint'],{'color','opacity'},{'color','opacity'})
        shade=paint(tint['color']).put(6,num(tint['opacity'],0,1),5)
    aid,im=assets.get(value['asset'])
    # The native field 9 color is preserved independently of the optional tint.
    color=paint(value.get('auxiliary_color','#FFFFFF'))
    return encode(code,im.size,aid,color,shade),[aid]


def checked(style):
    """Rebuild the known subset exactly before accepting a style for copy-on-write."""
    from .read import pair
    require(style.kind==2025,'expected a 2025 graphic style')
    fill=style.body.sub(1,11,1)
    body=fill.sub(3)
    size=pair(body.sub(4))
    resource=body.rid(6)
    require(body.get(2) in (1,2,3) and resource and style.infos[0].packed(6)==[resource]
            and all(v and 0<v<=32768 for v in size) and body.get(9)
            and (not body.get(3) or body.get(2)==2),'unmodeled picture fill')
    generated=encode(body.get(2),size,resource,body.get(9),body.get(3))
    require(bytes(generated)==bytes(fill),'unmodeled graphic fill fields')
    return [resource]
