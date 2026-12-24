# SPDX-License-Identifier: MPL-2.0
"""Unicode text metrics by native story, role, revision reading and optional range."""
from collections import Counter
import json
from pathlib import Path
import subprocess

from .graphemes import boundaries
from .read import project
from .snapshot import fingerprint
from .text import units, starts, revision_text, utf16slice
from .util import require, num, enum
from .wire import FormatError


def measure(values):
    data=json.dumps(values,ensure_ascii=False).encode()
    require(len(data)<=96*1024**2 and len(values)<=40000,'text metric request is too large')
    argv=['/usr/bin/xcrun','swift',str(Path(__file__).with_suffix('.swift').resolve())]
    try:r=subprocess.run(argv,input=data,capture_output=True,timeout=120)
    except subprocess.TimeoutExpired as exc:raise FormatError('local text segmentation timed out') from exc
    require(r.returncode==0,'local Foundation text segmentation failed')
    found=json.loads(r.stdout)
    require(len(found)==len(values),'incomplete count result')
    return found


def statistics(d,storage=None,at=None,length=None,reading='current',pdf=None):
    enum(reading,('current','original','raw'))
    require((at is None)==(length is None) and (at is None or storage is not None),
            'a selection requires --storage, --at and --length together')
    before=fingerprint(d.path)
    model=project(d)
    main=model['document']['body_id']
    if storage is not None:
        require(storage=='body' or str(storage).isdecimal(),'choose body or a storage ID')
        storage=main if storage=='body' else int(storage)
        require(storage in model['stories'],'unknown storage ID')
    texts=[]
    notes=[]
    for oid,story in model['stories'].items():
        if storage is not None and storage!=oid:continue
        text=revision_text(d.body(oid),reading)
        if at is not None:
            size=units(text)
            num(at,0,size,integer=True)
            num(length,1,size-at,integer=True)
            prefix=utf16slice(text,0,at)
            selected=utf16slice(text,at,at+length)
            require(boundaries(text,[len(prefix),len(prefix)+len(selected)]),'selection cuts a composed character')
            text=selected
        if not text and oid!=main and storage is None:continue
        row=dict(utf16_units=units(text),paragraph_starts=len(starts(text)) if text else 0,
                 paragraph_breaks=text.count('\n')+text.count('\u2029'),soft_breaks=text.count('\u2028'),
                 section_breaks=text.count('\x04'),page_breaks=text.count('\x05'),column_breaks=text.count('\x0c'),
                 attachment_markers=text.count('\ufffc'),note_markers=text.count('\x0e'))
        # An object marker separates words. It does not supply display text.
        texts.append(text.translate({ord(c):'\n' for c in '\ufffc\x04\x05\x0c\x0e'}))
        notes.append(dict(storage=oid,role=story['role'],in_document=story['in_document'],metrics=row))
    roles={}
    for row,metrics in zip(notes,measure(texts),strict=True):
        row['metrics'].update(metrics)
        roles.setdefault(row['role'],Counter()).update(row['metrics'])
    target=next((row['metrics'] for row in notes if row['storage']==main),None)
    proof={}
    if pdf:
        from .proof import inspect_pdf
        p=fingerprint(pdf)
        pages=inspect_pdf(pdf)
        require(p==fingerprint(pdf),'PDF changed during text measurement')
        proof=dict(pdf_pages=len(pages),pdf_sha256=p['sha256'])
    require(before==fingerprint(d.path),'source changed during counting')
    return dict(reading=reading,mode=model['document']['mode'],source_sha256=before['sha256'],
                selection=dict(storage=storage,at=at,length=length) if at is not None else None,
                body=target,roles=roles,stories=notes,**proof,
                scope='Foundation counts by stored story. Inspect template, header, hidden and generated content separately. Use Pages for its own displayed totals.')
