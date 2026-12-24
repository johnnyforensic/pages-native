# SPDX-License-Identifier: MPL-2.0
"""Check weak attachments independently of fallback bounds, then compare Pages proofs."""
from pathlib import Path
from tempfile import TemporaryDirectory
from .arrange import file
from pages_lab.archive import Document
from pages_lab.compare import compare
from pages_lab.proof import pixel_diff,inspect_pdf,raster
from pages_lab.read import project
from pages_lab.snapshot import fingerprint
from pages_lab.util import require,load
from pages_lab.wire import ref,Message

PAIRS=Path('evidence/roundtrips')
DIAG=Path('evidence/diagnostics')
REFERENCE={'Relay':961,'Rotor':969,'Elbow':970,'StartGap':966,'GapArrow':968,'Bend':969}
PATCHES={'StartGap':965,'GapArrow':967,'Bend':961}


def simple(d):
    r,=d.of_kind(3009)
    o=project(d)['objects'][r.oid]
    c=o['connection']
    require(c['start']==1732663 and c['end']==1732658 and c['uuid_match'] and
            not {c['start'],c['end']}&set(r.infos[0].packed(5)),'connector lost its target')
    return o


def transaction(n):
    previous=file(n-1)
    if n in (962,963):
        oid=1732663 if n==962 else 1732658
        first,last=([522,294,150,90],[522,312,150,90]) if n==962 else (
                    [120,228,150,90],[102,228,150,90])
        op={'op':'frame','object':oid,'from':first,'to':last}
    else:
        key=['start_gap','end_gap','start'][n-966]
        op={'op':'connection' if n<968 else 'line_style','object':1732694,
            'from':{key:0 if n<968 else 'none'},'to':{key:18 if n<968 else 'filled_arrow'}}
    change=dict(source_sha256=fingerprint(previous)['sha256'],operations=[op])
    result=compare(previous,file(n),change,native_save=True)
    require(result['ok'],'unexpected native connection edit')
    return dict(op=op['op'],matched=True,style_ids=result['reassigned_styles'])


def controls():
    result={}
    for n in range(961,971):
        with Document(file(n)) as d:
            o=simple(d)
            c=o['connection']
            route='straight' if n<=963 else 'curve' if n in (964,969) else 'corner'
            require(c['route']==route and c['start_gap']==(18 if 966<=n<=968 else 0)
                    and c['end_gap']==(18 if 967<=n<=968 else 0)
                    and o['line_style']['start']==('filled_arrow' if n==968 else 'none'),
                    f'connection {n} did not match its Arrange and Style settings')
            row=dict(route=route,gaps=[c['start_gap'],c['end_gap']],weak_links=True,
                     uuid_match=True,frame_source=o['frame_source'])
            if n in (962,963,966,967,968):row.update(transaction(n))
            result[str(n)]=row
    return result


def match(name,n):
    with Document(DIAG/(name+'.pages')) as a,Document(file(n)) as b:
        left=simple(a)
        right=simple(b)
        require(left['connection']==right['connection'] and left['line_style']==right['line_style'],
                'changed line properties')
        r=a.objects[left['id']]
        s=b.objects[right['id']]
        for p in (a,b):
            for k in (10,11):
                obj,=p.of_kind(3009)
                require(not p.body(obj.body.sub(1,1).rid(k),3097).fields,'expected empty label')
        m=r.body
        for k in (10,11):
            m=m.within((1,1),lambda x:x.put(k,ref(s.body.sub(1,1).rid(k))))
        for k in (4,5):m=m.put(k,s.body.get(k))
        if name=='GapArrow':
            require(a.body(left['style_id']).raw==b.body(right['style_id']).raw,
                    'the independently authored arrow style differs')
            m=m.within((1,),lambda x:x.put(2,ref(right['style_id'])))
        require(m.raw==s.body.raw,'unexpected differences in the 3009 payload')
        return dict(control=n,route=left['connection']['route'],linked_ids=True,normalized_payload=True)


def references(scale):
    from .verify import inspect
    out={}
    for name,n in REFERENCE.items():
        row=out['Route'+name]=match(name,n)
        native='Rotor' if name=='Bend' else name
        with TemporaryDirectory(prefix='pages-routes-') as folder:
            base=Path(folder)
            plan=load(DIAG/(name+'.proof.json'))
            one,two=base/'one',base/'two'
            one.mkdir()
            a=inspect_pdf(DIAG/(name+'.pdf'),one,scale)
            with Document(file(n)) as d:
                check,b=inspect(d,PAIRS/(native+'.native.pdf'),two,scale,plan)
                if native==name:row['native']=check
            row['identical']=pixel_diff(a,b,one,two,scale,[])
            if name=='StartGap':
                im=raster(one/'page-001.png')
                def yblack(x,lo,hi):
                    return [y for y in range(lo,hi) if min(im.getpixel((x*scale,y*scale)))<80]
                require(yblack(177,215,228) and not yblack(597,296,311) and yblack(597,270,292),
                        '18 pt opening must be at the oval, not the rectangle')
                row['start_offset_at_flower']=True
    return out


def life_cycle(src,after,first,second,scale):
    from PIL import ImageChops
    with Document(src) as a,Document(after) as b:
        left,right=[project(d)['objects'] for d in (a,b)]
        lines=[o for o in left.values() if o['kind']=='connector']
        require(len(lines)==4 and len({o['style_id'] for o in lines})==2 and
                all(o==right[o['id']] for o in lines),'unexpected attachment or connector style difference')
        require(left[1732685]['box']==[238,252,126,72] and right[1732685]['box']==[238,234,126,72],
                'wrong moved object')
        require(lines[-1]['connection']['bend']==[396,168],'incorrect return curve')
        im=ImageChops.difference(raster(first/'page-001.png'),raster(second/'page-001.png'))
        moved=[]
        for x in [176,366,556]:
            moved.append(bool(im.crop((x*scale,248*scale,(x+60)*scale,308*scale)).getbbox()))
        require(moved==[True,True,False] and not im.crop((40*scale,138*scale,745*scale,229*scale)).getbbox(),
                'only the two incident routes should change')
        return dict(lines=4,styles=2,redrawn=2,unchanged=2,caption_overlap=False)


if __name__=='__main__':
    print(controls())
    for n,i in REFERENCE.items():print(n,match(n,i))

