# SPDX-License-Identifier: MPL-2.0
"""A staged native document transaction. Write only affected IWA components."""
from __future__ import annotations
from functools import lru_cache
from collections import defaultdict,Counter
from hashlib import sha256
from pathlib import Path
import plistlib
from uuid import uuid4
from .wire import Message,field,ref,uvar,encode_records
from .archive import Document
from .util import require
from .check import structural, identity

CONTROLS=Path(__file__).resolve().parents[1]/'research/controls'
PINS={
 '971-math-floating.pages':'a46b48b09d13fbfa74aabb0cc835286f04860b4fb4d98d9518f9a593968911e2',
 '961-connect-line.pages':'2b48bcec5e44c5d36174349a092455025c940a69be5ebb9c12c537addf5165e8',
 '969-connect-new-curve.pages':'0ecfbc52f0c9736ffe046196e6bf9696bf26323e210f0dffc1b3da9b25b64fe9',
 '970-connect-new-corner.pages':'cee3fe233bde02b4db80c9372d756b21396a33fa8ce61fcaa8ab72b90ff8eece',
 '837-scene-soft-fill.pages':'fc4f5f22fc747fb7dcdfcc74bfd6e34cfd69330eda003b914330d3a6a69ba3b6',
 '838-scene-medium-center.pages':'bcd36f8f1e50dfe4c6179521bbb401ae59c20ad37741b79fa72eae8d6fd7641a',
 '839-scene-default.pages':'e36481b70953661248c09f8d759d5727d40683be2fe3191575a5c21dbf86675e',
 '840-scene-medium-right.pages':'efcdb7f606f1171c2f9131adb924d7907c0b88f96f54061e5d5205337d19507c',
 '841-scene-medium-left.pages':'3045596e2641a736adf16f85a3c6a42c4951f5ef8d2b01b40b9dc1451ba72830',
 '842-scene-glossy.pages':'3a01c69eeb0450bf96021a1ea89e501bdab25b9b699f0f5ed6d3edb34b53cf37',
 '764-pie-simple-arrow.pages':'d58c545654bf3d80a3c04f9bec3bf6d204de908a5462a7e1fd7f418511aa6c6b',
 '765-pie-filled-circle.pages':'08e959d02b8c804c75667502fd65eafb78236936c6cface5565600ec019e4b37',
 '766-pie-filled-diamond.pages':'2b69e56bb84a2dbfaa98ec2003da52f87b93580e8ba55b166e8b2ef194a5a332',
 '767-pie-open-arrow.pages':'31ad5768ac68a3fddbb12b5514d88e110a9cbb7f0dccff50beda95e83f16f59d',
 '768-pie-filled-arrow.pages':'730767211a80b2262d6f3748b54a926557a55868d8b7efa4e42b2501bd7eaed5',
 '769-pie-filled-square.pages':'70c24b7bbb1f048bd92fd1d8b991bfdb1646a5702713173ab94b5887a16addb6',
 '770-pie-open-square.pages':'79b1476755b6fd2469a93ebda174b58b3dc8e28c1792a26a71f9328396c734c0',
 '771-pie-open-circle.pages':'e17dc544ed200f2295ecac765d2f9db6c409a888a45f8e7dc262b7cd24b77396',
 '772-pie-inverted-arrow.pages':'2045ca2122b59c778ea1a613b2142bb52a4487f3a9f6fc0f2f70a851d472bfdf',
 '773-pie-line.pages':'f80bd7517290c055c2e1006f3d0e078fe2836eb8a65c8b9d4d4acd8d03a7912e',
 '784-pie-blue-green.pages':'0ced67c8c48afb4ab6de6d8e6f3b58a14900d98b90c4ea346dff04fcd14888f5',
 '785-pie-spectrum.pages':'a6633bd4c0ab9b4cfe65d4339db0ae50071a7e48fdc58e77c0c4967eee862436',
 '786-pie-classic.pages':'2bcbc93fa86d9f57a71dd9818d82b56dad1e0047eae0da8fb07d86a867766904',
 '787-pie-showroom.pages':'a306fdfebf1484f8c11170e2c12d40c87119e386c2b20404442972fe7cbcc034',
 '788-pie-blue.pages':'089a91d1f75943c5713e4f0b4b9fcc6762b4dc3ef3346f07bc11a3311c988462',
 '789-pie-green.pages':'448f3e0472678a327bec1d1e1c44cf2c8b1025ad7c3d44ae7428b92f7ab7e9b2',
 '790-pie-jade.pages':'a14040e6894152c22d0cd2c63a295be1fcab5038a571bd9f373802ff0f15a62a',
 '791-pie-blue-violet.pages':'13c24671439c9d102afa817cc6e9ab69bf98882939d5c7ac208cf4a328b79394',
 '792-pie-gray.pages':'817753811af23d876a9ab39e8c0033388d82f339b07ff0f6be58e5745a22a931',
 '793-pie-brown.pages':'351e44ceb4b78c28b21a2d4795f712a18ce675d80409e82523a5a383b756a330',
 '794-pie-earth-tone.pages':'852e9a000fa297b6b5e92e701e07db6b5b8bf55c2da800fd57b5432f0faa5d75',
 '795-pie-mid-century.pages':'f4b3d6b44ed4f4c2cc7783962bc985fac2572569e3cd479afc73b06faac66f1c',
 '707-chart-font-larger.pages':'381afbdd697ef64b0385e371ca2644beca4f90c9a4eb2dbbba27b7d51b80f97a',
 '642-ref-average.pages':'8ae47e41f411921b1d90dc6bf3d220e6ba6fe13d17e5375a3c80794bd6849594',
 '657-series-number.pages':'5f18f2cddb9b46f3ee4c1d3f981c344e858bc308abe71667d8d66ba49f8e90d2',
 '594-table-stripe-off.pages':'54fac01be58c1978a8bd1d7fa21da888d9c03780d24cca2a22c09fc8ed2b6206',
 '580-populated-headerless.pages':'02b79e364dae82b2bce6b60ce71eb2fbd7a722a2fe15c1d0e2d4c6c9dd4613b5',
 '581-two-grids.pages':'b05202ea2aa5251a1f203f00cb7678d3083da0e55a4de3c534d068f277eac85d',
 '582-three-grids.pages':'91b62cea32cf4acf6c00849a26201b087469514819d24a3765b4ca55246bd148',
 '583-four-grids.pages':'705e15cc4c06a106ed4eb5d2057aef2b9196c093103da34e38fef9b1eb0f7e51',
 '584-five-grids.pages':'ee5a95088f7aef1caf00da1d66765125ce02d8a51eca6946f773b5901eca7e0c',
 '585-six-grids.pages':'8b1721d4600edc6ee2547ca4b631662bbb26bc67f45b80bf5d03396867cff12f',
 '586-seven-grids.pages':'1035b6ca6270be6fcdb1bc33a9a036dbd14ba705200f03b5188be001ca60371b',
 '587-eight-grids.pages':'7a754c00b888fb0838372ee8f07e1d0f038978eeee4a57363abc5a3a98062274',
 '466-grid-size.pages':'4a37f3637bace76945b306b4d5cb5d8b4d9fcc4aaf542531b54ece2438e41d0f',
 '488-grid-tint.pages':'6f3764cbe77eba4a800be423c70e1dc3ed9e26c266088f32e5c284dee833108f',
 '458-rule-result.pages':'cade91692cda72dbedfb477e929f0b7f89a82d3bfed28ca75f306bf567aa9c5e',
 '327-thread-three.pages':'03868ece38bd4820866c07f2105f90ea1418abd5382204dcd28fd8af7376d3f4',
 '259-tab-spacing.pages':'1d880bc0465d2e7c636912aceeeb94cb90bdddf0ea8087b12f9ff4a3f0d6c66b',
 '220-group.pages':'ac7d687a3dafba672f9a218834c30757cf69c462397677a2579fad8f182e6226',
 '214-model.pages':'f22fb900950be21f36739b582ee52f22c552991e38acbb874d694c0e274a2241',
 '206-gallery-two-descriptions.pages':'6b59d98eb2696cc063b50d1eaff52ccdfeb4a47deb19c8deafd322c904c91050',
 '179-movie.pages':'abd243af04372e0004e2a7b2fafc9c1d9b8738f3b90505748df0512e04b45c1d',
 '189-audio.pages':'41951eda654fc0d502b9b9cf542a65d4232129bb41d35f9056ed55c2c3c5603f',
 '155-template-placeholder.pages':'8f315db5345d60588d1f9c80b4ca42955cc80c2f2f840162c48e77f9aea97697',
 '120-rectangle.pages':'984fc98c4bb778f5dae0df89ba7eb9fc7a81b9f0a44660633dce5441d8db8ca5',
 '94-vertical.pages':'958413f0473f12aee00981b6a5e8f57112fb98883efa83fff5e15ebe193ee27a',
 '90-mathml.pages':'20b0e159e5f106f4b159d5888a54f1b7946286260cbc5693cffaeb1f77e477e8',
 '88-recipient-all.pages':'2914807f7f523b3696d132c7d0b8b6793781d5f1d101b550d58e784c006337c9',
 '80-two-letters.pages':'902d171d43d27d9c244571f4a6dbd9015a085c846c600a4d223d0cd4d5073638',
 '46-contents.pages':'9d4941b3bb1f61401b350f44dfade328b86f5c59b9ed6417afe69506af0e6c9d',
 '57-merge-horizontal.pages':'8c86b95e9ac6ff2170936158e492ee2f0d0dc12c4678e55967b62845ed22c69c',
 '66-product.pages':'ad8d200bd23d9f48f98c4082f8bba7b80f79c85eac374a96d46e338c13f5af08',
 'flow.template':'fa98c269e1a135936834299f23235294a08f698f212a552ece26e93c066eff2d',
 'layout.template':'40a9e0cc37f744f548aafed3aebb014262a7a687f93fb34559feeca13cf80eca',
 '03-values.pages':'79ab18f10387b31cb7f27034bfcc4d57a44b2abcb2fca3d6dde32672b587e391',
 '04-caption.pages':'4a6fec3e39b6f3785657c82d61005e4d63047bf031e80c75b523a93352083562',
 '28-columns.pages':'7108919e08c7c0f7ad01d0dbb5624aebc21fa57329369826beee24f5ef559e18',
 '36-inline-image.pages':'5cbd9e1ea32c8c34358344dd12a2e560eb447660a4a7a53d5b18cf76b4732f23'}
