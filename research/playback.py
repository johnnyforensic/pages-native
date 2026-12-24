# SPDX-License-Identifier: MPL-2.0
"""Replay direct playback settings against independent native inspector captures."""
from pages_lab.compare import compare
from pages_lab.util import require
from pathlib import Path

CONTROL=Path(__file__).resolve().parent/'controls'
def case(n):return next(CONTROL.glob(f'{n}-*.pages'))

def checks():
    results={}
    for left,right,oid,old,new,alt in [
        (179,182,1732770,dict(volume=1,repeat='none'),dict(volume=.25,repeat='back_and_forth'),None),
        (182,183,1732770,dict(poster=0),dict(poster=2.5),None),
        (183,186,1732770,dict(start=0,end=4),dict(start=.5,end=3.5),
            'A moonlit disk waxes and wanes over four seconds.'),
        (189,194,1732754,dict(start=0,end=3.9753286838531494,volume=1,repeat='none'),
            dict(start=.25,end=2.75,volume=.375,repeat='loop'),
            'One short chime fades to silence.'),
        (196,197,1732754,dict(volume=1),dict(volume=0),None),
        (197,198,1732754,dict(poster=0),dict(poster=3.5),None),
        (198,199,1732754,dict(end=4),dict(end=2.75),None)
    ]:
        ops=[{'op':'playback','object':oid,'from':old,'to':new}]
        if alt:ops.append(dict(op='alt',object=oid,old=None,new=alt))
        result=compare(case(left),case(right),dict(operations=ops),native_save=True)
        require(result['ok'] and len(result['verified_reassigned_posters'])==int('poster' in old),
                f'playback mismatch {left} to {right}')
        results[f'{left}-{right}']=dict(operations=ops,comparison=result)
    return results

