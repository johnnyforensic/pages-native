# SPDX-License-Identifier: MPL-2.0
"""Locally present Core Text faces. Exact PostScript name selection only."""
from __future__ import annotations
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
import json
import subprocess

from .util import require, fields, string, flag
from .wire import FormatError
from .snapshot import fingerprint


@lru_cache(maxsize=1)
def inventory():
    try:
        result=subprocess.run(['/usr/bin/xcrun','swift',str(Path(__file__).with_suffix('.swift').resolve())],
            stdin=subprocess.DEVNULL,capture_output=True,timeout=90)
    except subprocess.TimeoutExpired as e:
        raise FormatError('Core Text inventory timed out') from e
    require(result.returncode==0,'local Core Text inventory failed. Check the installed Xcode tools.')
    rows=json.loads(result.stdout)
    require(isinstance(rows,list) and 0<len(rows)<100000,'unexpected font inventory')
    indexed=defaultdict(list)
    for row in rows:
        indexed[row['postscript']].append(row)
    result={}
    for name,variants in indexed.items():
        active=[v for v in variants if v['source']=='collection']
        records=active or variants
        key=lambda x:(x['family'],x['style'],x['bold'],x['italic'],x['color'],x['monospace'])
        first=min(records,key=key)
        result[name]=dict(first,ambiguous=len(set(map(key,records)))>1)
    return result


def lookup(query=''):
    query=string(query,limit=128,allow_empty=True).casefold().split()
    data=inventory()
    rows=[row for row in data.values() if all(s in
        ' '.join([row['family'],row['style'],row['postscript']]).casefold() for s in query)]
    return dict(faces=len(data),families=len(set(x['family'] for x in data.values())),
                matched=len(rows),unambiguous=sum(not x['ambiguous'] for x in rows),
                results=sorted(rows,key=lambda x:(x['family'].casefold(),x['postscript'])))


def exact(spec,*,cell=False):
    fields(spec['font'],{'postscript'},{'postscript'})
    name=string(spec['font']['postscript'],limit=255)
    row=inventory().get(name)
    require(row and not row['ambiguous'] and not row['color'],'use a unique installed local text face')
    for k in ('bold','italic'):
        if k in spec:
            require(flag(spec[k])==row[k],'the selected face has different traits')
    if cell:
        require(not row['bold'] and not row['italic'],'use a regular exact face for a cell override')
    return row


def check(d,pdf=None,required=()):
    from .read import project
    from .proof import inspect_pdf
    start=fingerprint(d.path)
    available=inventory()
    model=project(d)
    styles=model['styles']
    catalog=Counter(x['font'] for x in styles.values() if x.get('font'))
    from .drawing import FONTS
    cells=Counter()
    for obj in model['objects'].values():
        for cell in obj.get('table',{}).get('cells',[]):
            choice=cell.get('cell_style',{}).get('font')
            if not choice:continue
            name=choice['postscript'] if isinstance(choice,dict) else FONTS[choice][0]
            cells[name]+=1
    used=set(catalog)|set(cells)
    pages=defaultdict(set)
    bindings={}
    if pdf:
        before=fingerprint(pdf)
        for page in inspect_pdf(pdf):
            for run in page['fonts']:
                if run.get('font'):pages[run['font']].add(page['page'])
        require(before==fingerprint(pdf),'PDF changed while checking faces')
        bindings['pdf_sha256']=before['sha256']
    for name in required:
        string(name,limit=255)
        require(name in used and name in available and not available[name]['ambiguous'],
                'required font missing from source styles, unavailable or ambiguous')
        if pdf:require(name in pages,'requested face absent from the PDF')
    require(start==fingerprint(d.path),'input changed during font check')
    return dict(ok=True,source_sha256=start['sha256'],**bindings,styles=dict(sorted(catalog.items())),
                cell_overrides=dict(sorted(cells.items())),
                pdf_pages={k:sorted(v) for k,v in sorted(pages.items())} if pdf else None,
                locally_unresolved=sorted(used-available.keys()),
                ambiguous=sorted(name for name in used&available.keys() if available[name]['ambiguous']),
                only_in_pdf=sorted(set(pages)-used) if pdf else None,
                only_in_styles=sorted(used-set(pages)) if pdf else None,
                required=list(required),scope='Projected styles and PDFKit runs. Verify specific markers and fallback glyphs separately.')
