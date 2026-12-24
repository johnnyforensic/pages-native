# SPDX-License-Identifier: MPL-2.0
"""Compare tags with source objects across the synthetic Pages exports."""
from pathlib import Path
from collections import Counter
from pages_lab.archive import Document
from pages_lab.read import project
from pages_lab.tags import inspect_many, analyze
from pages_lab.util import load, require, dump

def checks():
    paths=sorted(Path('examples').glob('*.pdf'))
    require({'Atlas','Garden','Essay','Counts','ChartBook','Notebook','Index'}<={f.stem for f in paths},
            'missing required PDF tag references')
    cases={}
    for n in range(0,len(paths),30):
        batch=paths[n:n+30]
        for file,records in zip(batch,inspect_many(batch),strict=True):
            spec=dict(marked=True,structure_tree=True,suspects=False,
                      descriptions_match=True,table_grids_match=True)
            plan=file.with_suffix('.tags.json')
            if plan.exists():
                spec.update(load(plan))
            proof=file.with_suffix('.proof.json')
            tables=load(proof).get('tables',[]) if proof.exists() else []
            if any('segments' in v for v in tables):
                # A fragment match is a separate positive assertion. Preserve
                # the warning that the PDF has no single logical grid.
                require(all('segments' in v for v in tables),'mixed tag layout needs a plan')
                spec.update(table_grids_match=False,table_segments=tables)
            named={'Counts':{'TH':14,'TD':40}, 'Essay':{'H1':5}, 'Index':{'TOC':1},
                   'Atlas':{'Document':1}, 'Notebook':{'Document':1}}
            if file.stem in named:
                spec['roles']=named[file.stem]
            with Document(file.with_suffix('.pages')) as d:
                result=analyze(project(d),records,spec)
            require(not result['unrecognized'],'unrecognized tag group in '+file.name)
            cases[file.stem]=result
    return cases

def totals(cases):
    totals=Counter()
    for c in cases.values():
        totals.update(dict(export_tag_trees=1, structure_nodes=c['nodes'],
                           description_labels=c['descriptions']['matched'],
                           matched_header_grids=c['tables']['matching_header_grids'],
                           matched_table_fragments=c['tables'].get('observed_fragments',0),
                           resolved_parent_trees=int(c['parent_tree']),
                           document_languages=int(c['language_present']),
                           tag_indexed_pages=c['indexed_pages']))
    return dict(totals)

if __name__=='__main__':
    print(dump(totals(checks())).decode())
