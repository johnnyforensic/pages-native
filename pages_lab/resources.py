# SPDX-License-Identifier: MPL-2.0
"""Explicitly bound, verified PNG and JPEG assets. No locator or URL resolution."""
from __future__ import annotations
from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha1, sha256
from io import BytesIO
from pathlib import Path
from .snapshot import regular
from .wire import Message, field, ref, FormatError
from .util import require, string
from .drawing import point


@dataclass(frozen=True, slots=True)
class Image:
    blob:bytes
    extension:str
    width:int
    height:int
    digest:str

    @property
    def size(self):return self.width,self.height


def inspect(blob):
    try:
        from PIL import Image as Pillow
    except ImportError:
        raise FormatError('PNG/JPEG authoring requires Pillow in the selected Python environment') from None
    try:
        with Pillow.open(BytesIO(blob),formats=['PNG','JPEG']) as im:
            w,h=im.size
            kind=im.format
            require(1<=w<=16384 and 1<=h<=16384 and w*h<=32_000_000,'image exceeds the pixel limit')
            require(getattr(im,'n_frames',1)==1,'use a single frame')
            require(im.mode in ('RGB','RGBA','L','LA','P'),'use RGB, grayscale or indexed images')
            if kind=='JPEG':require(blob.endswith(b'\xff\xd9'),'JPEG is incomplete or contains trailing data')
            if kind=='PNG':require(blob.endswith(bytes.fromhex('0000000049454e44ae426082')),'invalid PNG end')
            im.verify()
        with Pillow.open(BytesIO(blob),formats=[kind]) as im:
            im.load()
            require(im.getexif().get(274,1)==1,'normalize orientation before embedding')
    except FormatError:
        raise
    except (OSError,ValueError,SyntaxError,Pillow.DecompressionBombError) as exc:
        raise FormatError('expected a complete PNG or JPEG image') from exc
    return Image(blob,'png' if kind=='PNG' else 'jpg',w,h,sha256(blob).hexdigest())


def read(path):
    with regular(Path(path)) as stream:
        blob=stream.read(32*1024**2+1)
    require(len(blob)<=32*1024**2,'use images smaller than 32 MiB')
    return inspect(blob)


def checksum(blob):
    # Pages' catalog uses the SHA-1 content checksum. Copy verification uses SHA-256.
    return sha1(blob,usedforsecurity=False).digest()


def entry(aid,im):
    name=f'Image-{aid}.{im.extension}'
    props=field(1,point(*im.size))+field(3,0)+field(5,0)+field(7,0)
    return (Message().put(1,aid).put(2,checksum(im.blob)).put(3,'Image.'+im.extension)
            .put(4,name).put(10,field(100,props)).put(18,len(im.blob)))


def unique_catalog(meta):
    """Pages needs one data identifier per content checksum."""
    seen={}
    for item in map(Message,meta.all(4)):
        digest=item.get(2)
        if not isinstance(digest,bytes) or len(digest)!=20:continue
        require(digest not in seen,'duplicate resource checksum in catalog. Keep this capture out of Pages')
        seen[digest]=item.get(1)


def existing(tx,blob):
    """Only reuse a matching catalog entry after verifying its actual bytes."""
    digest=checksum(blob)
    for row in map(Message,tx.meta.all(4)+tx.new_data):
        if row.get(2)!=digest:continue
        name='Data/'+(row.string(4) or row.string(3) or '')
        require(name not in tx.omit and (name in tx.extra or name in tx.d.source),
                'duplicate or unavailable resource. Inspect its owners first')
        old=tx.extra[name] if name in tx.extra else tx.d.read(name)
        require(old==blob and row.get(1) and row.get(18) in (None,len(blob)),
                'resource identity differs from actual contents')
        return row.get(1)


class Assets:
    def __init__(self,tx,bindings):
        self.tx=tx
        self.bindings=bindings
        self.cache={}
        self.by_digest={}
        self.total=0

    def get(self,key):
        string(key,limit=64)
        require(key in self.bindings,'image needs a matching --asset NAME=PATH')
        self.tx.used_assets.add(key)
        if key not in self.cache:
            im=read(self.bindings[key])
            self.total+=len(im.blob)
            require(self.total<=200*1024**2,'total image input exceeds 200 MiB')
            if im.digest not in self.by_digest:
                seen=existing(self.tx,im.blob)
                if seen is not None:self.by_digest[im.digest]=seen
            if im.digest not in self.by_digest:
                self.tx.next_data+=1
                aid=self.tx.next_data
                row=entry(aid,im)
                member='Data/'+row.string(4)
                require(member not in self.tx.d.source,'asset name collides with existing data')
                self.tx.new_data.append(bytes(row))
                self.tx.extra[member]=im.blob
                self.by_digest[im.digest]=aid
            self.cache[key]=(self.by_digest[im.digest],im)
        return self.cache[key]



def data_for(tx,key):
    rows=[x for x in map(Message,tx.meta.all(4)+tx.new_data) if x.get(1)==key]
    require(len(rows)==1 and rows[0].get(4),'missing explicit image data')
    r=rows[0]
    member='Data/'+r.string(4)
    blob=tx.extra[member] if member in tx.extra else tx.d.read(member)
    require(len(blob)==r.get(18) and checksum(blob)==r.get(2),'gallery resource mismatch')
    return member,blob


