# SPDX-License-Identifier: MPL-2.0
"""Capture only the two local blank template graphs used by the writer."""
from hashlib import sha256
from pathlib import Path
from .probe import TEMPLATES,Document
from pages_lab.archive import write_new
from pages_lab.util import require
from pages_lab.graph import PINS
def main():
    for name,template in (('flow','Blank'),('layout','21_Blank_Layout')):
        source=TEMPLATES/template/'Traditional.template'
        raw=source.read_bytes()
        with Document(source) as d:
            require(not any(r.body.get(3) for r in d.of_kind(2001)) and not any(p.startswith('Data/') for p in d.source),'nonempty control')
            require(d.body(d.body(1).rid(7)).get(1)==int(name=='flow'),'mode mismatch')
        target=Path('research/controls')/(name+'.template')
        require(sha256(raw).hexdigest()==PINS[target.name], 'Installed Pages blank template differs from the verified build: '+name)
        if target.exists():
            require(target.read_bytes()==raw,'version differs, review before repinning')
        else:
            write_new(target,raw)
        print(name,sha256(raw).hexdigest())
if __name__=='__main__':main()
