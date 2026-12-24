# SPDX-License-Identifier: MPL-2.0
"""Check a separate local export against a Pages source without importing it."""
from __future__ import annotations
from collections import Counter
import json
import os
from pathlib import Path
import re
import subprocess
import unicodedata

from .archive import _package_index
from .export_packages import members, docx, epub, legacy
from .export_rtf import rich_text
from .proof import words
from .read import project
from .snapshot import regular, fingerprint
from .util import fields, require, num, string, flag, enum
from .wire import FormatError

IMAGES={'.png','.jpg','.jpeg','.tif','.tiff','.heif','.heic','.gif','.webp'}


def binary(path):
    with regular(path) as f:
        data=f.read(16*1024**2+1)
        require(len(data)<=16*1024**2,'text export exceeds 16 MiB')
        return data


def clean(value):
    return ' '.join(unicodedata.normalize('NFC',value).split())


def plain(data):
    if data.startswith((b'\xfe\xff',b'\xff\xfe')):encoding='utf-16'
    else:encoding='utf-8-sig'
    text=data.decode(encoding)
    require('\0' not in text,'expected a plain text document')
    return dict(encoding=encoding.removesuffix('-sig'),lines=len(text.splitlines())),text,{}


def images(path,size):
    def order(p):
        return tuple((0,int(x)) if x.isdecimal() else (1,x.casefold()) for x in re.split(r'([0-9]+)',p.name))
    if path.is_dir():
        index=_package_index(path)
        require(all('/' not in name for name in index),'supply one image-only export folder')
        paths=sorted((v for name,v in index.items() if name!='.DS_Store'),key=order)
    else:
        paths=[path]
    require(1<=len(paths)<=500 and all(p.suffix.lower() in IMAGES for p in paths),
            'expected one to 500 local page images')
    for p in paths:
        with regular(p) as f:
            require(0<os.fstat(f.fileno()).st_size<=256*1024**2,'unexpected page image size')
    items=[]
    for n in range(0,len(paths),40):
        cmd=['/usr/bin/xcrun','swift',str(Path(__file__).with_name('export_images.swift').resolve())]
        try:
            result=subprocess.run(cmd+[str(p.resolve()) for p in paths[n:n+40]],capture_output=True,
                                  stdin=subprocess.DEVNULL,timeout=120)
        except subprocess.TimeoutExpired as e:
            raise FormatError('image metadata inspection timed out') from e
        require(result.returncode==0,'unrecognized, multi-frame, oversized or incomplete page image')
        items.extend(json.loads(line) for line in result.stdout.splitlines())
    require(len(items)==len(paths),'missing page image')
    formats=Counter()
    match=True
    w,h=size
    for p,item in zip(paths,items):
        fmt={'jpg':'jpeg','tif':'tiff','heif':'heic'}
        key=p.suffix.lower()[1:]
        actual=fmt.get(item['format'],item['format'])
        require(actual==fmt.get(key,key),'page image extension disagrees with encoded type')
        formats[actual]+=1
        require(item['orientation']==1,'inspect rotated metadata manually')
        if abs(item['width']*h-item['height']*w)>max(w,h):match=False
    return dict(images=len(items),format=next(iter(formats)) if len(formats)==1 else 'mixed',
                page_aspect=match,dimensions=[[x['width'],x['height']] for x in items]),None,{}


def inspect(path,doc):
    ext=path.suffix.lower()
    if ext in ('.rtf','.rtfd','.txt'):
        require(doc['mode']=='flow','Pages exports text or RTF only from word-processing documents')
    if ext in ('.epub','.docx','.pages','.rtfd'):
        if ext in ('.epub','.docx'):require(path.is_file(),'expected one exported ZIP file')
        with members(path) as (index,read):
            if ext=='.rtfd':
                require(path.is_dir() and 'TXT.rtf' in index,'expected an RTFD package containing TXT.rtf')
                result=rich_text(read('TXT.rtf'),len(set(index)-{'TXT.rtf','.DS_Store'}))
            elif ext=='.epub':
                result=epub(index,read)
                require(doc['mode']!='layout' or result[0]['layout']=='fixed',
                        'page-layout sources require a fixed EPUB')
            elif ext=='.docx':result=docx(index,read)
            else:result=legacy(index,read)
    elif ext=='.txt':result=plain(binary(path))
    elif ext=='.rtf':result=rich_text(binary(path))
    elif path.is_dir() or ext in IMAGES:
        return 'images',images(path,doc['size'])
    else:raise FormatError('choose a supplementary export. Use proof or tags for PDF.')
    return ('legacy_xml' if ext=='.pages' else ext[1:]),result


