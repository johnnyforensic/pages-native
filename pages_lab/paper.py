# SPDX-License-Identifier: MPL-2.0
"""Native paper identifiers and guarded, document-wide page resizing in points."""
from .read import resolve_style
from .util import fields,require,num,enum,box_of

# Tags observed in the installed Mac Pages template library. The IWA size is
# already oriented, even when the custom-paper identifier is the empty string.
PAPERS={
    'Letter':(612.,792.,'na-letter'), 'A4':(595.28,841.89,'iso-a4'),
    'A3':(842.,1191.,'iso-a3'), 'Tabloid':(792.,1224.,'tabloid'),
    'Trade Paperback':(396.,612.,'Trade Paperback'),
    'Postcard':(288.,432.,'Postcard'), 'Postcard ISO':(295.2,417.6,'Postcard ISO'),
    'Envelope 10':(297.,684.,'na-number-10-envelope'), 'DL':(311.81,623.62,'iso-designated'),
    'Books iPad':(768.24,1023.84,'Books iPad'),
}


def dimensions(paper,orientation):
    if isinstance(paper,list):
        require(len(paper)==2,'supply the short and long paper edges in points')
        w,h=(num(v,144,2880) for v in paper)
        require(w<=h,'list the short edge first and specify the orientation separately')
        tag=''
    else:w,h,tag=PAPERS[enum(paper,PAPERS)]
    landscape=enum(orientation,('portrait','landscape'))=='landscape'
    if landscape:w,h=h,w
    return w,h,int(landscape),tag


def write(root,settings):
    w,h,code,tag=dimensions(settings.get('paper','Letter'),settings.get('orientation','portrait'))
    doc=root.put(30,w,5).put(31,h,5).put(42,code).put(44,tag)
    return doc,w,h


def column_width(model,width):
    runs=model['stories'][model['document']['body_id']]['runs'].get('layout',[])
    require(runs and runs[0]['offset']==0,'inspect missing column settings in Pages')
    result=width
    for item in runs:
        settings=resolve_style(model['styles'],item.get('ref'))
        count=num(settings.get('columns'),1,10,integer=True)
        if settings.get('equal_width'):
            gap=0 if count==1 else num(settings.get('gap_fraction'),0,1)
            narrow=width*(1-(count-1)*gap)/count
        else:
            sizes=settings.get('width_fractions',[])
            gaps=settings.get('gap_fractions',[])
            require(len(sizes)==count and len(gaps)==count-1 and
                    abs(sum(num(v,0,1) for v in sizes+gaps)-1)<.0001,
                    'unrecognized uneven column widths')
            narrow=width*min(sizes)
        require(narrow>=54.999,'this would leave a column narrower than 55 points')
        result=min(result,narrow)
    return result


def check_layout(m,w,h):
    doc=m['document']
    require(doc['mode'] in ('flow','layout') and not doc['vertical'],
            'change vertical or unfamiliar documents in Pages')
    if doc['mode']=='flow':
        margins={k:num(v,0,500) for k,v in doc['margins'].items()}
        width=w-margins['left']-margins['right']
        height=h-margins['top']-margins['bottom']
        require(min(width,height)>=90,'insufficient body area')
        for region,edge in [('header','top'),('footer','bottom')]:
            if doc[region+'_enabled']:
                require(margins[region]+14<=margins[edge],'insufficient header/footer area')
        width=column_width(m,width)
    for oid,o in m['objects'].items():
        require(not o.get('locked') and 'thread_id' not in o and o.get('angle') in (None,0)
                and not ('title' in o or 'caption' in o),
                f'review locked, threaded, labeled or rotated object {oid} in Pages')
        if o['placement'] in ('fixed','template'):
            box_of(o['box'],(w,h))
        elif o['placement']=='inline':
            require(doc['mode']=='flow' and len(o['anchors'])==1 and
                    o['anchors'][0]['storage_id']==doc['body_id'] and
                    0<o['box'][2]<=width+.001 and 0<o['box'][3]<=height+.001,
                    f'check inline object {oid} against the new column dimensions')
        else:require(False,f'resize documents with {o["placement"]} objects in Pages')


def resize(editor,op):
    from .object_edit import recent
    fields(op,{'op','from','to'},{'from','to'})
    old=fields(op['from'],{'paper','orientation','size'},{'paper','orientation','size'})
    new=fields(op['to'],{'paper','orientation'},{'paper','orientation'})
    recent(editor.tx)
    doc=editor.model['document']
    root=editor.tx.current(1).body
    for n,wire in ((30,5),(31,5),(42,0),(44,2)):
        require([f.wire for f in root.fields if f.n==n]==[wire],'unsupported paper fields')
    require(isinstance(old['paper'],str) and old['paper']==doc['paper'] and
            enum(old['orientation'],('portrait','landscape'))==doc['orientation'] and
            isinstance(old['size'],list) and len(old['size'])==2 and
            all(abs(num(a,1,100000)-b)<.005 for a,b in zip(old['size'],doc['size'])),
            'current paper tag, orientation or dimensions differ')
    update,w,h=write(root,new)
    require(bytes(update)!=bytes(root),'paper size and orientation unchanged')
    check_layout(editor.model,w,h)
    editor.tx.update(1,update)
