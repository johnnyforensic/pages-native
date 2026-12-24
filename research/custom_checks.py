# SPDX-License-Identifier: MPL-2.0
"""Independent number, text and date controls. No live Pages automation."""
from pathlib import Path
from pages_lab.archive import Document
from pages_lab.cell_display import inventory
from pages_lab.compare import compare
from pages_lab.edit import edit,check_edit
from pages_lab.snapshot import fingerprint
from pages_lab.util import require,load
from pages_lab.proof import proof
from .arrange import file
from .number_checks import operation

BASE=Path('evidence/diagnostics')
STEMS=dict(kind='custom_number',name='Field sample',suffix=' stems')
CM=dict(STEMS,suffix=' cm')
BED=dict(kind='custom_text',name='Field plot',suffix=' bed')
VISIT=dict(kind='custom_date',name='Field day',suffix=' visit')
DATE=dict(kind='date',pattern='yyyy-MM-dd H:mm:ss')
DEFAULT_DATE=dict(kind='date',pattern='y-MM-dd h:mm\u202fa')


def shared(old,new,cells):
    op={'op':'custom_format','from':old,'uses':{'1734844':cells} if cells else {}}
    if new is None:op['op']='remove_custom_format'
    else:op['to']=new
    return op


def steps():
    return [(925,BASE/'Border.pages',operation('C2','automatic',STEMS)),
            (926,file(925),operation('C3','automatic',STEMS)),
            (927,file(926),shared(STEMS,CM,['C2','C3'])),
            (929,BASE/'Calendar.pages',operation('B2',DATE,VISIT)),
            (930,file(929),operation('D3','text',BED)),
            (931,file(927),operation('C2',CM,'automatic')),
            (932,file(931),operation('C3',CM,'number')),
            (933,file(932),operation('C3','number',CM)),
            (934,file(933),shared(CM,None,['C3'])),
            (935,file(930),operation('B2',VISIT,DEFAULT_DATE)),
            (936,file(935),operation('D3',BED,'text'))]


def run(n,src,op):
    spec=dict(source_sha256=fingerprint(src)['sha256'],operations=[op])
    status=compare(src,file(n),spec,native_save=True)
    require(status['ok'] and status['semantic_match'],f'custom format {n} differs from native save')
    with Document(file(n)) as d:
        values=inventory(d)['tables'][1734844]['cells']
        require(len(values)==20 and all('predicted' in v for v in values.values()),'unsupported display')
        return dict(control=n,operation=op['op'],match=status['ok'],cells=len(values))


def checks():
    results={str(n):run(n,src,op) for n,src,op in steps()}
    # A native-only header edit also changes the calculation label index.
    with Document(file(928)) as d:
        label=inventory(d)['tables'][1734844]['cells']['A3']
        require(label['value']=='Lime' and label['predicted']=='Lime bed'
                and label['data_format']==BED and b'bed' in d.of_kind(6365)[0].payloads[0],
                'custom header or dependent lookup differs')
    return results


if __name__=='__main__':
    for n,src,op in steps():print(run(n,src,op),flush=True)


def pairs(scale=2):
    results={}
    files=Path('evidence/roundtrips')
    for name,src,control in [('Vernal',BASE/'Calendar.pages',930),('Lengths',file(926),927),
                             ('ClearUnits',file(933),934),('PlainVisit',file(930),936)]:
        patch=load(files/(name+'.patch.json'))
        plan=load(files/(name+'.proof.json'))
        dpath=files/(name+'.direct.pages')
        npath=file(control)
        with Document(dpath) as direct:
            replay=check_edit(src,patch,direct)
            one=proof(direct,dpath.with_suffix('.pdf'),plan,reference=npath.with_suffix('.pdf'),scale=scale)
        comparison=compare(src,npath,patch,native_save=True)
        require(comparison['ok'] and all(p['identical'] for p in one['comparison']),'native custom format mismatch')
        with Document(npath) as native:
            two=proof(native,npath.with_suffix('.pdf'),plan,scale=scale)
        results[name]=dict(replay=replay,comparison=comparison,direct=one,native=two,identical=one['comparison'])
    plan=load(BASE/'Border.proof.json')
    plan['markers'].append(dict(text='Lime bed',page=1))
    with Document(file(928)) as d:
        item=proof(d,file(928).with_suffix('.pdf'),plan,scale=scale)
        results['FormattedHeader']=dict(native=item)
    return results
