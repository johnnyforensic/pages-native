# SPDX-License-Identifier: MPL-2.0
"""Repeat paragraph and column changes against independent native save controls."""
from pages_lab.compare import compare
from pages_lab.text import runs_for
from pages_lab.archive import Document
from pages_lab.util import require
from pages_lab.snapshot import fingerprint
from .arrange import file


def para(at,attrs,old=1731511):
    return {'op':'paragraph_format','at':at,'storage':'body','from':old,'attributes':attrs}


def plans():
    for i in range(259,266):
        props={'tab_spacing':54}
        if i>=260:
            stop={'at':54 if i==260 else 324}
            if i>=262:stop['align']='center' if i==262 else 'decimal'
            if i>=264:stop['leader']='.'
            props['tabs']=[stop]
        if i==265:props['decimal']=','
        yield 321,i,[para(17,props)]
    sides=['top','bottom','left','right']
    patterns=['square','short','medium','long','dot','chalk','feather','calligraphy','dry','pen','medium']
    for i in range(266,284):
        b={'sides':sides[:min(i-265,4)]}
        if i>=270:b['rounded']=True
        if i>=271:b['width']=2
        if i>=272:b['offset']=7
        if i>=273:b['pattern']=patterns[i-273]
        yield 322,i,[para(14,{'border':b})]
    base=[{'op':'replace','storage':'body','old':'stream ','new':'stream \u2028'}]
    yield 323,284,base
    for i in range(285,296):
        flags={'widows':False}
        if i>=286:flags['keep_with_next']=True
        if i>=287:flags['keep_together']=True
        if i==288:flags['page_break_before']=True
        ops=base+[para(11,flags)]
        if i>=290:
            layouts=[2,{'widths':[222.3,222.3],'gaps':[23.4]},
                     {'widths':[144,300.6],'gaps':[23.4]},
                     {'widths':[144,288],'gaps':[36]},
                     {'widths':[140.4]*3,'gaps':[23.4]*2},
                     {'widths':[140.4,145.8,140.4],'gaps':[18,23.4]}]
            ops.append({'op':'columns','storage':'body','at':0,'end':124,'from':1732633,
                        'columns':layouts[i-290]})
        yield 323,i,ops
    for i,mask in enumerate([14,15,13,12,8,9,11,10,2,3,1,5,7,6,4,0],296):
        selected=[side for j,side in enumerate(sides) if mask&(1<<j)]
        yield 322,i,[para(14,{'border':{'sides':selected}})]
    yield 311,312,[{'op':'paragraph','at':14,'storage':'body','from':paragraph(311,14),'to':1731511}]
    for i,(mode,value) in enumerate([('lines',1.1),('at_least',22),('exactly',22),('between',22),
                                     ('between',23),('exactly',23),('exactly',23)],313):
        props={'leading':dict(mode=mode,value=value)}
        if i==319:props['hyphenate']=False
        yield 324,i,[para(19,props,1732653)]
    yield 324,320,[dict(op='named_style',id=1732653,scope='document',name='Margin story',attributes=props)]


def paragraph(n,pos):
    with Document(file(n)) as d:
        return dict(runs_for(d.body(d.body(1).rid(4)),5))[pos]


def checks():
    result={}
    for i,j,ops in plans():
        src=file(i)
        plan=dict(source_sha256=fingerprint(src)['sha256'],operations=ops)
        proof=compare(src,file(j),plan,native_save=True)
        require(proof['ok'],f'unexpected style mismatch {i} → {j} {proof["differences"][:5]}')
        result[j]={'control':i,'operations':ops,'reassigned_styles':proof['reassigned_styles'],
                   'compared':proof['checked']}
    require(set(result)==set(range(259,321)),'missing native text case')
    return result


if __name__=='__main__':print(len(checks()),'native formatting outcomes matched')
