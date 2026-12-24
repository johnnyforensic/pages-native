# SPDX-License-Identifier: MPL-2.0
"""Read-only grid experiments on the synthetic capture series."""
from .probe import *
from struct import iter_unpack,unpack_from
from pages_lab.tables import scalar_cell
from hashlib import sha256


def grid(d):
    return d.body(1734877).sub(4)


def slot(d,r=2,c=2):
    tile=d.body(grid(d).sub(3,1).rid(2))
    row=next(m for m in map(Message,tile.all(5)) if m.get(1)==r-1)
    off=[v for v, in iter_unpack('<H',row.get(7))]
    start=off[c-1]
    if start==65535:return b''
    scale=4 if row.get(8) else 1
    end=next((p*scale for p in off[c:] if p!=65535),len(row.get(6)))
    return row.get(6)[start*scale:end]


def slot_flags(buf):
    if not buf:return 'empty'
    t=buf[1]
    n=unpack_from('<I',buf,8)[0]
    values=[]
    i=12
    for bit in range(32):
        if n&(1<<bit):
            size={0:16,1:8,2:8}.get(bit,4)
            value=buf[i:i+size]
            if bit<=2:
                if bit==0:value=scalar_cell(buf,{})
                else:value=unpack_from('<d',value)[0]
            else:value=int.from_bytes(value,'little')
            values.append((bit,value))
            i+=size
    if i!=len(buf):values.append(('trailing',buf[i:].hex()))
    return t,hex(n),values


def dump_grid(d):
    store=grid(d)
    for n in range(4,23):
        if n in (7,8,9,10,14):continue
        k=store.rid(n)
        if not k:continue
        print(n,k,d.objects[k].kind,fmt(d.body(k),4,49,3))


def delta(d):
    from pathlib import Path
    return {r.oid:(r.kind,sha256(r.encode()).hexdigest()[:12]) for r in d.objects.values() if 6000<=r.kind<7000}

