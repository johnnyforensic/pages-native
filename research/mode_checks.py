# SPDX-License-Identifier: MPL-2.0
"""Check the logical result, accessible body cache, drawing layers and every page."""
from pathlib import Path
from pages_lab.archive import Document
from pages_lab.edit import check_edit
from pages_lab.compare import compare
from pages_lab.mode import cached_canvas
from pages_lab.proof import proof
from pages_lab.read import project
from pages_lab.snapshot import fingerprint
from pages_lab.util import load,require

ROOT=Path('evidence/modes')
EX=Path('examples')
ATLAS=EX/'Atlas.pages'
FLOW=Path('evidence/exports/AtlasFlow.pages')
BACK=Path('research/controls/611-return-layout.pages')
LETTER=Path('research/controls/612-passage-flow.pages')
PASSAGE=EX/'Passage.pages'
PLATE=EX/'Plate.pages'


def checks(scale=2):
    results={}
    for label,src,ref,native in [
        ('AtlasFlow',ATLAS,ATLAS,FLOW),('PassageFlow',PASSAGE,PASSAGE,LETTER),
        ('PlateFlow',PLATE,PLATE,None),('NoBody',FLOW,ATLAS,BACK),
        ('RestoreBody',BACK,ATLAS,FLOW),('NoBodyLetter',LETTER,PASSAGE,PASSAGE)]:
        plan=load(ref.with_suffix('.proof.json'))
        # Each reference here is already a full, one-to-one page sequence.
        # Plate's own proof map targets its earlier two-page source Atlas.
        if ref==PLATE:
            require(plan.pop('reference_pages')==[1,1,2],'unexpected source map')
        patch=load(ROOT/(label+'.patch.json'))
        out=ROOT/(label+'.pages')
        with Document(out) as d:
            result=check_edit(src,patch,d)
            expect=patch['operations'][0]
            m=project(d)
            doc=m['document']
            require(doc['mode']==expect['to'] and len(m['fixed_pages'])==expect['pages'],'mode mismatch')
            w,h=doc['size']
            g=doc['margins']
            view=cached_canvas(d,expect['pages'],doc['mode'],(w-g['left']-g['right'],h-g['top']-g['bottom']))
            result['cached_body_frames']=None if not view else (expect['pages'] if doc['mode']=='flow' else 0)
            if native:
                result['comparison']=compare(out,native,native_save=True)
                require(result['comparison']['ok'],'unexpected native conversion difference')
                with Document(native) as n:
                    require(n.of_kind(10012)[0].payloads==d.of_kind(10012)[0].payloads,'options differ')
                    if view and n.of_kind(10131):
                        require(n.of_kind(10131)[0].payloads==view.payloads,'cache differs')
                        result['cache_payload_match']=True
            render=proof(d,out.with_suffix('.pdf'),plan,reference=ref.with_suffix('.pdf'),scale=scale)
            require(all(x['identical'] for x in render['comparison']),'mode switch moved artwork')
            results[label]=dict(archive=result,proof=render,sha256=fingerprint(out)['sha256'])
    for native,label,ref in [(BACK,'NativeBlankLayout',ATLAS),(LETTER,'NativePassageFlow',PASSAGE)]:
        with Document(native) as d:
            render=proof(d,ROOT/(label+'.pdf'),load(ref.with_suffix('.proof.json')),reference=ref.with_suffix('.pdf'),scale=scale)
            require(all(x['identical'] for x in render['comparison']),'native control moved artwork')
            results[label]=dict(proof=render,sha256=fingerprint(native)['sha256'])
    return results


if __name__=='__main__':
    report=checks()
    print(len(report),'opens and',sum(t['proof']['pages'] for t in report.values()),'identical rendered pages')
