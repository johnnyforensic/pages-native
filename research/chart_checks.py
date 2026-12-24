# SPDX-License-Identifier: MPL-2.0
"""Direct conversions compared with native type changes retained in controls/charts."""
from pathlib import Path
from tempfile import TemporaryDirectory
from pages_lab.archive import Document
from pages_lab.graph import CONTROLS
from pages_lab.compare import compare
from pages_lab.edit import edit
from pages_lab.util import require


def checks():
    order=('column stacked-column bar stacked-bar line area stacked-area radar mixed two-axis '
           '3d-column 3d-stacked-column 3d-bar 3d-stacked-bar 3d-line 3d-area '
           '3d-stacked-area interactive-column interactive-bar').split()
    result={}
    for original,target in [*zip(order,order[1:]),('interactive-bubble','interactive-bubble-next')]:
        src=CONTROLS/'charts'/(original+'.pages')
        ref=CONTROLS/'charts'/(target+'.pages')
        op={'op':'chart_type','object':1732938,'from':original,'to':target}
        if target.endswith('-next'):op.update({'op':'chart_dataset','from':0,'to':1})
        patch={'operations':[op]}
        with TemporaryDirectory() as tmp:
            out=Path(tmp)/'edited.pages'
            info=edit(src,patch,out)
            require(info['replay'] and not info['warnings'],'bad chart replay')
            with Document(src) as s,Document(out) as generated,Document(ref) as saved:
                first,=s.of_kind(5021)
                got,=generated.of_kind(5021)
                want,=saved.of_kind(5021)
                require(first.body.sub(10000).get(7)==got.body.sub(10000).get(7)==want.body.sub(10000).get(7),
                        'chart data, IDs or source orientation changed')
                require(first.body.get(1)==got.body.get(1),'direct conversion changed geometry')
                all_bytes=got.encode()==want.encode()
                if not all_bytes:
                    # Substitute only the recorded native plot geometry. Every other
                    # field, fallback and message descriptor must still match.
                    aligned=got.body.within((1,),lambda m:m.put(1,want.body.sub(1,1)))
                    require(got.changed(aligned).encode()==want.encode(),'chart differs beyond plot geometry')
            result[original+' → '+target]={'complete_chart_record':all_bytes,'plot_geometry_differs':not all_bytes,
                                          'original_grid_bytes':True}
            if op['op']=='chart_dataset':
                require(compare(out,ref,native_save=True)['ok'],'dataset advance mismatch')
                result[original+' → '+target]['native_semantics']=True
    require(sum(row['complete_chart_record'] for row in result.values())==12,'control set changed')
    return result


if __name__=='__main__':print(len(checks()),'matched changes for the chart record')
