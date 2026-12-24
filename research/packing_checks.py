# SPDX-License-Identifier: MPL-2.0
"""Exercise lossless compaction on the public-within-the-lab synthetic controls only."""
from pathlib import Path
from tempfile import TemporaryDirectory
from pages_lab.archive import Document
from pages_lab.packing import package
from pages_lab.snapshot import fingerprint
from pages_lab.util import require,dump


def checks():
    cases={}
    with TemporaryDirectory(prefix='pages-lossless-') as root:
        for source in sorted(Path('examples').glob('*.pages')):
            candidate=Path(root)/source.name
            item=package(source,candidate,'single',compact=True)
            require(fingerprint(candidate)['sha256']==item['output_sha256'],'incorrect publication digest')
            if source.stem in ('Garden','Atlas','Essay','ChartBook','Motion'):
                folder=Path(root)/('group-'+source.name)
                single=Path(root)/('back-'+source.name)
                pkg=package(candidate,folder,'package')
                back=package(folder,single,'single')
                require(pkg['members']==pkg['identical_members'] and back['output_sha256']==item['output_sha256'],
                        'unchanged member conversion failed')
                item['directory_round_trip']=True
            cases[source.stem]=item
    require('Garden' in cases and cases['Garden']['compacted_streams']>0,'missing compacted example')
    return cases


def totals(cases):
    return dict(compaction_trials=len(cases),
                compaction_smaller=sum(v['bytes_saved']>0 for v in cases.values()),
                compaction_bytes_saved=sum(v['bytes_saved'] for v in cases.values()),
                compaction_unchanged_records=sum(v['unchanged_records'] for v in cases.values()),
                directory_round_trips=sum('directory_round_trip' in v for v in cases.values()))


if __name__=='__main__':print(dump(totals(checks())).decode())
