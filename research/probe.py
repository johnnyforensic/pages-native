# SPDX-License-Identifier: MPL-2.0
"""Inspect synthetic Pages structures. Pass an Apple template directory name or a lab path."""
from pathlib import Path
from collections import Counter
from pages_lab.archive import Document
from pages_lab.wire import Message, FormatError, scalar, field, ref, unpacked

TEMPLATES=Path('/Applications/Pages Creator Studio.app/Contents/SharedSupport/Templates')
def template(name='Blank',iso=False):
    path=Path(name)
    return Document(path if path.exists() else TEMPLATES/name/('ISO.template' if iso else 'Traditional.template'))
def fmt(m,depth=3,limit=110,repeat=12):
    out=[]
    ns=Counter()
    for f in m.fields:
        ns[f.n]+=1
        if ns[f.n]>repeat:
            if ns[f.n]==repeat+1:
                out.append(f'{f.n}:…{len(m.all(f.n))} total')
            continue
        v=f.value
        if f.wire==0:
            value=str(v)
        elif f.wire in (1,5):
            value=f'{scalar(v):.6g}'+('f' if f.wire==5 else 'd')
        elif not v:
            value='{}'
        else:
            try:
                s=v.decode('utf8')
                if not all(c.isprintable() or c in '\n\t\f\u2028\ufffc\u200b\u2029' for c in s): raise ValueError
                value=repr(s[:limit]+('…' if len(s)>limit else ''))
            except ValueError:
                try:
                    if depth<=0: raise FormatError()
                    value=fmt(Message(v),depth-1,limit,repeat)
                except FormatError:
                    value=v[:min(limit,16)].hex()+('…'+str(len(v)) if len(v)>16 else '')
        out.append(str(f.n)+':'+value)
    return '{'+' '.join(out)+'}'
def show(d,*ids,depth=3,skip=(),repeat=8,info=False,limit=95):
    for oid in ids:
        rec=d.objects[oid]
        m=rec.body
        if skip:
            m=Message(b''.join(x.raw for x in m.fields if x.n not in skip))
        print(oid,rec.kind,fmt(m,depth,limit,repeat))
        if info: print('   info',fmt(rec.infos[0],depth,limit,repeat),rec.infos[0].packed(5))
def ids(d,*kinds):
    return [r.oid for r in d.objects.values() if r.kind in kinds]
def root(d):
    show(d,1,skip=(15,))
    print('refs',[(f.n,Message(f.value).get(1),d.objects[Message(f.value).get(1)].kind) for f in d.body(1).fields if f.wire==2 and f.n not in (15,43,44) and len(f.value)>1 and f.value[0]==8 and Message(f.value).get(1) in d.objects])
    show(d,d.body(1).rid(4),*ids(d,10011,10010,10012,10015,10016,10017,10143),depth=4,repeat=4)
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('name')
    p.add_argument('--iso',action='store_true')
    p.add_argument('-i','--ids',type=int,nargs='+')
    p.add_argument('-k','--kinds',type=int,nargs='+')
    p.add_argument('-d','--depth',type=int,default=4)
    p.add_argument('--info',action='store_true')
    p.add_argument('--skip',type=int,nargs='*',default=[])
    args=p.parse_args()
    with template(args.name,args.iso) as d:
        if not args.ids and not args.kinds: root(d)
        else: show(d,*(args.ids or []),*ids(d,*(args.kinds or [])),depth=args.depth,skip=args.skip,info=args.info)
