# SPDX-License-Identifier: MPL-2.0
"""Validate direct character overrides against complete native records, including fallbacks."""
from .arrange import file
from pages_lab.archive import Document
from pages_lab.compare import compare
from pages_lab.snapshot import fingerprint
from pages_lab.text import runs_for
from pages_lab.util import require


def checks():
    result={}
    for a,b,attrs in [(67,68,dict(baseline='sub')),(68,67,dict(baseline='super')),
                      (69,70,dict(caps='title')),(70,71,dict(caps='start')),(71,69,dict(caps='small')),
                      (72,73,dict(ligatures='all')),(73,72,dict(ligatures='none')),
                      (73,74,dict(tracking=1)),(74,75,dict(baseline_shift=1)),
                      (75,76,dict(outline=True)),(76,77,dict(shadow=True))]:
        src=file(a)
        with Document(src) as d:
            original=dict(runs_for(d.body(d.body(1).rid(4)),8))[17]
        op={'op':'character_format','storage':'body','at':17,'old':'Seven','from':original,'attributes':attrs}
        spec=dict(source_sha256=fingerprint(src)['sha256'],operations=[op])
        report=compare(src,file(b),spec,native_save=True)
        require(report['ok'] and len(report['reassigned_styles'])==1,'character style did not match')
        result[f'{a}-{b}']=dict(matched=True,attributes=attrs,**report['reassigned_styles'][0])
    return result


if __name__=='__main__':print(len(checks()),'verified character styles')
