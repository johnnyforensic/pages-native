# SPDX-License-Identifier: MPL-2.0
"""Structural validation. Native layout and rendering are checked separately."""
from __future__ import annotations
from collections import Counter
from hashlib import sha256,sha1
from pathlib import Path
import math
import plistlib
from .wire import Message,FormatError
from .text import (entries,plain,offsets,units,OBJECT_RUNS,RUNS,starts,runs_for)
from .util import require
from .read import project,doc_settings,page_map
from .drawing import read_path

def validate_storage(d,r,created=False):
    m=r.body
    text=plain(m)
    count=units(text)
    require(count<=8_000_000,'story exceeds 8 million UTF-16 units')
    boundaries={0,count}
    special={}
    for n in RUNS:
        if not m.all(n):continue
        require(len(m.all(n))==1,f"duplicate run table {n} in {r.oid}")
        prior=-1
        for e in entries(m,n):
            pos=e.get(1)
            require(isinstance(pos,int) and prior<pos<=count,f"invalid offset in table {n} in {r.oid}")
            prior=pos
            boundaries.add(pos)
            if n in OBJECT_RUNS:
                target=e.rid(2)
                if target is not None:
                    require(target in d.objects,f"unknown run target {target}")
                    if n in (9,16):special[pos]=n
                    expected={5:((2026,) if m.get(1)==7 else (2022,)),7:(2023,),8:(2021,),12:(2024,),17:(10011,),28:(10024,)}.get(n)
                    if expected:require(d.objects[target].kind in expected,f"invalid run target type in {r.oid}:{n}")
    if text:
        encoded=text.encode('utf-16-le')
        for start in boundaries:
            if start<count:
                require(not 0xdc<=encoded[2*start+1]<=0xdf,'run splits a surrogate pair')
    if created:
        sentinels={i:(9 if c=='\ufffc' else 16) for i,c in offsets(text) if c in '\ufffc\x0e'}
        require(sentinels==special,f'attachment marker mismatch in storage {r.oid}')
        require([i for i,_ in runs_for(m,5)]==starts(text),f'bad paragraph boundaries in storage {r.oid}')
        if m.get(1)==0:
            require([i for i,_ in runs_for(m,17)]==[0]+[i+1 for i,c in offsets(text) if c=='\x04'],
                    'section break and section map disagree')
    return count

def identity(d):
    p=plistlib.loads(d.read('Metadata/Properties.plist'))
    key=d.read('Metadata/DocumentIdentifier').decode('ascii')
    return p,key

