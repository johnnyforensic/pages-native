# SPDX-License-Identifier: MPL-2.0
"""Selection, independence and recovery for native whole-object editing."""
from pathlib import Path
from pages_lab.archive import Document
from pages_lab.compare import compare
from pages_lab.proof import proof
from pages_lab.read import project
from pages_lab.util import load,require


def capture(path,kind,n):
    with Document(path) as d:
        model=project(d,True)
        by_id={v['id']:v for v in model['objects'].values() if v['kind']==kind}
        require(len(by_id)==n,'unexpected object count')
        body,=[s['text'] for s in model['stories'].values() if s['role']=='body']
        return by_id,body


def check_copy(original,other,changed):
    kind=original['kind']
    require(original['box']==other['box'] and original['wrap']==other['wrap'] and
            original['id']!=other['id'],'wrong copy geometry or object identity')
    base,copy=original[kind],other[kind]
    if kind=='table':
        require(base['model_id']!=copy['model_id'] and copy['name']==base['name']+'-1'
                and base['cells']==copy['cells'] and len(base['cells'])==20
                and not base['formula_cells'] and not copy['formula_cells']
                and copy['row_heights']==base['row_heights'] and copy['column_widths']==base['column_widths']
                and not base['appearance']['show_title'] and copy['appearance']['show_title']==changed,
                'expected distinct title and identical five-by-four literal grid')
        a,=original['anchors']
        b,=other['anchors']
        require(a['attachment_id']!=b['attachment_id'] and b['storage_id']==a['storage_id']
                and b['offset']==a['offset']+1,'wrong attachment or inline location')
        return copy['model_id']
    require(base['settings_id']!=copy['settings_id'] and base['type']==copy['type']=='line'
            and base['grid']==copy['grid'] and base['options']['20']==1
            and copy['options']==dict(base['options'],**{'20':int(not changed)})
            and base['palette']==copy['palette'] and base['style_id']==copy['style_id'],
            'expected identical plot data and independent settings')
    return copy['settings_id']


def checks(scale=2):
    out={}
    root=Path('research/controls')
    for kind,src,start in [('chart',Path('research/inputs/Curve.pages'),919),
                           ('table',Path('evidence/diagnostics/Survey.pages'),922)]:
        objs,body=capture(src,kind,1)
        oid,=objs
        ids=[]
        for i in range(3):
            path,=root.glob(f'{start+i}-*.pages')
            after,text=capture(path,kind,1 if i==2 else 2)
            require(after.pop(oid)==objs[oid],'original unexpectedly changed')
            if i==2:
                require(text==body,'body did not return to original state')
                break
            other,=after.values()
            ids.append((other['id'],check_copy(objs[oid],other,bool(i))))
            require(text==(body.replace('\ufffc','\ufffc\ufffc') if kind=='table' else body),
                    'unexpected change to body during duplication')
        require(ids[0][0]==ids[1][0],'changed duplicate identity')
        # Pages reassigns chart settings when hiding the legend, stable table model for Title.
        require((ids[0][1]!=ids[1][1])==(kind=='chart'),'unexpected secondary record changes')
        result=compare(src,path,native_save=True)
        require(result['ok'] and result['semantic_match'],'native removal changed unrelated content')
        plan=load(src.with_suffix('.proof.json')) if kind=='table' else {
            'pages':1,'markers':[{'page':1,'text':k} for k in ('Morning','Evening','Sage','Thyme')]}
        with Document(path) as d:
            native=proof(d,path.with_suffix('.pdf'),plan,scale=scale,reference=src.with_suffix('.pdf'))
        require(all(p['identical'] for p in native['comparison']),'changed pagination or pixels')
        row=dict(controls=list(range(start,start+3)),original=oid,duplicate=ids[0][0],
                 separate_models=[v[1] for v in ids],comparison=result,native=native,identical=native['comparison'])
        if kind=='chart':
            with Document(src) as d:row['source_proof']=proof(d,src.with_suffix('.pdf'),plan,scale=scale)
        out['Duplicate'+kind.title()]=row
    return out


if __name__=='__main__':
    for scale in (1,2):
        for key,v in checks(scale).items():
            print(key,scale,v['controls'],v['original'],v['duplicate'],v['identical'])
