# SPDX-License-Identifier: MPL-2.0
"""Replay measured equation edits. Pages supplies every typeset PDF.

For rendering changes the observed destination also supplies the replacement
glyphs. The comparison tests transplantation and ownership, not a typesetter.
"""
from pages_lab.util import require
from pages_lab.read import project
from pages_lab.text import units
from research.arrange import file
from pages_lab.archive import Document
from pages_lab.equations import catalog
from pages_lab.snapshot import fingerprint
from pages_lab.compare import compare


def transaction(n):
    current=file(n-1)
    with Document(current) as a,Document(file(n)) as b:
        oid=1732708 if n<=975 else 1732700
        left=next(o for o in catalog(a)['equations'] if o['object']==oid)
        right=next(o for o in catalog(b)['equations'] if o['object']==oid)
        assets={}
        if n in (972,973,975,979,984):
            op={'op':'equation','object':oid,
                'from':dict(source=left['source'],sha256=left['sha256']),
                'to':dict(asset='expression',object=oid,source=right['source'])}
            assets={'expression':file(n)}
            if n>=979:op['inline']=True
        elif n==974:
            op={'op':'move','object':oid,'from':left['box'][:2],'to':right['box'][:2]}
        elif n in (978,980):
            op={'op':'placement','object':oid,'from':'inline','to':'above-below'}
        elif n==982:
            op={'op':'detach','object':oid,'at':37,'page':1,'to':[90,135]}
        elif n==983:
            op={'op':'attach','object':oid,'page':1,'at':37,'before':'\n\nThe circumference','offset':[18,18]}
        else:raise ValueError(n)
    spec=dict(source_sha256=fingerprint(current)['sha256'],operations=[op])
    return current,spec,assets

CHANGES=(972,973,974,975,978,979,980,982,983,984)
RENDERED={972,973,975,979,984}


def controls():
    result={}
    for n in range(971,985):
        with Document(file(n)) as d:
            model=project(d,True)
            rows=catalog(d)['equations']
            first=next(x for x in rows if x['object'] in (1732700,1732708))
            require(len(rows)==(1 if n<=976 else 2) and all(x['reusable'] for x in rows),
                    'unexpected native equation at '+str(n))
            expected=('fixed' if n<976 or n==982 else
                      'anchored' if n in (978,980,981,983) else 'inline')
            require(first['placement']==expected and first['size']==(11 if n==971 else
                    32 if n<=975 else 13 if n==984 else 22) and
                    first['color']['hex']==('#000000' if n<=972 else '#006C65' if n<=975 else
                                            '#12333F' if n==984 else '#16625F'),
                    'unexpected placement or style in equation control '+str(n))
            offset=None
            if first['anchors']:
                anchor,=first['anchors']
                offset=anchor['offset']
                require(offset==(38 if n<981 else 37),'unexpected marker drift')
                if n<=980:require(anchor['attachment_id']==1732718,'attachment identity changed')
            if len(rows)>1:
                right=next(x for x in rows if x!=first)
                require(right['syntax']=='mathml' and right['placement']=='inline' and
                        right['anchors'][0]['offset']==(60 if n==982 else 61),
                        'the following MathML equation drifted')
            row=dict(placement=expected,count=len(rows),points=first['size'],offset=offset,
                     color=first['color']['hex'],source_form=first['syntax'])
            if n==981:
                row['observation']='Native X adjustment moved the marker across a paragraph break'
        if n in CHANGES:
            src,patch,assets=transaction(n)
            test=compare(src,file(n),patch,assets,native_save=True)
            require(test['ok'] and not test['warnings_before'] and not test['warnings_after'],
                    'equation replay differs at '+str(n))
            row.update(matched=True,op=patch['operations'][0]['op'],uses_native_rendering=n in RENDERED,
                       reassigned=test['verified_equation_renderings'])
        result[str(n)]=row
    return result


def shift(before,after,paragraph):
    """Check a single upstream paragraph insertion separately from raster comparison."""
    with Document(before) as a,Document(after) as b:
        m,n=project(a,True),project(b,True)
        first,=catalog(a)['equations']
        second,=catalog(b)['equations']
        left,right=first['anchors'],second['anchors']
        require(first['placement']==second['placement']=='inline' and len(left)==len(right)==1,
                'expected one inline equation')
        oid=first['object']
        prior=left[0]
        amount=units(paragraph+'\n')
        require(right[0]==dict(prior,offset=prior['offset']+amount),
                'equation anchor, owner or offset changed')
        for i in (oid,prior['attachment_id']):
            require(a.objects[i].encode()==b.objects[i].encode(),'equation or attachment record changed')
        require(first|{'anchors':right}==second and first['reusable'] and m['media']==n['media'],
                'markup, rendering or native style changed')
        sid=prior['storage_id']
        x=m['stories'][sid]['text']
        y=n['stories'][sid]['text']
        require(y.count(paragraph+'\n')==1 and y.replace(paragraph+'\n','')==x and
                y.index(paragraph)<y.index('\ufffc'),'unrelated story content changed')
        return dict(utf16_units=amount,before=prior['offset'],after=right[0]['offset'],
                    unchanged_equation=True,unchanged_rendering=True,unchanged_attachment=True)

