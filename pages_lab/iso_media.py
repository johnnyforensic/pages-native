# SPDX-License-Identifier: MPL-2.0
"""A narrow, local MP4/M4A reader for self-contained, unfragmented tracks."""
from __future__ import annotations
from hashlib import sha1
import json
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory
from .util import require
from .wire import FormatError

CAP=64*1024**2
MAX_SAMPLES=400_000

def u32(b,i):
    require(i>=0 and i+4<=len(b),'truncated ISO box')
    return int.from_bytes(b[i:i+4],'big')

def boxes(b):
    p=0
    entries=[]
    while p<len(b):
        n=u32(b,p)
        kind=bytes(b[p+4:p+8])
        require(8<=n<=len(b)-p and len(entries)<1024,'invalid or unsupported ISO box size')
        entries.append((kind,p+8,b[p+8:p+n]))
        p+=n
    return entries

def one(b,t):
    found=[v for k,p,v in b if k==t]
    require(len(found)==1,'expected one '+t.decode('ascii')+' box')
    return found[0]

def table(b,pattern):
    width=struct.calcsize(pattern)
    n=u32(b,4)
    require(u32(b,0)==0 and 0<n<=MAX_SAMPLES and len(b)==8+n*width,
            'invalid ISO track directory')
    return list(struct.iter_unpack(pattern,b[8:]))

def track(trak,data,lo,hi):
    tr=boxes(trak)
    require(all(k in (b'tkhd',b'edts',b'mdia',b'udta',b'free') for k,_,_ in tr),
            'unsupported movie references or track metadata')
    mdia=boxes(one(tr,b'mdia'))
    handler=bytes(one(mdia,b'hdlr')[8:12])
    require(handler in (b'vide',b'soun'),'expected movie or sound track')
    video=handler==b'vide'
    info=boxes(one(mdia,b'minf'))
    dinf=boxes(one(info,b'dinf'))
    # Exactly one file-local data reference, with no path or URL.
    require(len(dinf)==1 and one(dinf,b'dref')==bytes.fromhex('00000000000000010000000c75726c2000000001'),
            'external media reference or unknown data source')
    st=boxes(one(info,b'stbl'))
    require(all(k in (b'stsd',b'stts',b'stss',b'ctts',b'stsc',b'stsz',b'stco',b'co64',
                      b'sgpd',b'sbgp',b'sdtp',b'free') for k,_,_ in st),
            'unsupported sample metadata')
    d=one(st,b'stsd')
    require(u32(d,0)==0 and u32(d,4)==1,'use a single sample description per track')
    entries=boxes(d[8:])
    require(len(entries)==1,'multiple decoder descriptions')
    config=one(entries,b'avc1' if video else b'mp4a')
    require(config[:8]==b'\0'*7+b'\1','invalid sample data reference')
    if video:
        w,h=(int.from_bytes(config[j:j+2],'big') for j in (24,26))
        require(1<=w<=4096 and 1<=h<=4096 and w*h<=9_000_000,'check video dimensions')
        extra=boxes(config[78:])
        one(extra,b'avcC')
    else:
        require(config[8:10]==b'\0\0','use a standard AAC sample entry')
        extra=boxes(config[28:])
        es=one(extra,b'esds')
        require(len(es)>10 and es[4]==3,'unsupported audio stream')
        i=5
        while i<min(len(es),9) and es[i]&128:i+=1
        require(i<9 and i+7<len(es) and es[i+3]&224==0 and es[i+4]==4,'unsupported audio descriptor')
        j=i+5
        while j<min(len(es),i+9) and es[j]&128:j+=1
        require(j<i+9 and j+1<len(es) and es[j+1]==64,'use MPEG-4 AAC audio')
    require(all(k in (b'avcC',b'esds',b'btrt',b'pasp',b'colr',b'gama',b'clap',b'fiel',
                      b'chan',b'free') for k,_,_ in extra),'unsupported sample extensions')
    sizes=one(st,b'stsz')
    count=u32(sizes,8)
    require(u32(sizes,0)==u32(sizes,4)==0 and 1<=count<=MAX_SAMPLES
            and len(sizes)==12+4*count,'use an explicit, bounded ISO sample size table')
    lengths=[x[0] for x in struct.iter_unpack('>I',sizes[12:])]
    require(min(lengths)>0 and sum(lengths)<=hi-lo,'invalid media sample sizes')
    chunks=[(k,x) for k,_,x in st if k in (b'stco',b'co64')]
    require(len(chunks)==1,'expected one chunk offset table')
    k,x=chunks[0]
    offsets=table(x,'>I' if k==b'stco' else '>Q')
    mapping=table(one(st,b'stsc'),'>III')
    require(mapping[0][0]==1 and mapping[-1][0]<=len(offsets)
            and all(c>0 and sid==1 for _,c,sid in mapping)
            and all(x[0]<y[0] for x,y in zip(mapping,mapping[1:])),
            'invalid ISO sample map')
    digest=sha1(usedforsecurity=False)  # Pages' per-track compatibility checksum
    spans=[]
    row=sample=0
    for index,(start,) in enumerate(offsets,1):
        if row+1<len(mapping) and index==mapping[row+1][0]:row+=1
        n=mapping[row][1]
        require(sample+n<=count,'chunk exceeds sample table')
        end=start+sum(lengths[sample:sample+n])
        require(lo<=start<end<=hi,'invalid media byte range')
        digest.update(data[start:end])
        spans.append((start,end))
        sample+=n
    require(sample==count,'incomplete sample table')
    return dict(media=handler.decode('ascii'),bytes=sum(lengths),sample_checksum=digest.hexdigest()),spans

