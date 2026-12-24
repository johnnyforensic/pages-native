# SPDX-License-Identifier: MPL-2.0
"""Aggregate field shapes from the installed, nonpremium built-in Pages templates only."""
from collections import Counter
from .templates import files
from pages_lab.archive import Document
from pages_lab.wire import scalar
from urllib.parse import urlsplit


def survey():
    paper=Counter()
    links=Counter()
    attrs=Counter()
    types=Counter()
    rows=Counter()
    shapes=Counter()
    for file in files():
        with Document(file) as d:
            doc=d.body(1)
            key=doc.string(44),doc.get(42),round(scalar(doc.get(30)),2),round(scalar(doc.get(31)),2)
            paper[key]+=1
            types.update(r.kind for r in d.objects.values())
            for item in d.of_kind(2032):
                links[(urlsplit(item.body.string(2,'')).scheme,tuple(v.n for v in item.body.fields))]+=1
            for item in d.of_kind(2035):
                attrs[('mark',tuple(f.n for f in item.body.fields))]+=1
            for item in d.of_kind(3005):
                attrs[('image',tuple(f.n for f in item.body.fields))]+=1
            for item in d.of_kind(6001):
                m=item.body
                rows[m.get(9),m.get(10),m.get(11),m.get(12)]+=1
            for item in d.of_kind(2011):
                p=item.body.sub(1,3)
                shapes[tuple(f.n for f in p.fields)]+=1
    return paper,links,attrs,types,rows,shapes


if __name__=='__main__':
    paper,links,attrs,types,rows,shapes=survey()
    print('Paper',paper)
    print('Links',links)
    print('Attributes',attrs.most_common(15))
    print('Records',sorted(types.keys()))
    print('Table headers',rows.most_common(16))
    print('Paths',shapes.most_common(12))