def match_shape(a,b,x,y):
    """Prove exact 3005 and 2003 payloads apart from locally allocated references."""
    from pages_lab.wire import ref
    from pages_lab.graph import record
    ox,oy=x['object'],y['object']
    m=a.body(ox,3005)
    r=b.body(oy,3005)
    require(x['reusable'] and y['reusable'] and x['sha256']==y['sha256'] and
            len(x['anchors'])==len(y['anchors'])<=1 and x['placement']==y['placement'],
            'mismatched placement or rendering')
    for slot in (10,11):
        old=m.sub(1).rid(slot)
        new=r.sub(1).rid(slot)
        require(a.body(old,3097).raw==b.body(new,3097).raw==b'','unexpected equation label')
        m=m.within((1,),lambda z:z.put(slot,ref(new)))
    m=m.put(11,r.get(11))
    expected=record(a.objects[ox],m,oid=oy,refs=[r.sub(1).rid(11),r.sub(1).rid(10),r.rid(3)],data=[r.rid(11)])
    require(expected.encode()==b.objects[oy].encode(),'equation payload and reference descriptors differ')
    ids={ox:oy}
    if x['anchors']:
        p,q=x['anchors'][0],y['anchors'][0]
        i,j=p['attachment_id'],q['attachment_id']
        require(dict(p,attachment_id=j)==q and record(a.objects[i],a.body(i,2003).put(1,ref(oy)),
                oid=j,refs=[oy]).encode()==b.objects[j].encode(),'changed equation attachment')
        ids[i]=j
    return ids


def native_match(src,n):
    """Compare the projected document after proving and remapping new equation identifiers."""
    from pages_lab.compare import semantics,differences
    with Document(src) as a,Document(file(n)) as b:
        l,r=semantics(a),semantics(b)
        for x,y in zip(catalog(a)['equations'],catalog(b)['equations'],strict=True):
            ids=match_shape(a,b,x,y)
            old,new=x['object'],y['object']
            first,second=x['rendering'],y['rendering']
            data=l['media'].pop(first)
            require(data['owners']==[old] and data['member']==f'Data/equation-{first}.pdf'
                    and second not in l['media'],'ambiguous test resource')
            l['media'][second]={**data,'id':second,'owners':[new],'member':f'Data/equation-{second}.pdf'}
            o=l['objects'].pop(old)
            require(new not in l['objects'],'ambiguous test equation')
            o['assets']['image']=second
            o['id']=new
            l['objects'][new]=o
            for z in o['anchors']:
                z['attachment_id']=ids[z['attachment_id']]
                for event in l['stories'][z['storage_id']]['runs']['attachment']:
                    if event['drawable']==old:
                        event.update(drawable=new,ref=ids[event['ref']])
            for layer in [l['layer_order'],*l['fixed_pages'].values()]:
                if old in layer:layer[layer.index(old)]=new
        mismatch=differences(l,r)
        require(not mismatch,f'unexpected equation difference in {n} at {mismatch[:4]}')
        return dict(control=n,complete_projected_match=True,normalized_equation_records=True,
                    equations=len(catalog(a)['equations']))

def fixtures():
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from pages_lab.util import load
    from pages_lab.create import create,check_spec
    from pages_lab.edit import edit,check_edit
    inputs=Path('research/inputs')
    result={}
    with TemporaryDirectory(prefix='pages-equations-') as tmp:
        folder=Path(tmp)
        for label,n,asset,source in [('CircleLayout',973,'teal',973),('MovingDisk',978,'garden',977)]:
            dst=folder/(label+'.pages')
            spec=load(inputs/(label+'.json'))
            bindings={asset:file(source)}
            create(spec,dst,bindings)
            with Document(dst) as d:check_spec(d,spec,bindings)
            result[label]=native_match(dst,n)
        path=inputs/'Geometry.pages'
        with Document(path) as d:check_spec(d,load(inputs/'Geometry.json'))
        for n,name in [(976,'GeometryArea'),(977,'GeometryEdge')]:
            if n==976:spec=load(inputs/'GeometryArea.patch.json')
            else:
                with Document(file(977)) as d:
                    donor=dict(asset='garden',object=1732764,source=d.body(1732764).string(103))
                spec=dict(source_sha256=fingerprint(path)['sha256'],operations=[
                    dict(op='insert_equation',storage='body',old='Second formula goes here',to=donor)])
            dst=folder/(name+'.pages')
            media={'garden':file(977)}
            edit(path,spec,dst,media)
            with Document(dst) as d:check_edit(path,spec,d,media)
            result[name]=native_match(dst,n)
            path=dst
        src,spec,media=transaction(975)
        require(load(inputs/'ChangeCircumference.patch.json')==spec,'equation patch drift')
    return result

def renders():
    """Independent exports of the exact app controls, stored once alongside proof plans."""
    from pathlib import Path
    from pages_lab.util import load
    from pages_lab.proof import proof
    base=Path('evidence/manual/equations')
    result={}
    for n in (973,975,977):
        plan=load(base/f'{n}.proof.json')
        path=base/f'{n}.pdf'
        with Document(file(n)) as d:
            report=proof(d,path,plan)
            require(len(catalog(d)['equations'])==len(report['equations_checked']),
                    'every saved equation needs a glyph check')
        result[n]=dict(pdf_sha256=fingerprint(path)['sha256'],objects=report['equations_checked'])
    return result

