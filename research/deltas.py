# SPDX-License-Identifier: MPL-2.0
"""Compact, content-free differences in native checkpoints."""
from .probe import *
def diff(folder):
    prev={};last={}
    for p in sorted(Path(folder).glob('*.pages')):
        with Document(p) as d:
            m=d.body(1)
            records={r.oid:(r.kind,r.payloads) for r in d.objects.values() if not d.location[r.oid].startswith('Index/ViewState') and r.kind!=11006}
            changed=Counter(k for oid,(k,data) in records.items() if oid in prev and prev[oid][1]!=data)
            new=Counter(k for oid,(k,data) in records.items() if oid not in prev)
            removed=Counter(prev[oid][0] for oid in prev if oid not in records)
            b=d.body(m.rid(4)); maps={'body.'+str(n):b.all(n) for n in {f.n for f in b.fields}}
            maps.update({'doc.'+str(n):m.all(n) for n in {f.n for f in m.fields}})
            keys=sorted(x for x in set(maps)|set(last) if maps.get(x)!=last.get(x))
            if prev:print(p.stem,','.join(keys),'~',dict(changed),'+',dict(new),'-',dict(removed))
            prev,last=records,maps
if __name__=='__main__':
 import sys
 diff(sys.argv[1])
