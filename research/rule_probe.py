# SPDX-License-Identifier: MPL-2.0
"""Read-only table schema discovery in Apple’s installed public template samples."""
from zipfile import ZipFile
from .templates import files
from .probe import *
from pages_lab.wire import records,inflate
from pages_lab.archive import lzfse_decode
NUMBERS=Path('/Applications/Numbers Creator Studio.app/Contents/SharedSupport/Templates')
def numbers():
    return sorted(p for p in NUMBERS.glob('*/Traditional.nmbtemplate') if not
                  (p.parent.name.endswith('_PM') or p.is_symlink() or p.parent.is_symlink()))
def fetch(path,only=None):
    with ZipFile(path) as z:
        for n in z.namelist():
            if not n.startswith('Index/') or not n.endswith('.iwa') or only and only not in n:continue
            b=z.read(n)
            raw=lzfse_decode(b,64*1024**2) if b.startswith(b'bvx') else inflate(b)
            yield from records(raw)
def tabulate(paths):
    counts=Counter()
    samples={}
    for path in paths:
        for r in fetch(path,'Tables/DataList'):
            m=r.body
            if r.kind!=6005 or not m.all(3):continue
            key=m.get(1)
            counts[key]+=1
            samples.setdefault(key,(path.parent.name,fmt(Message(m.get(3)),2,48,1)[:130]))
    for key,n in sorted(counts.items()):
        print(key,n,*samples[key])
if __name__=='__main__':
    tabulate(files())
    print('Numbers cross-check')
    tabulate(numbers())
