# SPDX-License-Identifier: MPL-2.0
"""Inventory bounded native path/fill signatures in the installed free Pages templates."""
from pathlib import Path
from collections import Counter,defaultdict
from pages_lab.archive import Document
from pages_lab.wire import Message
from pages_lab.drawing import read_path
from research.templates import files


def signature(m):
    return ','.join(str(f.n) for f in m.fields)


def study():
    found=defaultdict(Counter)
    sample=defaultdict(dict)
    def add(cat,sig):
        found[cat][sig]+=1
        if len(sample[cat].setdefault(sig,[]))<2:
            sample[cat][sig].append((p.parent.name,p.name,r.oid))
    for p in files():
        with Document(p) as d:
            for r in d.objects.values():
                if r.kind==2011 and not r.body.get(6):
                    base=r.body.sub(1)
                    path=base.sub(3)
                    k=signature(path)
                    add('source',k)
                    add('shape',signature(base))
                    if path.get(5):
                        q=read_path(path)
                        if q:
                            commands=tuple(c[0] for c in q['commands'])
                            add('path',','.join(map(str,commands[:12]))+('+' if len(commands)>12 else ''))
                            add('commands',str(len(commands)))
                            if commands.count(5)>1:add('compound',signature(path.sub(5)))
                            if 5 not in commands:add('open',signature(path.sub(5)))
                        else:add('unknown_path',signature(path.sub(5)))
                    else:
                        for f in path.fields:
                            if f.n>2 and f.wire==2:add('param'+str(f.n),signature(Message(f.value)))
                elif r.kind==2025:
                    props=r.body.sub(1,11)
                    add('graphic_fill',signature(props.sub(1)))
                    add('graphic_fields',signature(props))
                    if r.infos[0].packed(6):add('graphic_resource',signature(props.sub(1)))
                elif r.kind in (2021,2022):
                    props=r.body.sub(11)
                    if r.infos[0].packed(6):add('text_resource'+str(r.kind),signature(props))
    return {k:[(sig,count,sample[k][sig]) for sig,count in group.most_common()] for k,group in found.items()}


if __name__=='__main__':
    import json
    print(json.dumps(study()))