PREVIEWS={'preview.jpg','preview-micro.jpg','preview-web.jpg','preview.png','preview-micro.png','preview-web.png'}
WITH_UUID={3009,2023,2410,3008,623,3007,3006,3016,10024,2240,5021,5022,5023,5025,5026,5027,5028,5029,5031,2001,2011,2021,2022,2024,2025,6003,6004,10011,10143,3047,3097,633,3005,10017}

def control(name):
    p=CONTROLS/name
    require(p.is_file(), 'native control missing: '+name+'; check local setup. For equations use Pages native editor.')
    require(name in PINS and not p.is_symlink() and sha256(p.read_bytes()).hexdigest()==PINS[name],
            'unexpected change to the pinned synthetic control '+name)
    return Document(p)

@lru_cache(maxsize=6)
def source_records(name):
    with control(name) as d:
        return dict(d.objects)

def prototype(kind,oid=None):
    name={3005:'36-inline-image.pages',10017:'layout.template'}.get(kind,'28-columns.pages')
    objects=source_records(name)
    r=objects.get(oid) if oid is not None else next((r for r in objects.values() if r.kind==kind),None)
    require(r is not None and r.kind==kind and len(r.payloads)==1,f'no suitable control for {kind}')
    return r

def packed(info,n,values):
    distinct=list(dict.fromkeys(values))
    return info.replace(n,[b''.join(uvar(i) for i in distinct)] if distinct else [],2)

