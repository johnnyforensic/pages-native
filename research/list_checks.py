# SPDX-License-Identifier: MPL-2.0
"""List changes measured against controlled saves on the same installation."""
from pages_lab.compare import compare
from pages_lab.snapshot import fingerprint
from pages_lab.util import require
from pages_lab.lists import FORMS
from .arrange import file
AT=[12,28,45,62,79,93]
BLUE=[3.419328038489766e-07,0.4624592661857605,0.7291367650032043]
RED=[0.9321255087852478,0.134829580783844,0.0465550497174263]


def items(style,initial=1,options=None,old=1731481,levels=None):
    out=[]
    for index,pos in enumerate(AT):
        prior=dict(style=old,level=(levels or [0]*6)[index],start=int(index==0 and old!=1731481))
        new=dict(style=style,start=initial if not index else 0)
        if options:new.update(override=options)
        out.append({'at':pos,'from':prior,'to':new})
    return dict(op='list',storage='body',items=out)


def plans():
    for i,s in enumerate(['numbered','lettered','harvard','note_taking','dash','bullet_big','image'],338):
        yield 337,i,items(s)
    for i in range(350,370):
        level={'format':FORMS[min(i-349,14)]}
        if i>=365:level.update(scale=1.01)
        if i>=366:level.update(indent=18)
        if i>=367:level.update(gap=36/11)
        if i>=368:level.update(tiered=True)
        options=dict(levels=[level])
        if i>=369:options.update(color=BLUE)
        yield 349,i,items('numbered',initial=2 if i>=364 else 1,options=options,old=1731486)
    for i in (370,371,372):
        rows=[]
        for n,pos in enumerate(AT):
            depth=1 if n==1 or n==2 and i==370 else 2 if n==2 else 0
            flags=[dict(scale=1.01,indent=18 if k<2 else 36,format='lower-alpha-right',
                        gap=36/11,tiered=True) for k in range(depth+1)]
            rows.append({'at':pos,'from':dict(style=1731486,level=0,start=int(n==0)),
                         'to':dict(style='numbered',level=depth,start=2 if n==0 else int(n==4 and i==372),
                                   override=dict(levels=flags,color=BLUE))})
        yield 349,i,dict(op='list',storage='body',items=rows)
    for i in range(375,381):
        levels=[{'symbol':'✦'},{'symbol':'✦'},{'symbol':'✦'}]
        if i>=376:levels[0].update(scale=1.01)
        if i>=377:levels[0].update(offset=-1)
        if i>=379:levels[0].update(indent=18)
        if i>=380:levels[0].update(gap=18/11)
        opts=dict(levels=levels)
        if i>=378:opts.update(color=RED)
        yield 374,i,items('bullet',options=opts,old=1731482,levels=[0,1,2,0,0,0])
    yield 381,382,dict(op='named_list',scope='document',id=1737543,name='Bullet 1',rename='Waypoints')


def signature(d):
    """Resolve visible level data, disregarding only style names and local keys."""
    from pages_lab.read import project
    from pages_lab.lists import rows
    m=project(d,True)
    body=m['stories'][m['document']['body_id']]
    values=rows(m,body)
    for row in values:
        del row['name'],row['style']
        if 'image_id' in row:row['image_digest']=m['media'][row.pop('image_id')]['sha256']
    return dict(text=body['text'],paragraphs=values)


def checks():
    results={}
    for src,dst,op in plans():
        patch=dict(source_sha256=fingerprint(file(src))['sha256'],operations=[op])
        result=compare(file(src),file(dst),patch,native_save=True)
        require(result['ok'],f'list {src} to {dst} differs at {result["differences"][:3]}')
        results[dst]=dict(source=src,operation=op,matched=result['checked'],
                          equivalent=result['reassigned_styles'])
    return results


if __name__=='__main__':print(len(checks()),'native list controls matched')

