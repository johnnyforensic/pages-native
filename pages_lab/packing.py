# SPDX-License-Identifier: MPL-2.0
"""Lossless IWA packing and private, no-clobber package conversion."""
from __future__ import annotations
import ctypes
import io
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unicodedata
from zipfile import ZipFile, ZipInfo, ZIP_STORED

from .archive import Document, fresh_output, guard_name, MAX_MEMBER
from .check import repacked, structural
from .snapshot import fingerprint
from .util import enum, flag, require
from .wire import uvar, inflate, literal_block, FormatError


def _literal(data):
    n=len(data)
    if not n:return b''
    return literal_block(data)[len(uvar(n)):]


def compress_raw(data):
    """Encode a raw Snappy block with short and 16-bit copies, no dictionary shared across blocks."""
    require(type(data) is bytes and len(data)<=32768,'use at most 32 KiB per block')
    n=len(data)
    if n<5:return literal_block(data)
    out=bytearray(uvar(n))
    positions={}
    start=i=0
    while i+4<=n:
        key=data[i:i+4]
        prev=positions.get(key)
        positions[key]=i
        if prev is None:
            i+=1
            continue
        out.extend(_literal(data[start:i]))
        gap=i-prev
        end=i+4
        while end<n and data[end]==data[end-gap]:
            end+=1
        length=end-i
        while length:
            take=min(64,length)
            if 0<length-take<4:
                take-=4-(length-take)
            if gap<2048 and 4<=take<=11:
                out.extend([((gap>>8)<<5)|((take-4)<<2)|1,gap&255])
            else:
                out.extend([((take-1)<<2)|2,gap&255,gap>>8])
            length-=take
        # Index the last few suffixes so adjacent runs can share a prefix.
        for j in range(max(i+1,end-3),min(end,n-3)):
            positions[data[j:j+4]]=j
        i=start=end
    out.extend(_literal(data[start:]))
    baseline=literal_block(data)
    return bytes(out) if len(out)<len(baseline) else baseline


def compress_iwa(data):
    result=bytearray()
    for start in range(0,len(data),32768):
        block=compress_raw(data[start:start+32768])
        result.extend(b'\0'+len(block).to_bytes(3,'little')+block)
    require(inflate(result,limit=len(data))==data,'failed to verify compressed IWA')
    return bytes(result)


def _validate_names(names):
    """Refuse aliases, Unicode path collisions and mixed file/directory prefixes."""
    seen={}
    for p in names:
        guard_name(p)
        parts=p.split('/')
        require(len(parts)<=64 and all(0<len(v.encode())<=255 for v in parts),'long package path')
        for k in range(1,len(parts)+1):
            prefix='/'.join(parts[:k])
            norm=unicodedata.normalize('NFC',prefix).casefold()
            spec=(prefix,k==len(parts))
            require(seen.setdefault(norm,spec)==spec,'ambiguous path or directory collision')


def _publish_folder(staging,destination):
    """Use the system exclusive rename. Plain os.rename can replace an empty directory."""
    require(sys.platform=='darwin','package publication requires macOS exclusive rename')
    fn=ctypes.CDLL(None,use_errno=True).renamex_np
    fn.argtypes=[ctypes.c_char_p,ctypes.c_char_p,ctypes.c_uint]
    fn.restype=ctypes.c_int
    if fn(os.fsencode(staging),os.fsencode(destination),4)!=0:  # RENAME_EXCL
        code=ctypes.get_errno()
        raise OSError(code,os.strerror(code),str(destination))


def _store(folder,name,raw):
    file=folder/name
    file.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    with os.fdopen(os.open(file,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'wb') as f:
        f.write(raw)


def package(source,destination,kind,*,compact=False,smaller=False):
    enum(kind,{'single','package','folder'})
    flag(compact)
    flag(smaller)
    src,dest=Path(source),Path(destination)
    require(src.suffix.lower()==dest.suffix.lower()=='.pages','use .pages paths')
    require(not dest.is_symlink() and not dest.exists() and dest.parent.is_dir(),'use a new destination')
    require(all(p.suffix.lower() not in ('.pages','.template','.key','.numbers')
                for p in dest.resolve().parents),'keep the destination outside other documents')
    require(not dest.resolve().is_relative_to(src.resolve()),'cannot place a derivative inside its source')
    before=fingerprint(src)
    with Document(src) as doc:
        baseline=structural(doc)
        names=sorted(doc.source)
        require('Index.zip' not in doc.source,'multiple index layers are unsupported')
        _validate_names(names)
        changed={}
        def data(name):
            raw=doc.read(name)
            if compact and name in doc.components and name not in doc.lzfse:
                packed=compress_iwa(b''.join(r.encode() for r in doc.components[name]))
                if len(packed)<len(raw):
                    changed[name]=len(raw)-len(packed)
                    return packed
            return raw
        def validate(stage):
            result=fingerprint(stage)
            with Document(stage) as check:
                replay=repacked(doc,check)
                require(baseline['records']==replay['records'],'record count changed')
                require(check.source.keys()==doc.source.keys(),'member list changed')
                require(all(doc.read(n)==check.read(n) for n in names if n not in changed),
                        'unplanned member change')
                after=check.container
            require(before==fingerprint(src),'source changed during conversion')
            require(not smaller or before['bytes']>result['bytes'],'conversion did not reduce the total file size')
            return dict(ok=True,source_container=doc.container,container=after,original_bytes=before['bytes'],
                        output_bytes=result['bytes'],bytes_saved=before['bytes']-result['bytes'],
                        source_sha256=before['sha256'],output_sha256=result['sha256'],
                        members=len(names),identical_members=len(names)-len(changed),
                        compacted_streams=len(changed),stream_bytes_saved=sum(changed.values()),
                        unchanged_records=replay['records'],exact_logical_repack=True)
        if kind=='single':
            with fresh_output(dest) as stage:
                with ZipFile(stage,'x',compression=ZIP_STORED) as z:
                    for n in names:z.writestr(ZipInfo(n),data(n))
                report=validate(stage)
        else:
            with TemporaryDirectory(prefix='.pages-stage-',dir=dest.parent) as tmp:
                stage=Path(tmp)/'Work.pages'
                stage.mkdir(mode=0o700)
                if kind=='package':
                    buf=io.BytesIO()
                    with ZipFile(buf,'w',compression=ZIP_STORED) as z:
                        for n in names:
                            if n.startswith('Index/'):z.writestr(ZipInfo(n),data(n))
                    require(buf.tell()<=MAX_MEMBER,'nested index is too large')
                    outer=[n for n in names if not n.startswith('Index/')]
                    _validate_names([*outer,'Index.zip'])
                    _store(stage,'Index.zip',buf.getbuffer())
                else:
                    outer=names
                for n in outer:_store(stage,n,data(n))
                report=validate(stage)
                _publish_folder(stage,dest)
    return report