def record(r,m,*,oid=None,refs=None,data=None):
    info=r.infos[0]
    if refs is not None:info=packed(info,5,refs)
    if data is not None:
        if r.kind==2023 and data:info=info.replace(6,[b''.join(map(uvar,data))],2)
        else:info=packed(info,6,data)
    return r.changed(m,oid,info)

def fresh_uuid():return str(uuid4()).upper()

def native_uuid():
    # A native TSP.UUID archives each 8-byte half as a little-endian uint64.
    raw=uuid4().bytes
    return field(1,int.from_bytes(raw[:8],'little'))+field(2,int.from_bytes(raw[8:],'little'))

def uuid_row(oid):
    return ref(oid)+field(2,native_uuid())

def set_identity(d,meta,extra,created=False):
    props,prior=identity(d)
    require(prior==props.get('documentUUID') and meta.sub(2).string(2)==props.get('versionUUID'),
            'unknown document identity scheme')
    require(not props.get('hasUnmaterializedRemoteData'),'materialize all source data before editing')
    uid=fresh_uuid()
    version=fresh_uuid()
    for name in ('documentUUID','shareUUID','stableDocumentUUID'):
        if name in props:props[name]=uid
    if 'privateUUID' in props:props['privateUUID']=fresh_uuid()
    props['revision']='0::'+version
    props['versionUUID']=version
    if created:props.pop('isMultiPage',None)
    extra['Metadata/Properties.plist']=plistlib.dumps(props,fmt=plistlib.FMT_BINARY,sort_keys=False)
    extra['Metadata/DocumentIdentifier']=uid.encode()
    return meta.within((2,),lambda x:x.put(2,version))

