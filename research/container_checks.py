# SPDX-License-Identifier: MPL-2.0
"""Recreate three byte-proven containers. Compare the archived native save and PDF."""
from pathlib import Path
from tempfile import TemporaryDirectory
from pages_lab.archive import Document
from pages_lab.compare import compare
from pages_lab.packing import package
from pages_lab.proof import proof
from pages_lab.snapshot import fingerprint
from pages_lab.util import load,require


def checks(scale):
    root=Path('evidence/containers')
    base=Path('examples/Garden.pages')
    result={}
    for label,kind in [('Slim','single'),('Folder','folder'),('Bundle','package')]:
        after=root/('Garden'+label+'.pages')
        with TemporaryDirectory(prefix='pages-container-') as tmp:
            before=Path(tmp)/'Work.pages'
            report=package(base,before,kind,compact=label=='Slim',smaller=label=='Slim')
            require(report==load(after.with_suffix('.check.json')),'container output changed')
            match=compare(before,after,native_save=True)
            require(match['ok'],'modeled content changed during package conversion')
            with Document(after) as d:
                require(d.container=='zip+Index','expected saved single-file conversion')
                native=proof(d,after.with_suffix('.pdf'),load(base.with_suffix('.proof.json')),
                             reference=base.with_suffix('.pdf'),scale=scale)
            require(all(row['identical'] for row in native['comparison']),'package render changed')
            result[label]=dict(prepared=report,semantic_match=match,
                               after_sha256=fingerprint(after)['sha256'],saved_as='zip+Index',
                               native=native,identical=native['comparison'])
    return result


if __name__=='__main__':print('verified',list(checks(2)))