def structural(d,*,created=False,model=None,hashes=True):
    require(d.identical_streams==len(d.components),'IWA stream differs after decoding and encoding')
    require(not d.opaque,'some operation streams cannot be decoded on this system')
    media=d.media()
    counts=Counter()
    catalog={}
    for rec in d.of_kind(11006):
        for raw in rec.body.all(4):
            x=Message(raw)
            require(x.get(1) not in catalog,'duplicate resource identifier')
            catalog[x.get(1)]=x
    components={d.location[p.get(1)]:p for p in map(Message,d.body(2).all(3)) if p.get(1) in d.location}
    edges={name:{(m.get(1),m.get(2,m.get(1))) for m in map(Message,p.all(6))}
           for name,p in components.items()}
    for r in d.objects.values():
        origin=d.location[r.oid]
        for info in r.infos:
            for key in info.packed(5):
                require(key in d.objects,f'record {r.oid} points to missing object {key}')
                counts['object_references']+=1
                target=d.location[key]
                if target!=origin and target in components and origin in edges:
                    require((components[target].get(1),key) in edges[origin],
                            f'missing component edge from {r.oid} to {key}')
                    counts['component_references']+=1
            for aid in info.packed(6):
                require(aid in catalog,f'uncataloged data reference {aid} from {r.oid}')
                counts['data_references']+=1
        if created and r.kind==2025 and r.body.sub(1,11,1).get(3) and r.body.sub(1,1).string(2,'').startswith('pages-lab-'):
            from .picture_fill import checked
            for asset in checked(r):
                require(media.get(asset,{}).get('available'),'unavailable shape picture fill')
        if r.kind in (2001,2005):
            counts['story_units']+=validate_storage(d,r,created)
    m=model if model is not None else project(d)
    require(m['sections'] and m['sections'][0]['offset']==0,'missing first section')
    w,h=m['document']['size']
    require(all(type(n) in (int,float) and math.isfinite(n) and 0<n<=100000 for n in (w,h)),'invalid paper size')
    warnings=[]
    from .resources import unique_catalog
    try:unique_catalog(d.body(2,11006))
    except FormatError as exc:warnings.append(str(exc))
    if d.of_kind(2035) or d.of_kind(2039):
        from .links import validate as check_links
        try:
            state=check_links(d)
            if state['broken'] or state['unplaced']:warnings.append('unresolved or unplaced body bookmark')
        except (KeyError,TypeError,ValueError):warnings.append('unrecognized bookmark graph')
        require(not created or not warnings,'unresolved native bookmark or link target')
    from .threads import check as thread_check
    thread_check(d,m)
    from .section_art import verify as verify_section_art
    verify_section_art(d,m,created,warnings)
    from .inline_place import verify as verify_inline
    verify_inline(d,m,created)
    from .lists import validate_pictures
    validate_pictures(d,created)
    for part in m['sections']:
        if 'template_id' in part and not part['template_id']:warnings.append('unresolved page template')
    for entry in m['masters']:
        items=entry['objects']
        if created and items:
            require(sorted(o['order'] for o in items)==list(range(len(items))),
                    'invalid template layer sequence')
            require(len({o['tag'] for o in items})==len(items),'duplicate template tag')
        if any(o.get('unverified_owner') for o in entry['objects']):
            warnings.append(f"unverified template owner on {entry['id']}")
    for oid,o in m['objects'].items():
        if o['kind']=='connector' and 'connection' not in o:
            warnings.append(f'unverified connection line or endpoint on {oid}')
        if o['kind']=='unmodeled':warnings.append(f'unmodeled object {oid}')
        if o['kind']=='chart' and ('grid' not in o['chart'] or o['chart']['type']=='unknown'):
            warnings.append(f'unmodeled chart data on {oid}')
        if o['kind']=='table' and ('cells_unavailable' in o['table'] or
              any(c['kind']=='unmodeled' for c in o['table'].get('cells',[]))):
            warnings.append(f'incomplete scalar decoding for table {oid}')
        if o['kind']=='table' and o['table'].get('formula_cells'):
            from .expressions import status as calculations
            state=calculations(d,oid,o['table'])
            if not state['verified']:
                detail='unverified program or graph' if state.get('unmodeled') else 'stale result'
                require(not created,f'{detail} in authored table {oid}')
                warnings.append(f'{detail} in table {oid}')
        if o['kind']=='table' and any('unmodeled_styles' in c for c in o['table'].get('cells',[])):
            warnings.append(f'unsupported local style overrides on table {oid}')
        if o['kind']=='table' and any('highlighting' in c and
               not c['highlighting'].get('cache_consistent') for c in o['table'].get('cells',[])):
            warnings.append(f'unsupported or inconsistent conditional highlighting on table {oid}')
        if o.get('kind')=='group':
            children=o.get('children',[])
            if (not children or len(set(children))!=len(children) or any(
                    m['objects'].get(c,{}).get('group_id')!=oid for c in children)):
                warnings.append(f'unresolved group contents on {oid}')
        if o.get('unresolved_group'):warnings.append(f'unresolved group path on {oid}')
        if created:
            require(o['placement'] in ('fixed','inline','template','grouped','anchored','section'),'unattached drawing')
            if o['placement']=='anchored':
                require(o.get('parent')==m['document']['body_id'] and m['layer_order'].count(oid)==1 and
                        o['anchors'][0].get('relative_codes')==[0,0],'unexpected anchor or order')
            if o['placement']=='grouped':
                require('page_box' in o and o.get('containing_page') and
                        o.get('group_id') not in d.objects[oid].infos[0].packed(5),
                        'bad member placement or strong parent link')
            require(len(o['pages'])+len(o['anchors'])+int(o['placement'] in ('template','grouped','section'))==1,
                    'ambiguous drawing placement')
            if o['kind']=='table':
                from .grid import validate_index
                validate_index(d,o['table'])
            if o['placement'] in ('fixed','section'):
                x,y,bw,bh=o['box']
                positive=(bw==bh==0 if o['kind']=='audio' else min(bw,bh)>0)
                if o.get('geometry_kind')=='line':
                    positive=min(bw,bh)>=0 and max(bw,bh)>=.99
                    require(o['path']['natural_size']==[bw,bh],'line box and local path differ')
                require(x>=-.001 and y>=-.001 and positive and x+bw<=w+.01 and y+bh<=h+.01,
                        f'object {oid} leaves the page')
        for label in ('caption','title'):
            if label not in o:continue
            entry=o[label]
            if 'storage_id' not in entry:
                warnings.append(f'unmodeled {label} for object {oid}')
                continue
            cap=d.body(entry['id'],633).sub(1)
            require(entry['storage_id'] in m['stories'],f'missing {label} storage for object {oid}')
            path=read_path(cap.sub(1,3))
            if path:
                for k in (1,2):
                    values=[v for entry in path['commands'] for v in entry[k::2]]
                    require(values and max(values)>min(values),f'degenerate {label} path on object {oid}')
            if created:
                require(cap.sub(1,1).rid(2)==oid and path and
                        abs(path['natural_size'][0]-o['box'][2])<.01,
                        f'wrong {label} owner or width on object {oid}')
        if o.get('mask_id'):
            mask=o.get('mask',{})
            ok=mask.get('parent_matches') and mask.get('shape') not in ('other','unmodeled')
            if not ok:warnings.append(f'unmodeled image mask on {oid}')
            if created:
                require(ok and o['mask_id'] in d.objects[oid].infos[0].packed(5),
                        f'new image {oid} has a bad mask attachment')
                from .util import box_of
                box_of(mask['box'],o['local_size'])
        if o['kind']=='model3d':
            from .scene import eligible as scene_ok
            if not (o.get('model') and scene_ok(d.objects[oid]) and
                    all(media.get(v,{}).get('available') for v in o['assets'].values())):
                warnings.append(f'unmodeled or unavailable 3D object {oid}')
        if o['kind']=='gallery':
            from .gallery import supported
            if not supported(d,o):
                warnings.append(f'empty or unmodeled image gallery on {oid}')
            else:
                for item in o['gallery']['slides']:
                    if any(not media.get(aid,{}).get('available') for aid in item['assets'].values()):
                        warnings.append(f'missing slide image on gallery {oid}')
        if o['kind'] in ('movie','audio'):
            from .media import eligible
            if not eligible(o):warnings.append(f'unmodeled movie or sound on {oid}')
            elif (any(not media.get(aid,{}).get('available') for aid in o['assets'].values())
                  or set(d.objects[oid].infos[0].packed(6))!=set(o['assets'].values())):
                warnings.append(f'check movie or sound resources for {oid}')
            elif created:
                from .iso_media import tracks
                data=d.read(media[o['assets'][o['kind']]]['member'])
                stored=o['tracks']
                parsed=tracks(data)
                require(len(stored)==len(parsed) and all(all(t[k]==v for k,v in q.items())
                        for t,q in zip(stored,parsed)),f'wrong encoded tracks for {oid}')
        if o['kind'] in ('image','equation'):
            if o['kind']=='equation' and not media.get(d.body(1).rid(45),{}).get('available'):
                warnings.append(f'equation {oid} lacks its local equation environment')
            aid=o.get('assets',{}).get('image')
            if not media.get(aid,{}).get('available'):
                warnings.append(f'image {oid} lacks local bytes')
            if o['kind']=='image' and (o.get('adjustments') or o.get('unmodeled_adjustments') or
                                       'adjusted' in o['assets'] or 'adjusted_thumbnail' in o['assets']):
                try:
                    from .adjustment import _image,_parameters
                    picture=_image(d.objects[oid])
                    _parameters(picture)
                    require(all(media.get(asset,{}).get('available') for asset in o['assets'].values()),
                            'missing adjustment bytes')
                except (ValueError,KeyError,TypeError):
                    require(not created,'incomplete adjusted image')
                    warnings.append(f'unverified picture adjustments on {oid}')
    if m['history']:warnings.append('operation history present, use Pages on a duplicate for edits')
    if m['review'] or m['document']['tracking'] or d.of_kind(3056):
        warnings.append('review markers or active tracking, use Pages on a duplicate for edits')
    if hashes:
        digests={}
        for name in d.source:
            blob=d.read(name) # also check CRC of every ZIP member
            if name.startswith('Data/'):
                digests[name]=(len(blob),sha1(blob,usedforsecurity=False).digest())
        for aid,info in media.items():
            if not info['available']:
                if not info.get('locator_only'):warnings.append(f'missing resource {aid}')
                continue
            length,digest=digests[info['member']]
            x=catalog[aid]
            if x.get(18) not in (None,0,length):warnings.append(f'resource length differs for {aid}')
            if x.get(2) and len(x.get(2))==20 and x.get(2)!=digest:warnings.append(f'resource digest differs for {aid}')
    if created:
        require(not warnings,'; '.join(warnings))
        p,key=identity(d)
        require(p['documentUUID']==key and p['versionUUID']==d.body(2).sub(2).string(2),'identity mismatch')
    return dict(ok=True,records=len(d.objects),streams=len(d.components),
                exact_streams=d.identical_streams,object_references=counts['object_references'],
                component_references=counts['component_references'],data_references=counts['data_references'],total_story_units=counts['story_units'],
                packaged_resources=sum(x['available'] for x in media.values()),
                external_locators=sum(bool(x.get('locator_only')) for x in media.values()),
                sections=len(m['sections']),objects=len(m['objects']),warnings=warnings)

def repacked(a,b):
    require(a.source.keys()==b.source.keys(),'logical member set changed')
    for name in a.source:
        if name in a.components:
            require([r.encode() for r in a.components[name]]==[r.encode() for r in b.components[name]],
                    f'repacked record change in {name}')
        else:require(a.read(name)==b.read(name),f'member changed in {name}')
    return structural(b)
