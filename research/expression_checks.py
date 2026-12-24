# SPDX-License-Identifier: MPL-2.0
"""Independent arithmetic controls made in Pages 16's formula popover.

Only synthetic fixtures. The expected inputs below are the actual entered A1
forms, without localized header labels or the leading equals sign.
"""
from .arrange import file
from pages_lab.archive import Document
from pages_lab.cell_display import inventory
from pages_lab.compare import compare
from pages_lab.util import require
from pages_lab.expressions import FUN

CHAIN=['B2+C2*2','ROUND(D2/10,2)','IF(D3>100,B3,C3)','SUM(D2:D4)']
ENTRY={514:'B2+C2',515:'B2-C2',516:'B3*C3',517:'C4/2',518:'(C2+C3)*C4',
 519:'$B$2+C$3+$C4',520:'C3^2',521:'-C3+1.25',522:'C2*50%',523:'C2>B2',524:'C2<B2',
 525:'B4=0',526:'C3<>0',527:'C3>=0',528:'B4<=0',534:'ABS(C3)',535:'INT(C3)',
 536:'ROUNDUP(C3,2)',537:'ROUNDDOWN(C3,2)',538:'MOD(C3,2)',539:'POWER(C3,2)',540:'SQRT(C4+0.25)',
 541:'SIGN(C3)',542:'TRUNC(C3,1)',543:'CEILING(C2,5)',544:'FLOOR(C2,5)',545:'NOT(C3>0)',
 546:'AND(C3<0,C4>0)',547:'OR(C3>0,C4<0)',548:'IF(C3<0,ABS(C3),C3*2)',549:'C5+B3+C2+B4',
 550:'C3+C3+C4',551:'SUM(B2:C2)',552:'SUM(B2:C4)',553:'SUM($B$2:$C$4)',554:'SUM($B2:$C4)',
 555:'SUM(B$2:C$4)',558:'SUM(B2:B4)+C3',559:'SUM(B2:B4)+SUM(C2:C5)',560:'SUM(B2:B4,C2:C5)',
 561:'SUM(C2:C4)+SUM(B2:B5)',562:'MEDIAN(B2:C4)',563:'COUNTIF(B2:C5,0)',
 564:'SUMIF(B2:B5,0,C2:C5)',565:'COUNTIF(C2:C5,">0")',566:'AVERAGEIF(B2:B5,"<0",C2:C5)',
 567:'IF(C3<0,"LOW","HIGH")',568:'IF(C3<0,B4,C4)',569:'IF(C3>0,1,0)',570:'B2+C2'}
MIXED={556:'SUM($B2:C$4)',557:'SUM(B$2:$C4)'}
ENTRY.update(MIXED)


def expectations():
    result={k:[v] for k,v in ENTRY.items()}
    result.update({k:CHAIN[:k-528] for k in range(529,534)})
    result[571]=[f'B{i}+C{i}' for i in range(2,6)]
    return result


def checks():
    expected=expectations()
    report={}
    for i in sorted(expected):
        with Document(file(i)) as d:
            t=inventory(d)['tables'][1734844]
        calc=t['calculation_check']
        cells=t['cells']
        items={k:c['formula'] for k,c in cells.items() if 'formula' in c}
        plan={'D'+str(k+2):'='+v for k,v in enumerate(expected[i])}
        require({k:val.get('expression') for k,val in items.items()}==plan and calc['verified'],
                'formula bytes, native graph, exact dependencies or numeric result failed in '+str(i))
        report[i]=dict(calc,expressions=plan,values={k:cells[k]['value'] for k in items})
    require(report[571]['programs']==1 and report[571]['calculated_cells']==4,
            'unexpected autofill references')
    op=dict(op='cell',object=1734844,row=2,column=2,old=1234.875,new=100)
    delta=compare(file(532),file(533),dict(operations=[op]),native_save=True)
    require(delta['ok'] and report[533]['values']=={'D2':'262.250','D3':'26.23','D4':'-1.875','D5':'286.605'},
            'native chained calculation differed')
    for i,j in ((556,557),(557,556)):
        op=dict(op='formula',object=1734844,row=2,column=4,old='='+MIXED[i],new='='+MIXED[j])
        delta=compare(file(i),file(j),dict(operations=[op]),native_save=True)
        require(delta['ok'] and report[i]['values']==report[j]['values'],'opposite range locks failed native replay')
    return report


if __name__=='__main__':print(len(checks()),'verified controls and',len(FUN),'known functions')

