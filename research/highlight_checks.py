# SPDX-License-Identifier: MPL-2.0
"""Verify native rule precedence, style changes and recalculation."""
from .arrange import file
from pages_lab.archive import Document
from pages_lab.compare import compare
from pages_lab.cell_display import inventory
from pages_lab.snapshot import fingerprint
from pages_lab.util import require


def state(i):
    with Document(file(i)) as d:
        cells=inventory(d)['tables'][1734844]['cells']
        selected=[cells['D'+str(n)]['highlighting'] for n in range(2,6)]
        rules=selected[0]['rules']
        require(all(c['rules']==rules and c['cache_consistent'] for c in selected),'inconsistent highlighted group')
        return rules,[c['applied_rule'] for c in selected]


def operation(previous,new):
    return {'op':'cell_rules','object':1734844,'range':'D2:D5','from':previous,'to':new}


def checks():
    start,wins=state(458)
    require(wins==[1,2,1,2],'incorrect initial highlight winners')
    results={}
    for idx,(row,k,v) in enumerate([(0,'value',0.35),(0,'bold',True),(0,'italic',True),
                                   (1,'underline',True),(1,'strike',True),(1,'value',0.6)],459):
        after=[dict(item) for item in start]
        after[row][k]=v
        rules,wins=state(idx)
        require(rules==after and wins==[2 if idx==464 else None,2,1,2],'changed highlighting outcome')
        patch=dict(source_sha256=fingerprint(file(idx-1))['sha256'],operations=[operation(start,after)])
        check=compare(file(idx-1),file(idx),patch,native_save=True)
        require(check.get('ok'),'unexpected change in rule control '+str(idx))
        results[idx]=dict(changed_property=k,rule=row+1,applied=wins)
        start=after
    return results


if __name__=='__main__':print(len(checks()),'native rule changes matched')