def add_rows(m,n,values):
    items=list(values)
    return m.replace(n,m.all(n)+items) if items else m

class Transaction:
    """Operate in memory. Never open the input in write mode, even on failure."""
    def __init__(self,d,*,created=False):
        self.d=d
        self.created=created
        self.meta=d.body(2,11006)
        self.high=self.meta.get(1)
        require(isinstance(self.high,int) and self.high>=max(d.objects),'unexpected object high-water mark')
        self.sheet=d.body(1).rid(2)
        self.root=d.body(1).rid(4)
        self.document=d.location[1]
        self.styles=d.location[self.sheet]
        self.changed={}
        self.consumed=set()
        self.check_table_index=False
        self.table_specs=[]
        self.chart_growth={}
        self.chart_keys={}
        self.new=defaultdict(list)
        self.added_components={}
        self.chart_links=[]
        self.gallery_links=[]
        self.rule_links=[]
        self.layout_pages={}
        self.page_assignments={}
        self.extra={}
        self.omit=set(d.source)&PREVIEWS
        self.uuid=defaultdict(list)
        self.external=defaultdict(set)
        self.data_owners=defaultdict(lambda:defaultdict(list))
        self.new_styles=[]
        self.parts={}
        for raw in self.meta.all(3):
            s=Message(raw)
            require(s.get(1) not in self.parts,'duplicate package component')
            self.parts[s.get(1)]=s
        self.next_data=max([Message(x).get(1) for x in self.meta.all(4)]+[0])
        self.allocated=set()
        self.by_id={}
        self.new_data=[]
        self.used_assets=set()

    def alloc(self):
        self.high+=1
        require(self.high<2**63,'object ID exhausted')
        self.allocated.add(self.high)
        return self.high

    def current(self,oid):
        return self.changed.get(oid,self.by_id.get(oid,self.d.objects.get(oid)))

    def update(self,oid,m,*,refs=None,data=None):
        require(oid in self.d.objects,'expected an existing object')
        self.changed[oid]=record(self.current(oid),m,refs=refs,data=data)
        return oid

    def consume_field(self,oid,owner,proto):
        """Retire only a proven single-use field explicitly filled or detached by the caller."""
        r=self.d.objects[oid]
        require(r.kind in (2010,2031,2032,2035,2036,2039,2042,2043,2052) and r.kind==proto.kind and oid not in self.changed and
                oid not in self.consumed and len(r.payloads)==1 and
                self.d.location[oid]==self.d.location[owner]==self.document and
                bytes(r.header)==bytes(proto.changed(r.body,oid).header),
                'unsupported or previously edited field descriptor')
        require([v.oid for v in self.d.objects.values() if any(oid in i.packed(5) for i in v.infos)]==[owner],
                'a shared field must remain intact')
        require(not any(Message(k).get(1)==oid for c in self.parts.values() for k in c.all(11))
                and not any(Message(k).get(2)==oid for c in self.parts.values() for k in c.all(6)),
                'retained field identity or external reference')
        self.consumed.add(oid)

    def add(self,kind,m,refs=(),*,oid=None,component=1,proto=None,data=()):
        if oid is None:oid=self.alloc()
        require(oid in self.allocated and oid not in self.by_id,'unexpected new object ID')
        owner=self.added_components.get(component) or self.d.location[component]
        proto=proto or prototype(kind)
        require(proto.kind==kind,'wrong reference type')
        data=tuple(data)
        r=record(proto,m,oid=oid,refs=refs,data=data)
        if kind==2021 and m.sub(11).get(44):
            # New outline styles include a color + thickness fallback for old
            # renderers. Only synthesize this extension on newly allocated IDs.
            from .wire import Record
            donor=source_records('80-two-letters.pages')[1733294]
            props=m.sub(11,44)
            fallback=bytes(Message(donor.payloads[1]).put(7,props.sub(1)).put(19,props.get(2),5))
            primary=r.infos[0].replace(4,donor.infos[0].all(4))
            backup=donor.infos[1].put(3,len(fallback))
            primary=Message(b''.join(f.raw for f in sorted(primary.fields,key=lambda f:f.n)))
            r=Record(r.header.replace(2,[primary,backup]).put(3,1),(r.payloads[0],fallback))
        self.new[owner].append(r)
        self.by_id[oid]=r
        if kind in WITH_UUID:self.uuid[component].append(uuid_row(oid))
        for asset in data:self.data_owners[component][asset].append(oid)
        return oid

    def add_style(self,kind,m,refs,*,proto=None,identifier=None,parent=None,data=()):
        require(bool(identifier)^bool(parent),'give a style either a public name or an override parent')
        oid=self.add(kind,m,refs,component=self.sheet,proto=proto,data=data)
        self.new_styles.append((oid,identifier,parent))
        return oid

    def _register_styles(self):
        if not self.new_styles:return
        root=self.current(self.sheet)
        m=root.body
        m=add_rows(m,1,(ref(i) for i,_,_ in self.new_styles))
        m=add_rows(m,2,(field(1,n)+field(2,ref(i)) for i,n,_ in self.new_styles if n))
        parents=defaultdict(list)
        for i,n,p in self.new_styles:
            if p:parents[p].append(i)
        groups=[]
        for raw in m.all(5):
            entry=Message(raw)
            p=entry.rid(1)
            if p in parents:entry=add_rows(entry,2,map(ref,parents.pop(p)))
            groups.append(entry)
        groups.extend(field(1,ref(p))+b''.join(field(2,ref(i)) for i in ids) for p,ids in parents.items())
        m=m.replace(5,groups)
        known=root.infos[0].packed(5)+[i for i,n,_ in self.new_styles if n]
        self.update(self.sheet,m,refs=known)
    def object_container(self,donor):
        """Reserve the shared chart and gallery style component."""
        name='Index/ObjectContainer.iwa'
        require(self.created and 61 not in self.d.objects and name not in self.d.source,
                'unexpected object container')
        if 61 in self.added_components:return
        part,=[m for m in map(Message,donor.body(2).all(3)) if m.get(1)==61]
        require(part.string(2)=='ObjectContainer' and donor.objects[61].kind==11008,
                'incorrect chart donor component')
        self.parts[61]=part.replace(11,[])
        self.added_components[61]=name
        self.allocated.add(61)
        self.chart_container=donor.objects[61]

    def _register_dependencies(self):
        # A reference to a style used elsewhere still needs a local component edge.
        owners={self.d.location[x]:x for x in self.parts if x in self.d.location}
        owners.update({name:key for key,name in self.added_components.items()})
        location={**self.d.location,**{r.oid:name for name,items in self.new.items() for r in items}}
        for owner,component in owners.items():
            touched=([self.changed[r.oid] for r in self.d.components.get(owner,[]) if r.oid in self.changed]
                     +self.new.get(owner,[]))
            if not touched:continue
            links=set()
            for row in map(Message,self.parts[component].all(6)):
                links.add((row.get(1),row.get(2,row.get(1))))
            for item in touched:
                for info in item.infos:
                    for target in info.packed(5):
                        path=location[target]
                        if path==owner:continue
                        other=owners[path]
                        if (other,target) not in links:
                            edge=ref(other)+(field(2,target) if other!=target else b'')
                            self.external[component].add(edge)

    def drop_seed_view(self):
        """Remove selection and text-layout caches only in reviewed authoring donors."""
        require(self.created,'view removal is restricted to new compositions')
        r=self.current(1)
        vid=r.body.sub(15).rid(5)
        if not vid:return
        require(self.d.objects[vid].kind==210 and self.parts[vid].string(2)=='ViewState',
                'unexpected seed view')
        self.omit.add(self.d.location[vid])
        self.parts.pop(vid)
        main=self.parts[1]
        self.parts[1]=main.replace(6,[x for x in main.all(6) if Message(x).get(1)!=vid])
        self.update(1,r.body.within((15,),lambda m:m.replace(5,[])),refs=[i for i in r.infos[0].packed(5) if i!=vid])

    def prepare(self):
        if 61 in self.added_components:
            root=self.chart_container.body.replace(2,map(ref,[*self.chart_links,*self.gallery_links,*self.rule_links]))
            self.add(11008,root,component=61,proto=self.chart_container,oid=61)
            entries=self.new[self.added_components[61]]
            entries.insert(0,entries.pop())
        require(not self.consumed.intersection(self.changed),'cannot modify a consumed field')
        require(self.allocated==self.by_id.keys(),'incomplete new object graph')
        self._register_styles()
        self._register_dependencies()
        for component in set(self.uuid)|set(self.external)|set(self.data_owners):
            part=self.parts[component]
            part=add_rows(part,11,self.uuid[component])
            part=add_rows(part,6,sorted(self.external[component]-set(part.all(6))))
            owners=self.data_owners[component]
            if owners:
                available={aid:Counter(ids) for aid,ids in owners.items()}
                rows=[]
                for entry in map(Message,part.all(7)):
                    counts=available.pop(entry.get(1),None)
                    if counts:
                        entry=add_rows(entry,2,(ref(key)+field(2,n) for key,n in counts.items()))
                    rows.append(entry)
                for aid,counts in available.items():
                    rows.append(ref(aid)+b''.join(field(2,ref(owner)+field(2,n)) for owner,n in counts.items()))
                part=part.replace(7,rows)
            self.parts[component]=part
        meta=self.meta
        if self.high!=meta.get(1):meta=meta.put(1,self.high)
        if [bytes(x) for x in self.parts.values()]!=meta.all(3):meta=meta.replace(3,self.parts.values())
        meta=add_rows(meta,4,self.new_data)
        from .resources import unique_catalog
        unique_catalog(meta)
        meta=set_identity(self.d,meta,self.extra,self.created)
        self.update(2,meta)
        locations={self.d.location[i] for i in self.changed}|{n for n,v in self.new.items() if v}
        for name in locations:
            require(name not in self.d.lzfse and name not in self.omit,'unsupported component encoding')
            group=[self.changed.get(r.oid,r) for r in self.d.components.get(name,[]) if r.oid not in self.consumed]+self.new.get(name,[])
            self.extra[name]=encode_records(group)
        return locations

    def finish(self,path,validate=None):
        locations=self.prepare()
        def check(candidate):
            result=structural(candidate,created=self.created)
            for i,r in self.changed.items():
                require(r.encode()==candidate.objects[i].encode(),f'unexpected serialization of record {i}')
            if not self.created:
                for i,r in self.d.objects.items():
                    if i in self.consumed:
                        require(i not in candidate.objects,'field marker was not removed')
                    elif i not in self.changed:
                        require(candidate.objects[i].encode()==r.encode(),f'unrelated record changed {i}')
                for name in self.d.source.keys()-self.extra.keys()-self.omit:
                    if name not in locations:
                        require(self.d.read(name)==candidate.read(name),f'unrelated member changed {name}')
            if validate:result.update(validate(candidate))
            return result
        return self.d.save(path,self.extra,self.omit,validate=check)
