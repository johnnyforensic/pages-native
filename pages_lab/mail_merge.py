# SPDX-License-Identifier: MPL-2.0
"""Produce private, individually editable copies from explicitly supplied records.

No address book, recipient lookup, network, embedded spreadsheet or delivery.
The manifest never includes record values. Reverification derives every output
name from its position, never from user input or manifest data.
"""
import csv
from contextlib import nullcontext
from io import StringIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from .archive import Document,write_new
from .forms import inventory,value
from .snapshot import fingerprint,regular
from .util import require,fields,num,dump,load
from .edit import edit,check_edit
from .check import identity


def read_csv(path,keys,count):
    with regular(Path(path)) as stream:raw=stream.read(16*1024**2+1)
    require(len(raw)<=16*1024**2,'use a smaller CSV data file')
    try:
        rows=csv.reader(StringIO(raw.decode('utf-8-sig'),newline=''),strict=True)
        header=next(rows,None)
        require(header and sorted(header)==keys,'expected each recipient column exactly once')
        data=[]
        for row in rows:
            require(len(data)<count and len(row)==len(keys),'unexpected CSV row or cell count')
            entry=dict(zip(header,row))
            for col in ('home_address','work_address'):
                if col in entry and ('\r' in entry[col] or '\n' in entry[col]):
                    entry[col]=entry[col].replace('\r\n','\n').replace('\r','\n').split('\n')
            data.append(entry)
    except csv.Error:
        raise ValueError('malformed local recipient CSV') from None
    return data


def plans(source,spec,records):
    keys={'source_sha256','field_count','record_count'}
    if records is None:keys.add('records')
    fields(spec,keys,keys)
    before=fingerprint(source)
    require(before['sha256']==spec['source_sha256'],'template digest changed')
    limit=num(spec['record_count'],1,250,integer=True)
    count=num(spec['field_count'],1,250,integer=True)
    with Document(source) as d:
        report=inventory(d)
        require(report['standard_body_count']==count==report['count'],
                'use a template with the exact number of standard body fields')
        keys=report['body_keys']
    rows=spec['records'] if records is None else read_csv(records,keys,limit)
    require(isinstance(rows,list) and len(rows)==limit,'record count differs from the local plan')
    result=[]
    for i,row in enumerate(rows,1):
        require(isinstance(row,dict) and sorted(row)==keys,f'check required fields on record {i}')
        for k,v in row.items():value(k,v)
        op=dict(op='personalize',values=row,count=count)
        patch=dict(source_sha256=before['sha256'],operations=[op])
        result.append((f'Copy-{i:04d}.pages',patch))
    return before,result


def run(source,spec,folder,records=None,verify=False):
    source,folder=Path(source),Path(folder)
    require(folder.parent.is_dir() and not folder.is_symlink() and
            all(p.suffix.lower() not in ('.pages','.template','.numbers','.key')
                for p in (folder.resolve(),*folder.resolve().parents)),
            'choose a private directory outside any document')
    require((folder.is_dir() if verify else not folder.exists()),'choose an existing batch for verification or a fresh output path')
    csv_hash=fingerprint(records) if records is not None else None
    before,operations=plans(source,spec,records)
    names={n for n,_ in operations}|{'manifest.json'}
    if verify:
        require({p.name for p in folder.iterdir()}==names,'missing or extra files in the batch')
    manifest=dict(version=1,source_sha256=before['sha256'],field_count=spec['field_count'],
                  record_count=spec['record_count'],outputs=[])
    seen=set()
    scope=nullcontext() if verify else TemporaryDirectory(dir=folder.parent,prefix='.pages-merge-')
    with scope as temp:
        work=folder if verify else Path(temp)
        used=0
        for name,operation in operations:
            dest=work/name
            if not verify:edit(source,operation,dest)
            require(dest.is_file() and not dest.is_symlink(),'expected a regular local output')
            h=fingerprint(dest)
            used+=h['bytes']
            require(used<=1024**3,'split this batch into smaller groups')
            with Document(dest) as d:
                result=check_edit(source,operation,d)
                _,uid=identity(d)
                require(result.get('replay') and not result.get('warnings') and not d.of_kind(2036)
                        and uid not in seen,'unverified record, residual fields or repeated identity')
                seen.add(uid)
            require(h==fingerprint(dest),'output changed during verification')
            manifest['outputs'].append(dict(name=name,sha256=h['sha256']))
        require(before==fingerprint(source) and (records is None or csv_hash==fingerprint(records)),
                'the template or CSV changed during this run')
        if verify:
            require(load(work/'manifest.json')==manifest,'record output hashes do not match')
        else:
            write_new(work/'manifest.json',dump(manifest))
            folder.mkdir(mode=0o700)
            # Claim all destination names exclusively and publish the completion record last.
            for name,_ in operations:os.link(work/name,folder/name)
            os.link(work/'manifest.json',folder/'manifest.json')
    return dict(verified=True,created=not verify,records=len(operations),
                fields_per_record=spec['field_count'],original_unchanged=True,distinct_identities=len(seen))

