# SPDX-License-Identifier: MPL-2.0
"""Native line endpoint and stroke controls. No UI actions."""
from pathlib import Path
from pages_lab.archive import Document
from pages_lab.read import project
from pages_lab.compare import compare
from pages_lab.util import require
from pages_lab.snapshot import fingerprint
from .arrange import file

BASE=Path('research/inputs/Relief.pages')
OID=1732658
TIPS=['filled_arrow','filled_circle','simple_arrow','filled_diamond','open_arrow','filled_square',
      'open_square','open_circle','inverted_arrow','line','none','none','filled_arrow','filled_circle']
STROKES=['short','medium','long','rounded','solid','chalk','feathered','calligraphy','dry_brush','pen']


def operation(base,to,oid=OID):
    with Document(base) as d:source=project(d)['objects'][oid]['line_style']
    return {'op':'line_style','object':oid,'from':{k:source[k] for k in to},'to':to}


def change(n):
    if n<951:return {'start' if n in (938,947,950) else 'end':TIPS[n-937]}
    target=dict(pattern=STROKES[n-951])
    if n==956:target.update(width=8)
    return target


def verify(n):
    base=BASE if n==937 else file(n-1)
    op=operation(base,change(n))
    spec=dict(source_sha256=fingerprint(base)['sha256'],operations=[op])
    result=compare(base,file(n),spec,native_save=True)
    require(result['ok'] and not result['differences'],f'stroke {n} changed other properties')
    with Document(file(n)) as d:
        obj=project(d)['objects'][OID]
        attrs=obj['line_style']
        require(all(attrs[k]==v for k,v in op['to'].items()) and
                obj['box']==[112.,306.,568.,0.] and obj['description']=='Garden path',
                'wrong displayed line or geometry')
    return dict(properties=attrs,matched=True,style_ids=result['reassigned_styles'])


def checks():
    return {str(n):verify(n) for n in range(937,961)}


if __name__=='__main__':
    for n in range(937,961):print(n,verify(n)['properties'],flush=True)
