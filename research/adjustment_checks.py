# SPDX-License-Identifier: MPL-2.0
"""Verify exact parameters and all rendition bytes against independent Pages states."""
from tempfile import TemporaryDirectory
from pathlib import Path
from pages_lab.archive import Document
from pages_lab.read import project
from pages_lab.edit import edit, check_edit
from pages_lab.snapshot import fingerprint
from pages_lab.util import require,dump
from pages_lab.wire import Message,ref

OID=1732770


def control(i):
    return next(Path('research/controls').glob(f'{i}-*.pages'))


def source(i):
    path=control(i)
    with Document(path) as d:
        spec=project(d)['objects'][OID]['adjustments']
    return dict(asset='photo',object=OID,source_sha256=fingerprint(path)['sha256'],
                parameters_sha256=spec['parameters_sha256'])


def operations(i,j):
    return (dict(source_sha256=fingerprint(control(i))['sha256'],
                operations=[{'op':'image_adjustments','object':OID,
                 'from':source(i)['parameters_sha256'] if i!=131 else None,
                 'to':source(j) if j!=131 else 'reset'}]),
            {'photo':control(j)} if j!=131 else {})


def checks():
    cases={}
    for i,j in ((131,132),(132,133),(133,134),(134,131),(132,131),(131,134)):
        spec,media=operations(i,j)
        with TemporaryDirectory(prefix='pages-adjust-') as root:
            p=Path(root)/'Test.pages'
            report=edit(control(i),spec,p,media)
            with Document(p) as d,Document(control(j)) as expected:
                check_edit(control(i),spec,d,media)
                m=project(d,True)
                n=project(expected,True)
                a=m['objects'][OID]
                b=n['objects'][OID]
                require(a.get('adjustments')==b.get('adjustments') and a['assets'].keys()==b['assets'].keys(),
                        'adjustments or resource roles changed')
                require(all(m['media'][aid]['sha256']==n['media'][b['assets'][key]]['sha256']
                            for key,aid in a['assets'].items()),'rendition bytes differ')
                require(set(report['changed_records'])=={2,OID},'unrelated change')
                image=d.body(OID)
                aligned=image
                if j!=131:
                    aligned=aligned.put(15,ref(expected.body(OID).rid(15))).put(16,ref(expected.body(OID).rid(16)))
                require(bytes(aligned)==bytes(expected.body(OID)),'image body mismatch after data ID alignment')
                cases[f'{i}-{j}']=dict(assets=len(a['assets']),retired=report['retired_renditions'],
                                       exact_image_body=bytes(image)==bytes(expected.body(OID)),all_renditions_match=True)
    return cases


if __name__=='__main__':print(dump(checks()).decode())