def verify_value(actual,expected):
    if type(actual) is int:
        num(expected,0,2**53,integer=True)
    elif type(actual) is bool:flag(expected)
    elif type(actual) is str:string(expected,limit=512)
    elif type(actual) is list:
        require(isinstance(expected,list) and len(expected)==len(actual),'unexpected list size')
        for a,b in zip(actual,expected):verify_value(a,b)
    else:raise FormatError('unsupported export assertion')
    require(actual==expected,'export property differs from the plan')


def evaluate(model,kind,result,spec=None):
    spec=spec if spec is not None else {}
    fields(spec,{'kind','facts','markers','absent','sequence','metadata','body_words','body_text'})
    facts,text,meta=result
    checks=0
    if 'kind' in spec:
        require(kind==string(spec['kind'],limit=32),'wrong export type')
        checks+=1
    for key,value in fields(spec.get('facts',{}),facts.keys()).items():
        verify_value(facts[key],value)
        checks+=1
    for key,value in fields(spec.get('metadata',{}),meta.keys()).items():
        if isinstance(value,str):value=[value]
        require(isinstance(value,list) and len(value)<=100,'expected metadata strings')
        require([string(v,limit=4096) for v in value]==meta[key],'metadata differs from the plan')
        checks+=1
    diagnostic={}
    if text is None:
        require(not set(spec).intersection(('markers','sequence','absent','body_words','body_text')),
                'text checks require a text-bearing export')
    else:
        require(len(text)<=64*1024**2,'excessive export text')
        s=clean(text)
        diagnostic['characters']=len(s)
        for key in ('markers','absent','sequence'):
            lookup=spec.get(key,[])
            require(isinstance(lookup,list) and len(lookup)<=500,'expected a bounded array of markers')
            pos=0
            for i,item in enumerate(lookup):
                needle=clean(string(item,multiline=True,limit=8192))
                require(needle,'empty export marker')
                found=s.find(needle,pos)
                require((found<0)==(key=='absent'),f'export {key} check {i+1} failed')
                if key=='sequence':pos=found+len(needle)
                checks+=1
        if model['document']['mode']=='flow':
            body=model['stories'][model['document']['body_id']]
            visible=body.get('current_text',body['text'])
            raw=re.sub(r'[\x04\x05\x0c\x0e\ufffc]',' ',visible)
            source=words(raw)
            missing=sum((source-words(s)).values())
            if hasattr(text,'word_text'):
                # Keep exact equality and all marker checks on the original sequence.
                # Only use the alternate counts when a single view covers more.
                boundary_missing=sum((source-words(clean(text.word_text))).values())
                diagnostic.update(plain_missing=missing,script_boundary_missing=boundary_missing)
                missing=min(missing,boundary_missing)
            diagnostic.update(body_words=sum(source.values()),missing_body_words=missing,body_text_equal=clean(raw)==s)
            if 'body_words' in spec:
                require(flag(spec['body_words'])==(missing==0),'body word coverage differs from the plan')
                checks+=1
            if 'body_text' in spec:
                require(flag(spec['body_text'])==diagnostic['body_text_equal'],'normalized body text differs')
                checks+=1
        else:
            require('body_words' not in spec and 'body_text' not in spec,'no flowing body in a layout document')
    review=[]
    if not checks:review.append('no_expectations')
    if diagnostic.get('missing_body_words'):review.append('missing_body_words')
    if facts.get('page_aspect') is False:review.append('page_aspect')
    if facts.get('protected_parts'):review.append('protected_parts')
    if facts.get('external_references'):review.append('external_references')
    if facts.get('scripts'):review.append('scripted_content')
    if facts.get('nontext_spine_items'):review.append('nontext_spine_items')
    if facts.get('unresolved_fragments'):review.append('unresolved_fragments')
    return dict(ok=True,kind=kind,assertions=checks,facts=facts,text=diagnostic,review=review,
                metadata_values={k:len(v) for k,v in meta.items()},
                scope='Supplementary structure and stated checks only. Inspect visual fidelity in the target app.')


def check_export(d,path,spec=None):
    path=Path(path)
    require(not path.is_symlink() and path.exists(),'choose an existing local export')
    require(not d.path.samefile(path) and not path.resolve().is_relative_to(d.path.resolve())
            and not d.path.resolve().is_relative_to(path.resolve()),'supply a separate output')
    source=fingerprint(d.path)
    if path.is_dir():_package_index(path)
    else:
        with regular(path) as stream:
            require(os.fstat(stream.fileno()).st_size<=1024**3,'export exceeds one GiB')
    before=fingerprint(path)
    model=project(d)
    kind,result=inspect(path,model['document'])
    report=evaluate(model,kind,result,spec)
    require(fingerprint(d.path)==source and fingerprint(path)==before,'source or export changed during inspection')
    return dict(**report,source_sha256=source['sha256'],export_sha256=before['sha256'])
