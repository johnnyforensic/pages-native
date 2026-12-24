# SPDX-License-Identifier: MPL-2.0
"""Equal and individually sized Pages columns. Widths are fractions in storage."""
from .wire import Message,field,ref,scalar
from .util import require,fields,num
from .text import entries,units,plain,utf16slice,runs_for


def encode(cols,gap,width):
    if isinstance(cols,dict):
        fields(cols,{'widths','gaps'},{'widths','gaps'})
        require(gap is None,'do not mix width arrays with the equal-column gap')
        widths=cols['widths']
        gaps=cols['gaps']
        require(isinstance(widths,list) and 2<=len(widths)<=10 and isinstance(gaps,list)
                and len(gaps)+1==len(widths),'give one gap in points between each pair of columns')
        for w in widths:num(w,55,width)
        for g in gaps:num(g,0,width)
        require(abs(sum(widths)+sum(gaps)-width)<.005,
                f'column widths plus gutters must equal the available width ({width:.4f} pt)')
        value=Message().put(1,widths[0]/width,5)
        value=value.replace(2,[field(1,g/width,5)+field(2,w/width,5)
                               for g,w in zip(gaps,widths[1:],strict=True)])
        return Message().put(2,value),len(widths),min(widths)
    num(cols,1,10,integer=True)
    if cols==1:
        require(gap is None,'a single column has no gap')
        return None,1,width
    gap=.05 if gap is None else num(gap,0,.3)
    minimum=width*(1-(cols-1)*gap)/cols
    require(minimum>=55,'columns too narrow')
    return Message().put(1,field(1,cols)+field(2,gap,5)),cols,minimum


def describe(m):
    if m.get(2) is not None:
        values=m.sub(2)
        extra=list(map(Message,values.all(2)))
        return dict(columns=1+len(extra),equal_width=False,
                    width_fractions=[scalar(values.get(1))]+[scalar(x.get(2)) for x in extra],
                    gap_fractions=[scalar(x.get(1)) for x in extra])
    if m.get(1) is not None:
        return dict(columns=m.sub(1).get(1),equal_width=True,gap_fraction=scalar(m.sub(1).get(2)))
    return {}


def edit(editor,m,op):
    """Edit one existing layout run. Check the complete affected range."""
    from .read import MARGINS
    tx=editor.tx
    require(op['storage']=='body' and not editor.model['document']['vertical'],
            'choose horizontal, flowing body text')
    n=units(plain(m))
    at=num(op['at'],0,n,integer=True)
    end=num(op['end'],at,n,integer=True)
    old=num(op['from'],1,2**63-1,integer=True)
    rows=entries(m,12)
    require(rows and rows[0].get(1)==0 and all([f.n for f in row.fields]==[1,2] for row in rows),
            'unrecognized layout table')
    index=next((i for i,r in enumerate(rows) if r.get(1)==at),None)
    require(index is not None and rows[index].rid(2)==old and
            end==(rows[index+1].get(1) if index+1<len(rows) else n),
            'select the complete existing layout range by its UTF-16 start, exclusive end and style')
    doc=tx.current(1).body
    width=scalar(doc.get(30))-sum(scalar(doc.get(MARGINS[k])) for k in ('left','right'))
    value,cols,minimum=encode(op['columns'],op.get('gap'),width)
    if cols==1:
        require('\x0c' not in utf16slice(plain(m),at,end),'remove column breaks first in Pages')
    for pos,aid in runs_for(m,9):
        if at<=pos<end and aid:
            require(False,'review the inline content in this range in Pages')
    r=tx.current(old)
    require(r and r.kind==2024 and len(r.payloads)==1,'unsupported layout style')
    obj=r.body
    base=obj.sub(1)
    parent=base.rid(3)
    data=obj.sub(11)
    require(parent and base.get(4)==1 and base.rid(5)==tx.sheet and
            tx.d.body(parent,2024).sub(1).string(2)=='column-style-default'
            and r.infos[0].packed(5)==[parent] and not r.infos[0].packed(6)
            and all(x.n in (7,12) for x in data.fields) and data.get(12)==0,
            'unsupported native layout family')
    if data.get(7):
        layout=data.sub(7)
        require(len(layout.fields)==1 and layout.fields[0].n in (1,2) and
                all(f.n in (1,2) for f in layout.sub(layout.fields[0].n).fields) and
                all([f.n for f in Message(x).fields]==[1,2] for x in layout.sub(2).all(2)),
                'unknown column metadata')
    content=data.replace(7,[]) if value is None else data.put(7,value)
    require(bytes(content)!=bytes(data),'column settings unchanged')
    content=Message(b''.join(x.raw for x in sorted(content.fields,key=lambda x:x.n)))
    obj=obj.put(10,len(content.fields)).put(11,content)
    new=tx.add_style(2024,obj,[parent],proto=r,parent=parent)
    rows[index]=rows[index].put(2,ref(new))
    return m.put(12,m.sub(12).replace(1,rows))
