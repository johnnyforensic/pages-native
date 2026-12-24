# SPDX-License-Identifier: MPL-2.0
"""Adjacent single-feature Pages inspector saves 465–511. 512 is the reopen."""
from .arrange import file
from pages_lab.archive import Document
from pages_lab.compare import compare
from pages_lab.cell_display import inventory
from pages_lab.snapshot import fingerprint
from pages_lab.util import require


def state(i):
    with Document(file(i)) as d:
        cells=inventory(d)['tables'][1734844]['cells']
        require(all('unmodeled_styles' not in x for x in cells.values()),'unmodeled style in control')
        return {k:v.get('cell_style',{}) for k,v in cells.items()}


def operation(where,old,new):
    return {'op':'cell_style','object':1734844,'range':where,'from':old,'to':new}


def plans():
    old=state(465)
    for i in range(466,512):
        new=state(i)
        keys=[k for k in new if old[k]!=new[k]]
        expected=('C2:C5' if i<=498 else 'C1' if i in (499,500,507) else
                  'A2' if i in (501,502,506) else 'A1' if i<508 else 'D2:D5')
        positions=[expected] if ':' not in expected else [expected[0]+str(j) for j in range(2,6)]
        require(keys==positions,f'grid style operation {i} affected a different range')
        require(all(old[k]==old[keys[0]] and new[k]==new[keys[0]] for k in keys),'inconsistent style group')
        yield i,operation(expected,old[keys[0]],new[keys[0]])
        old=new
    require(old==state(512),'style changed on reopen')


def checks():
    result={}
    for i,op in plans():
        src=file(i-1)
        patch=dict(source_sha256=fingerprint(src)['sha256'],operations=[op])
        check=compare(src,file(i),patch,native_save=True)
        require(check.get('ok'),f'grid style replay {i} differs at '+str(check.get('differences',[])[:4]))
        result[i]=op
    return result


if __name__=='__main__':print(len(checks()),'cell style comparisons passed')