def retire_ownership(tx,model,changes):
    """Transfer every affected data owner's entry. Retire only exact, orphaned local rows."""
    remove=defaultdict(set)
    touched=set()
    for key,(old,new) in changes.items():
        for aid in set(old)-set(new):remove[aid].add(key)
        for aid in set(new)-set(old):tx.data_owners[1][aid].append(key)
        touched.update(old)
        touched.update(new)
    main=tx.parts[1]
    keep=[]
    seen=set()
    dead=set()
    for row in map(Message,main.all(7)):
        aid=row.get(1)
        if aid not in touched:
            keep.append(row)
            continue
        items=list(map(Message,row.all(2)))
        ids=[k.get(1) for k in items]
        actual=sorted(r.oid for r in tx.d.objects.values() for i in r.infos for k in i.packed(6) if k==aid)
        require(aid not in seen and sorted(ids)==actual and row.raw==ref(aid)+b''.join(field(2,ref(i)+field(2,1)) for i in ids)
                and sorted(ids)==model['media'][aid]['owners'] and remove[aid]<=set(ids) and
                not set(tx.data_owners[1].get(aid,[]))&set(ids),'complex image data owners')
        seen.add(aid)
        retain=[v for v in items if v.get(1) not in remove[aid]]
        if retain:keep.append(row.replace(2,retain))
        elif not tx.data_owners[1].get(aid):dead.add(aid)
    require(seen==set(model['media'])&touched and not any(row.get(1) in touched for part,v in tx.parts.items()
            if part!=1 for row in map(Message,v.all(7))),'mixed or unresolved image data ownership')
    tx.parts[1]=main.replace(7,keep)
    if not dead:return
    rows=[]
    for item in map(Message,tx.meta.all(4)):
        aid=item.get(1)
        if aid not in dead:
            rows.append(item)
            continue
        require([f.n for f in item.fields] in ([1,2,3,4,18],[1,2,3,4,10,18]) and
                all(k in remove[aid] for k in model['media'][aid]['owners']),
                'cannot discard unrecognized media metadata')
        member,blob=data_for(tx,aid)
        require(member in tx.d.source and not any(k!=aid and v['member']==member for k,v in model['media'].items()),
                'a resource path is shared')
        image=inspect(blob)
        if item.get(10):
            props=field(1,point(*image.size))+field(3,0)+field(5,0)+field(7,0)
            require(item.get(10)==field(100,props),'the image has additional media properties')
        tx.omit.add(member)
    tx.meta=tx.meta.replace(4,rows)


def extract(d,folder,selected):
    """Write only explicitly selected catalog entries with generated names."""
    from .archive import write_new
    from .read import resource_map
    from .util import dump
    from tempfile import TemporaryDirectory
    import os
    folder=Path(folder)
    require(folder.parent.is_dir() and not folder.is_symlink() and not folder.exists()
            and all(p.suffix.lower() not in ('.pages','.template','.key','.numbers')
                    for p in [folder.resolve(),*folder.resolve().parents]),
            'choose a fresh folder outside all document packages')
    media=resource_map(d,True)
    ids=sorted(i for i,row in media.items() if row['available']) if selected is None else selected
    require(ids and len(ids)==len(set(ids)) and all(media.get(i,{}).get('available') for i in ids),
            'select one or more distinct locally available resource IDs')
    manifest=[]
    with TemporaryDirectory(dir=folder.parent,prefix='.pages-data-') as tmp:
        for i in ids:
            row=media[i]
            blob=d.read(row['member'])
            suffix=('png' if blob.startswith(b'\x89PNG\r\n\x1a\n') else
                    'jpg' if blob.startswith(b'\xff\xd8\xff') else
                    'pdf' if blob.startswith(b'%PDF-') else 'bin')
            if suffix=='bin' and blob.startswith(b'PK\x03\x04') and row['member'].lower().endswith('.usdz'):
                from .scene import validate_usdz
                try:
                    validate_usdz(blob)
                    suffix='usdz'
                except FormatError:pass
            if suffix=='bin' and blob[4:8]==b'ftyp':
                from .iso_media import tracks
                try:suffix='mp4' if tracks(blob)[0]['media']=='vide' else 'm4a'
                except FormatError:pass
            name=f'resource-{i}.{suffix}'
            require(sha256(blob).hexdigest()==row['sha256'],'asset changed')
            write_new(Path(tmp)/name,blob)
            manifest.append(dict(id=i,file=name,owners=row['owners'],bytes=len(blob),sha256=row['sha256']))
        write_new(Path(tmp)/'manifest.json',dump(manifest))
        folder.mkdir(mode=0o700)
        for row in manifest:os.link(Path(tmp)/row['file'],folder/row['file'])
        os.link(Path(tmp)/'manifest.json',folder/'manifest.json')
    return dict(extracted=len(ids),bytes=sum(r['bytes'] for r in manifest))
