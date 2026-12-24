# SPDX-License-Identifier: MPL-2.0
"""Reconcile the model, merge records and projected contents with native Pages saves."""
from pathlib import Path
from tempfile import TemporaryDirectory
from .arrange import file
from pages_lab.archive import Document
from pages_lab.compare import compare
from pages_lab.edit import edit
from pages_lab.grid import validate_index
from pages_lab.merge import pieces,link_ids,ENGINE,TAG
from pages_lab.formulas import parse_range
from pages_lab.read import project
from pages_lab.snapshot import fingerprint
from pages_lab.table_writer import DRAWABLE,MODEL
from pages_lab.util import require


def checks():
    result={}
    for idx,region in ((57,'B2:C2'),(59,'B3:B4'),(60,'B3:C4')):
        with Document(file(idx)) as d:
            validate_index(d,project(d)['objects'][DRAWABLE]['table'])
            model=d.body(MODEL)
            k=model.sub(47,2,3).get(1)
            rect,root,engine,children=pieces(parse_range(region),k)
            real=d.body(TAG)
            ids=[real.sub(n).rid(1) for n in (13,15)]
            require(model.get(47)==rect.raw and link_ids(root,ids).raw==real.raw
                    and d.body(ENGINE).get(7)==engine.raw
                    and all(d.body(oid,proto.kind).raw==body.raw for (proto,body),oid in zip(children,ids,strict=True)),
                    'native merge structures differ')
            result[str(idx)]=dict(range=region,serial=k,matching_structures=5)
    with TemporaryDirectory() as tmp:
        for ix,op in [(57,'unmerge'),(58,'merge')]:
            source=file(ix)
            target=file(115-ix)
            out=Path(tmp)/(op+'.pages')
            spec=dict(source_sha256=fingerprint(source)['sha256'],operations=[
                dict(op=op,object=DRAWABLE,range='B2:C2',label='2\t3.75')])
            data=edit(source,spec,out)
            semantic=compare(out,target,native_save=True)
            require(data['replay'] and semantic['ok'] and not data['warnings'],'native table projection differs')
            with Document(out) as d:
                require(d.body(MODEL).sub(47,2).get(2)==(1 if ix==57 else 2),
                        'merge history sequence changed')
                with Document(target) as reference:
                    identical=sum(d.objects[k].encode()==reference.objects[k].encode()
                                  for k in (MODEL,TAG,ENGINE))
                    if ix==57:
                        require(all(d.objects[k].encode()==reference.objects[k].encode() for k in (MODEL,TAG))
                                and d.body(ENGINE).put(9,reference.body(ENGINE).get(9),1).raw==reference.body(ENGINE).raw,
                                'unmerge differs beyond the calculation timestamp')
            result[op]=dict(semantic_match=True,replay=True,identical_model_and_maps=identical)
    return result


if __name__=='__main__':print(checks())
