# SPDX-License-Identifier: MPL-2.0
"""Local, read-only survey of the installed non-premium Apple Pages template index."""
from .probe import TEMPLATES,Counter,Message
from pages_lab.wire import inflate,records,FormatError
from zipfile import ZipFile
from collections import defaultdict
def survey():
    stats=defaultdict(list)
    docs=0
    for path in sorted(TEMPLATES.glob('*/Traditional.template')):
        n=path.parent.name
        if n.endswith('_PM') or '_RTL' in n: continue
        try:
            with ZipFile(path) as z:
                rr=list(records(inflate(z.read('Index/Document.iwa'))))
                m={r.oid:r for r in rr}
                b=m[m[1].body.rid(4)].body
                docs+=1
                for k in set(r.kind for r in rr):
                    if k in (2003,2004,2007,2008,2013,2014,2032,2043,2060,2062,3005,6000):stats[k].append(n)
                if any('Tables/' in f or 'TableModel' in f or 'Tile-' in f for f in z.namelist()):stats['tables'].append(n)
                if any(r.kind==2003 and r.body.get(2) in (1,2,3) for r in rr):stats['attachment offsets'].append(n)
                if any(r.kind==3005 and not r.body.rid(5) for r in rr):stats['unmasked image'].append(n)
                if any(r.kind==2011 and not r.body.get(6) for r in rr):stats['shape'].append(n)
                if any(r.kind==3097 and r.body.fields for r in rr):stats['caption'].append(n)
                if any(r.kind==10011 and r.body.get(30) for r in rr):stats['background'].append(n)
                for k in (6,7,12,16,21,22,23):
                    if len(b.sub(k).all(1))>1 or (k in (16,21,22,23) and b.get(k)):stats['body '+str(k)].append(n)
        except (KeyError,ValueError):continue
    print(docs,'traditional templates')
    for k,v in stats.items():print(k,len(v),v[:5])
if __name__=='__main__':survey()
