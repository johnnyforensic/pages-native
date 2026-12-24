# SPDX-License-Identifier: MPL-2.0
"""Compare native preset geometries, stroke records and measured control point structures."""
from pathlib import Path
from pages_lab.archive import Document
from pages_lab.util import require, dump
from pages_lab.masks import path_info,preset
from pages_lab.paths import xy
from pages_lab.drawing import read_path


def checks():
    cases={}
    for key in range(119,131):
        with Document(next(Path('research/controls').glob(f'{key}-*.pages'))) as d:
            t=d.of_kind(3006)[0].body.sub(2)
            name=path_info(t)['shape']
            wh=xy(t.sub(*next((a,b) for a,b in [(3,3),(4,3),(5,2),(6,1)] if t.get(a))))
            built=preset(name,*wh,{})
            exact=t.raw==built.raw
            require(exact or name=='oval','preset bytes differ')
            if name=='oval':
                # Apple starts at 45 degrees. Our ellipse begins at the top.
                # Check the actual cubic curves, not the bounding box of the controls.
                for path in (t,built):
                    rows=read_path(path)['commands']
                    x,y=rows[0][1:]
                    for code,a,b,c,e,u,v in rows[1:5]:
                        require(code==4,'expected a cubic arc')
                        for n in range(41):
                            t=n/40
                            z=1-t
                            xx=x*z**3+3*a*t*z*z+3*c*t*t*z+u*t**3
                            yy=y*z**3+3*b*t*z*z+3*e*t*t*z+v*t**3
                            require(abs((((xx-50)**2+(yy-50)**2)**.5)-50)<.015,'curve exceeds circle tolerance')
                        x,y=u,v
            cases[name]=dict(control=key,exact=exact,verified=True)
    return cases


def template_shapes(d,m):
    """Check local line encoding, including the zero extent of axis-aligned strokes."""
    from collections import Counter
    from pages_lab.paths import path_data
    counts=Counter()
    from pages_lab.paths import node_data
    from pages_lab.picture_fill import checked as validate_fill
    for style in d.of_kind(2025):
        if style.body.sub(1,11,1).get(3):
            counts['picture_fill']+=1
            if validate_fill(style):counts['picture_fill_exact']+=1
    for obj in m['objects'].values():
        if obj['kind']!='shape':continue
        tag=obj.get('geometry_kind','unmodeled')
        counts[tag]+=1
        if tag in ('line','curve','compound','polyline'):
            p=obj['path']
            if tag=='curve':
                from pages_lab.paths import tight_box
                box=tight_box(p['commands'])
                if max(abs(a-b) for a,b in zip(box,[0,0,*p['natural_size']]))<.01:
                    counts['curve_bounds']+=1
            if path_data(*p['natural_size'],p['commands']).raw==d.body(obj['id']).sub(1,3).raw:
                counts[tag+'_exact']+=1
        if tag=='control_path':
            if node_data(obj['control_path']).raw==d.body(obj['id']).sub(1,3).raw:
                counts['control_path_exact']+=1
            for c in obj['control_path']['contours']:
                for node in c['nodes']:counts['node_code_'+str(node['node_code'])]+=1
            counts['control_contours']+=len(obj['control_path']['contours'])
            counts['control_nodes']+=sum(len(c['nodes']) for c in obj['control_path']['contours'])
    return dict(counts)


if __name__=='__main__':print(dump(checks()).decode())