def tracks(blob):
    require(32<=len(blob)<=CAP,'media must be at most 64 MiB')
    data=memoryview(blob)
    top=boxes(data)
    require(top[0][0]==b'ftyp' and all(k in (b'ftyp',b'moov',b'mdat',b'free',b'wide',b'skip')
                                        for k,_,_ in top),'use a self-contained MP4 or M4A')
    require(bytes(one(top,b'ftyp')[:4]) in (b'isom',b'mp41',b'mp42',b'M4A ',b'iso2',b'avc1'),
            'unsupported file brand')
    movie=boxes(one(top,b'moov'))
    require(all(k in (b'mvhd',b'trak',b'udta',b'free') for k,_,_ in movie),
            'fragmented or referenced movie')
    data_size=len(one(top,b'mdat'))
    lo=next(i for k,i,x in top if k==b'mdat')
    hi=lo+data_size
    raw=[x for k,i,x in movie if k==b'trak']
    require(1<=len(raw)<=2,'use one or two media tracks')
    all_spans=[]
    result=[]
    for r in raw:
        t,spans=track(r,data,lo,hi)
        result.append(t)
        all_spans+=spans
    for start,end in sorted(all_spans):
        require(start==lo,'overlap or unclaimed media bytes')
        lo=end
    require(lo==hi and [t['media'] for t in result] in (['soun'],['vide'],['vide','soun']),
            'use audio, silent video or video plus one soundtrack')
    return result

def inspect(blob,poster=None):
    """Validate structure before asking the local system decoder for durations and pixels."""
    from .resources import inspect as png
    members=tracks(blob)
    is_movie=members[0]['media']=='vide'
    require(poster is None or is_movie,'a standalone audio clip has no poster')
    with TemporaryDirectory(prefix='pages-local-media-') as temp:
        path=Path(temp)/('local.mp4' if is_movie else 'local.m4a')
        path.write_bytes(blob)
        args=['/usr/bin/xcrun','swift',str(Path(__file__).resolve().with_name('media.swift')),str(path)]
        if poster is not None:args.append(str(poster))
        try:
            r=subprocess.run(args,capture_output=True,stdin=subprocess.DEVNULL,timeout=90)
            require(r.returncode==0,'local Apple media validation failed. Check duration, codec, orientation and Swift.')
            info=json.loads(r.stdout)
        except (subprocess.TimeoutExpired,json.JSONDecodeError,OSError) as exc:
            raise FormatError('AVFoundation media inspection failed') from exc
        require(len(info['tracks'])==len(members),'unexpected native track count')
        for parsed,native in zip(members,info['tracks']):
            require(all(parsed[k]==native[k] for k in ('media','bytes')) and native['language']=='und'
                    and native['timescale']>0,'unknown track metadata or content length')
            native.update(parsed)
        if poster is not None:
            frame=png((path.parent/'poster.png').read_bytes())
            tr=info['tracks'][0]
            require(frame.extension=='png' and frame.size==(tr['width'],tr['height']),
                    'poster and movie sizes differ')
            info['poster']=frame.blob
        return info

