# SPDX-License-Identifier: MPL-2.0
"""Independent Pages controls for title, outline, grid, fill and whole-table preset."""
from pathlib import Path
from tempfile import TemporaryDirectory

from pages_lab.archive import Document
from pages_lab.compare import compare, native
from pages_lab.edit import edit
from pages_lab.read import table
from pages_lab.snapshot import fingerprint
from pages_lab.table_writer import DRAWABLE, MODEL
from pages_lab.util import require
from pages_lab.wire import ref
from .arrange import file

DIAG=Path('evidence/diagnostics')
VISIBILITY=('body_horizontal','body_vertical','header_column_horizontal','header_row_vertical')
SERIES=[(588,DIAG/'Survey.pages',{'show_title':True}),(589,file(588),{'outline_title':True}),
        *((i,file(i-1),{'gridlines':{key:False}}) for i,key in enumerate(VISIBILITY,590)),
        (594,file(593),{'alternating_rows':False}),(595,file(594),{'name':'West Bank Survey'}),
        *((i,file(i-1) if i>596 else DIAG/'Border.pages',{'preset':name})
          for i,name in enumerate(('blue','green','red','orange','plain','gray'),596)),
        (602,DIAG/'Border.pages',{'gridlines':{'footer_row_vertical':False}}),
        *((i,file(i-1),{'outline':{'width':w}}) for i,w in enumerate((.5,.75,1),603)),
        (606,file(605),{'outline':{'visible':False}}),
        (607,file(606),{'outline':{'visible':True,'width':.35}}),
        (608,file(607),{'outline':{'color':[0.001130764838308096,0.30124688148498535,0.5000000596046448]}}),
        (609,file(608),{'outline':{'width':.5}}),
        (610,file(609),{'stripe_fill':[0.45002204179763794,0.9904654622077942,0.9161600470542908]})]


def checks():
    reports={}
    with TemporaryDirectory(prefix='pages-table-preset-') as tmp:
        for i,base,target in SERIES:
            with Document(base) as d:
                before=table(d,MODEL)['appearance']
                old={k:({n:before[k][n] for n in v} if type(v)==dict else before[k]) for k,v in target.items()}
            op={'op':'table_style','object':DRAWABLE,'from':old,'to':target}
            spec=dict(operations=[op],source_sha256=fingerprint(base)['sha256'])
            out=Path(tmp)/f'{i}.pages'
            result=edit(base,spec,out)
            require(result['replay'] and not result['warnings'],f'failed replay {i}')
            with Document(out) as x,Document(file(i)) as y:
                got=native(x,y,ops=[op])
                require(got['ok'],f'table change {i} differs in {got["differences"][:3]}')
                a,b=x.objects[MODEL],y.objects[MODEL]
                k,j=a.body.rid(3),b.body.rid(3)
                require(sorted(a.body.put(3,ref(j)).fields,key=lambda f:f.n)==sorted(b.body.fields,key=lambda f:f.n)
                        and [j if v==k else v for v in a.infos[0].packed(5)]==b.infos[0].packed(5)
                        and x.objects[k].header.put(1,j).raw==y.objects[j].header.raw
                        and x.objects[k].payloads==y.objects[j].payloads,
                        f'model or style fields differ in control {i}')
                reports[str(i)]=dict(properties=list(target),native_match=True,model_fields=True,
                                     all_style_bytes=True,reference_sequence=True,
                                     override_id_changed=k!=j)
    return reports


if __name__=='__main__':print(len(checks()),'native table style changes matched')
