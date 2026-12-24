# SPDX-License-Identifier: MPL-2.0
"""Check exact locale and direction fields and drop caps against native Mac Pages controls."""
from .arrange import file
from pages_lab.compare import compare
from pages_lab.snapshot import fingerprint
from pages_lab.util import require


def checks():
    steps=[]
    for a,b,x,y in [(77,78,None,dict(preset=1)),(78,77,1732137,None),
                    (78,79,1732137,dict(preset=1,lines=4)),(79,80,1733451,dict(preset=1,lines=4,characters=2))]:
        steps.append((a,b,{'op':'drop_cap','storage':'body','at':56,'from':x,'to':y}))
    for a,x,y in [(91,'','ja_US'),(92,'ja_US','ja_JP'),(93,False,True)]:
        key='vertical' if a==93 else 'locale'
        for i,j,u,v in ((a,a+1,x,y),(a+1,a,y,x)):
            steps.append((i,j,{'op':'language','from':{key:u},'to':{key:v}}))
    result={}
    for i,j,op in steps:
        spec=dict(operations=[op],source_sha256=fingerprint(file(i))['sha256'])
        report=compare(file(i),file(j),spec,native_save=True)
        require(report['ok'],f'language or initial style mismatch for {i} → {j}')
        result[f'{i}-{j}']=dict(matched=True,changed_ids=report['reassigned_styles'],operation=op['op'])
    return result


if __name__=='__main__':print(len(checks()),'native comparisons passed')
