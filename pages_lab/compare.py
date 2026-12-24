# SPDX-License-Identifier: MPL-2.0
"""Exact transaction replay and a separate semantic comparison for native resaves."""
from __future__ import annotations
from collections import Counter
import plistlib
from uuid import UUID

from .check import identity
from .read import project,resolve_style
from .wire import Message,ref,field
from .util import require


def uuid4(value):
    require(isinstance(value,str) and UUID(value).version==4 and str(UUID(value)).upper()==value,
            'invalid generated document identifier')
    return value


def pair_uuid(halves,*,legacy=False):
    require([(f.n,f.wire) for f in halves.fields]==[(1,0),(2,0)],'malformed UUID pair')
    def key(order):
        return UUID(bytes=b''.join(halves.get(k).to_bytes(8,order) for k in (1,2)))
    # The first lab fixtures generated RFC v4 pairs in network byte order.
    # Accept them when replaying old object maps. New output follows Pages.
    value=key('little')
    if value.version!=4 and legacy:value=key('big')
    require(value.version==4,'invalid generated UUID pair')
    return value

def normalized_metadata(tx,r):
    m=r.body
    uuid4(m.sub(2).string(2))
    m=m.within((2,),lambda x:x.put(2,'version'))
    rows=[]
    observed=set()
    for raw in m.all(3):
        component=Message(raw)
        uuids=[]
        for pair in component.all(11):
            item=Message(pair)
            oid=item.get(1)
            if oid in tx.by_id:
                halves=item.sub(2)
                key=pair_uuid(halves,legacy=True)
                require(key not in observed,'duplicate generated object identifier')
                observed.add(key)
                pair=bytes(item.put(2,b''))
            uuids.append(pair)
        rows.append(component.replace(11,uuids))
    require(len(observed)==sum(map(len,tx.uuid.values())),'missing object identifier')
    return r.changed(m.replace(3,rows)).encode()


def normalized(tx,r):
    if r.oid==2:return normalized_metadata(tx,r)
    if r.kind==3009 and r.oid in tx.by_id:
        from .connections import normalized as connector
        return connector(r)
    if r.kind==10143 and r.oid in tx.page_assignments:
        return r.changed(r.body.within((4,),lambda x:x.put(1,b''))).encode()
    if r.oid in tx.by_id and r.kind==2031:
        uuid4(r.body.sub(1).string(1))
        return r.changed(r.body.within((1,),lambda x:x.put(1,'placeholder'))).encode()
    if r.kind==5021 and (r.oid in tx.by_id or r.oid in tx.chart_growth or r.oid in tx.chart_keys):
        from .charts import normalized_chart
        m=r.body
        if r.oid in tx.by_id or r.oid in tx.chart_growth:
            m=normalized_chart(m,uuid4,tx.chart_growth.get(r.oid,(0,0)))
        if r.oid in tx.chart_keys:
            from .chart_format import normalize_keys
            m=m.within((10000,),lambda q:normalize_keys(q,tx.chart_keys[r.oid]))
        return r.changed(m).encode()
    if r.oid in tx.by_id and r.kind in (2034,2035,2036,2039,2042):
        from .fields import normalize
        return normalize(tx,r,uuid4)
    if r.oid in tx.by_id and r.kind==2032:
        uuid4(r.body.sub(1).string(1))
        return r.changed(r.body.within((1,),lambda x:x.put(1,'link'))).encode()
    return r.encode()


def properties(values):
    p=values.copy()
    uid=uuid4(p.pop('documentUUID'))
    version=uuid4(p.pop('versionUUID'))
    require(p.pop('revision')=='0::'+version,'unexpected document revision')
    for k in ('stableDocumentUUID','shareUUID'):
        if k in p:require(p.pop(k)==uid,'unexpected document identity')
    if 'privateUUID' in p:uuid4(p.pop('privateUUID'))
    return p


def against(tx,d):
    """Compare every member and record after substituting fresh identifiers."""
    expected=(set(tx.d.source)|set(tx.extra))-tx.omit
    require(set(d.source)==expected,'member set differs')
    ignored={'Metadata/Properties.plist','Metadata/DocumentIdentifier'}
    p,key=identity(d)
    want=plistlib.loads(tx.extra['Metadata/Properties.plist'])
    require(key==p['documentUUID'] and p['versionUUID']==d.body(2).sub(2).string(2),'identity mismatch')
    require(key!=identity(tx.d)[1],'the derivative needs a fresh identity')
    require(p.keys()==want.keys() and properties(p)==properties(want),'document properties differ')
    count=0
    for name in sorted(expected-ignored):
        if name in tx.d.components or name in tx.added_components.values():
            want=[tx.changed.get(r.oid,r) for r in tx.d.components.get(name,[]) if r.oid not in tx.consumed]+tx.new.get(name,[])
            have=d.components[name]
            require(len(want)==len(have),'record count differs')
            for a,b in zip(want,have,strict=True):
                require(a.oid==b.oid and normalized(tx,a)==normalized(tx,b),
                        f'content or metadata differs in object {a.oid}')
                count+=1
        else:
            content=tx.extra[name] if name in tx.extra else tx.d.read(name)
            require(content==d.read(name),'member content differs')
    require(count==len(d.objects),'unexpected objects')
    from .fields import check_targets
    check_targets(tx,d)
    from .connections import verify_ids
    verify_ids(tx,d)
    from .masters import verify_assignments
    verify_assignments(tx,d)
    result={'replay':True,'matched_records':count,'matched_members':len(expected)}
    if tx.check_table_index:
        from .grid import engine_totals,validate_index
        stats=engine_totals(d)
        require(stats['computed']==stats['stored'],'incorrect calculation node count')
        for obj in project(d)['objects'].values():
            if 'table' in obj:validate_index(d,obj['table'])
        result['calculation_nodes']=stats['computed']
    if tx.created:result['seed']=tx.seed
    return result



def semantics(d):
    """A conservative model for native saves. Include IDs and omit volatile language analysis."""
    m=project(d,True)
    for st in m['stories'].values():
        for key in ('language','dictation'):
            st['runs'].pop(key,None)
    for obj in m['objects'].values():
        if obj['placement']=='inline' and 'box' in obj:
            # The position of a flowing object belongs to the layout engine.
            obj['box']=[None,None,*obj['box'][2:]]
    return m


def differences(a,b,*,limit=40):
    """Report paths, never original text, links, media names or cell contents."""
    import math
    result=[]
    def visit(u,v,path):
        if len(result)>=limit:return
        if type(u) in (int,float) and type(v) in (int,float) and (type(u) is float or type(v) is float):
            if not math.isclose(u,v,rel_tol=1e-7,abs_tol=.0002):result.append(path)
        elif type(u)!=type(v):result.append(path)
        elif isinstance(u,dict):
            for k in sorted(set(u)|set(v),key=str):
                if len(result)>=limit:return
                if k not in u or k not in v:result.append(path+'.'+str(k))
                else:visit(u[k],v[k],path+'.'+str(k))
        elif isinstance(u,list):
            if len(u)!=len(v):result.append(path+'.length')
            for i,(x,y) in enumerate(zip(u,v)):
                if len(result)>=limit:return
                visit(x,y,path+'['+str(i)+']')
        elif u!=v:result.append(path)
    visit(a,b,'document_model')
    return result


def added_thumbnails(before,after,doc):
    """Recognize only new, verified derivative thumbnails on native save.

    Never normalize changed or missing source bytes, previous thumbnails, or
    other data members. Unknown formats stay explicit comparison differences.
    """
    verified=[]
    for oid,obj in after['objects'].items():
        if obj['kind']!='image':continue
        original=before['objects'].get(oid,{})
        if set(original.get('assets',{}))!={'image'} or set(obj.get('assets',{}))!={'image','thumbnail'}:
            continue
        aid=obj['assets']['image']
        thumb=obj['assets']['thumbnail']
        if (original['assets']['image']!=aid
                or before['media'].get(aid)!=after['media'].get(aid)):
            continue
        source=after['media'].get(aid,{})
        target=after['media'].get(thumb,{})
        if not source.get('available') or not target.get('available'):
            continue
        owners=target.get('owners',[])
        if not owners or len(owners)!=len(set(owners)) or oid not in owners:continue
        # Pages can reuse an existing thumbnail from another occurrence of
        # the identical image. Verify both original owners and new owners.
        prior=before['media'].get(thumb)
        retained=prior['owners'] if prior else []
        if prior is not None and (not retained or dict(target,owners=retained)!=prior
                or not set(retained)<set(owners) or len(retained)!=len(set(retained))):continue
        if any(before['objects'].get(i,{}).get('kind')!='image' or
               after['objects'].get(i,{}).get('kind')!='image' or
               before['objects'][i].get('assets',{}).get('image')!=aid or
               before['objects'][i].get('assets',{}).get('thumbnail')!=thumb or
               before['objects'][i]['assets']!=after['objects'][i].get('assets')
               for i in retained):continue
        added=[i for i in owners if i not in retained]
        if oid not in added or any(before['objects'].get(i,{}).get('kind')!='image' or
               after['objects'].get(i,{}).get('kind')!='image' or
               before['objects'][i].get('assets')!={'image':aid} or
               after['objects'][i].get('assets')!={'image':aid,'thumbnail':thumb}
               for i in added):continue
        try:
            from .resources import inspect
            from PIL import Image, ImageChops, ImageStat
            from io import BytesIO
            x=inspect(doc.read(source['member']))
            y=inspect(doc.read(target['member']))
            if max(y.size)!=256 or max(x.size)<=256:continue
            ratio=256/max(x.size)
            if any(abs(a*ratio-b)>1 for a,b in zip(x.size,y.size)):continue
            with Image.open(BytesIO(x.blob)) as full, Image.open(BytesIO(y.blob)) as small:
                expected=full.convert('RGBA').resize(y.size,Image.Resampling.LANCZOS)
                error=ImageStat.Stat(ImageChops.difference(small.convert('RGBA'),expected))
                if max(error.mean)>3 or max(error.rms)>8:continue
                verified.append(dict(object=oid,owners=owners,asset=thumb,source=aid,source_bytes_identical=True,
                                     previous_owners=retained,new_owners=added,
                                     pixels=list(y.size),maximum_channel_rms=round(max(error.rms),4)))
        except (ImportError,ValueError,OSError):
            continue
        for i in added:after['objects'][i]['assets'].pop('thumbnail')
        if prior is None:del after['media'][thumb]
        else:target['owners']=retained
    return verified


def mask_replacements(a,b,before,after):
    """On Reset Mask Pages allocates a new, byte-equivalent 3006 under the same parent."""
    result=[]
    def sole(doc,mid,oid):
        r=doc.objects.get(mid)
        return (r and r.kind==3006 and r.body.sub(1).rid(2)==oid and len(r.payloads)==1 and
                not r.infos[0].packed(5) and not r.infos[0].packed(6) and
                [q.oid for q in doc.objects.values() if any(mid in p.packed(5) for p in q.infos)]==[oid])
    for oid,u in before['objects'].items():
        v=after['objects'].get(oid,{})
        i,j=u.get('mask_id'),v.get('mask_id')
        if u.get('kind')!='image' or not i or not j or i==j or i in b.objects or j in a.objects:continue
        if (u.get('mask',{}).get('parent_matches') and u['mask']==v.get('mask') and
            sole(a,i,oid) and sole(b,j,oid) and a.objects[i].payloads==b.objects[j].payloads and
            bytes(a.objects[i].infos[0])==bytes(b.objects[j].infos[0])):
            v['mask_id']=i
            result.append(dict(owner=oid,before=i,after=j,identical_payload=True))
    return result


def poster_replacements(a,b,before,after):
    """A native poster change can allocate a fresh data ID. Accept only a byte-exact bijection."""
    from .resources import checksum
    def identity(d,oid,pid,desc,stem):
        name=f'{stem}-{pid}.png'
        owner=[(m.get(1),raw) for m in map(Message,d.body(2).all(3)) for raw in m.all(7)
               if Message(raw).get(1)==pid]
        catalog=[raw for raw in d.body(2).all(4) if Message(raw).get(1)==pid]
        if (desc.get('owners')!=[oid] or desc.get('member')!='Data/'+name or not desc.get('available')
                or desc.get('name')!=stem+'.png' or not desc.get('sha256')
                or owner!=[(1,ref(pid)+field(2,ref(oid)+field(2,1)))] or len(catalog)!=1):return
        row=Message(catalog[0])
        raw=d.read(desc['member'])
        if row.get(2)!=checksum(raw) or row.get(18)!=len(raw):return
        if row.string(4)!=name or row.string(3)!=stem+'.png':return
        return bytes(row.put(1,0).put(4,'poster')),raw
    result=[]
    for oid,obj in before['objects'].items():
        other=after['objects'].get(oid,{})
        if obj.get('kind')!=other.get('kind'):continue
        if obj['kind']=='movie':
            attr,stem='poster','posterImage'
            if obj['playback']!=other['playback'] or obj['tracks']!=other['tracks']:continue
        elif obj['kind']=='model3d':
            attr,stem='render','Specimen_usdz - thumbnail'
            aid=obj['assets']['model']
            if (aid!=other['assets']['model'] or obj['model']!=other['model'] or
                    before['media'].get(aid)!=after['media'].get(aid) or
                    not before['media'].get(aid,{}).get('sha256')):continue
        else:continue
        first=obj.get('assets',{}).get(attr)
        second=other.get('assets',{}).get(attr)
        if (not first or not second or first in after['media'] or second in before['media']
                or first==second):continue
        left=before['media'].get(first,{})
        right=after['media'].get(second,{})
        if left.get('sha256')!=right.get('sha256'):continue
        one=identity(a,oid,first,left,stem)
        if not one or one!=identity(b,oid,second,right,stem):continue
        result.append(dict(object=oid,expected=first,actual=second,sha256=left['sha256']))
        other['assets'][attr]=first
        after['media'][first]=dict(after['media'].pop(second),id=first,member=left['member'])
    return result


def grouping(before,after,op):
    """Map only a requested group subtree, by structure and order. Verify all remaining properties."""
    from copy import deepcopy
    page=op['page']
    if op['op']=='group':
        candidates=[o['id'] for o in before['objects'].values()
                    if o.get('children')==op['objects'] and o['pages']==[page]]
    else:candidates=op['children']
    left=before['fixed_pages'].get(page,[])
    right=after['fixed_pages'].get(page,[])
    if not candidates or len(left)!=len(right):return [],after
    ids={}
    stories={}
    visited=set()
    def pair(x,y):
        a=before['objects'].get(x,{})
        b=after['objects'].get(y,{})
        if x in visited or a.get('kind') not in ('shape','textbox','group','image') or a.get('kind')!=b.get('kind'):
            return False
        visited.add(x)
        if x!=y:
            if x in after['objects'] or y in before['objects'] or y in ids:return False
            ids[y]=x
        u,v=a.get('storage_id'),b.get('storage_id')
        if u!=v:
            if (not u or not v or u in after['stories'] or v in before['stories']
                    or v in stories or u in stories.values()):return False
            stories[v]=u
        if len(a.get('children',[]))!=len(b.get('children',[])):return False
        return all(pair(i,j) for i,j in zip(a.get('children',[]),b.get('children',[])))
    for oid in candidates:
        if oid not in left or not pair(oid,right[left.index(oid)]):return [],after
    if not ids and not stories:return [],after
    m=deepcopy(after)
    remap=lambda k:ids.get(k,k)
    m['fixed_pages'][page]=list(map(remap,right))
    m['layer_order']=list(map(remap,m['layer_order']))
    for sid,want in stories.items():
        s=m['stories'].pop(sid)
        s['storage_id']=want
        m['stories'][want]=s
    for oid,want in ids.items():
        o=m['objects'].pop(oid)
        o['id']=want
        m['objects'][want]=o
    for o in m['objects'].values():
        if o['id'] not in visited:continue
        if 'storage_id' in o:o['storage_id']=stories.get(o['storage_id'],o['storage_id'])
        for k in ('group_id','parent'):
            if k in o:o[k]=remap(o[k])
        for k in ('children','group_path'):
            if k in o:o[k]=list(map(remap,o[k]))
    for row in m['media'].values():
        row['owners']=sorted(map(remap,row['owners']))
    return [dict(expected=v,actual=k) for k,v in {**ids,**stories}.items()],m


def new_attachment(a,b,one,two,oid):
    """Native anchor changes may recreate a 2003. Accept only the exact same payload and owner."""
    from .text import entries
    u=one['objects'].get(oid,{}).get('anchors',[])
    v=two['objects'].get(oid,{}).get('anchors',[])
    if len(u)!=1 or len(v)!=1:return []
    x,y=u[0]['attachment_id'],v[0]['attachment_id']
    sid=u[0]['storage_id']
    if x==y or x in b.objects or y in a.objects or v[0]['storage_id']!=sid:return []
    r,s=a.objects[x],b.objects[y]
    if r.kind!=2003 or s.kind!=2003 or r.changed(r.body,y).encode()!=s.encode():return []
    for d,k in ((a,x),(b,y)):
        if [t.oid for t in d.objects.values() if any(k in m.packed(5) for m in t.infos)]!=[sid]:return []
        if [e.get(1) for e in entries(d.body(sid),9) if e.rid(2)==k]!=[u[0]['offset']]:return []
    for entry in two['stories'][sid]['runs']['attachment']:
        if entry.get('ref')==y:entry['ref']=x
    v[0]['attachment_id']=x
    return [dict(expected=x,actual=y,object=oid)]

def local_styles(a,b,one,two,ops):
    """Allow only temporary layout, list, initial or paragraph IDs replaced by explicitly requested edits.

    Match a complete style record byte for byte except its ID. Also require a
    bijection between all uses. A parent's ID, unknown properties and other
    styles are not normalized.
    """
    from .text import runs_for
    result=[]
    relevant=[]
    for op in ops:
        if op['op']=='list':
            relevant.extend(dict(op='list',at=it['at'],storage=op['storage']) for it in op['items']
                            if 'override' in it['to'])
        elif op['op'] in ('paragraph_format','columns','drop_cap','character_format'):relevant.append(op)
    for op in relevant:
        key,n,kind={'list':('list',7,2023),'columns':('layout',12,2024),
                    'paragraph_format':('paragraph',5,2022),'drop_cap':('drop_cap',28,10024),
                    'character_format':('character',8,2021)}[op['op']]
        sid=one['document']['body_id'] if op['storage']=='body' else op['storage']
        if sid not in two['stories']:continue
        def at(d):
            return dict(runs_for(d.body(sid),n)).get(op['at'])
        i,j=at(a),at(b)
        # The application allocates dormant styles on first save. A new ID in
        # the replay can be taken by one of these, never by a second active style.
        if not i or not j or i==j or i in two['styles'] or j in a.objects:continue
        if i in b.objects and b.objects[i].kind==kind:continue
        r,s=a.objects[i],b.objects[j]
        if r.kind!=kind or s.kind!=kind or r.header.put(1,j).raw!=s.header.raw or r.payloads!=s.payloads:continue
        if not r.body.sub(1).get(4) or not r.body.sub(1).rid(3):continue
        def uses(p,v):
            return sorted((x,e['offset']) for x,t in p['stories'].items()
                          for e in t['runs'].get(key,[]) if e.get('ref')==v)
        locations=uses(one,i)
        if not locations or locations!=uses(two,j):continue
        for owner,pos in locations:
            for item in two['stories'][owner]['runs'][key]:
                if item.get('ref')==j:item['ref']=i
        new=two['styles'].pop(j)
        two['styles'][i]=dict(new,id=i)
        result.append(dict(expected=i,actual=j,uses=len(locations),identical_payload=True))
    return result


def formula_ids(a,b,one,two):
    """Pages may assign different 6005 keys to identical formulas.

    Only remap through an exact, address-preserving bijection of programs and
    uses when both documents independently pass the dependency and cache tests.
    """
    from .expressions import status
    result=[]
    for oid,obj in one['objects'].items():
        left=obj.get('table',{})
        right=two['objects'].get(oid,{}).get('table',{})
        if not left.get('formula_cells') or right.get('model_id')!=left.get('model_id'):continue
        def group(table):
            uses={}
            for c in table.get('cells',[]):
                if 'formula' not in c:continue
                item=c['formula']
                uses.setdefault(item.get('id'),[]).append((c['row'],c['column'],item.get('program_sha256')))
            return {tuple(v):k for k,v in uses.items()}
        u,v=group(left),group(right)
        if u.keys()!=v.keys() or u==v:continue
        if not (status(a,oid,left)['verified'] and status(b,oid,right)['verified']):continue
        keys={v[k]:u[k] for k in u if u[k]!=v[k]}
        result.extend(dict(object=oid,expected=i,actual=j) for j,i in keys.items())
        for c in right['cells']:
            item=c.get('formula')
            if item and item.get('id') in keys:item['id']=keys[item['id']]
    return result


def inherited_cell_properties(a,b,one,two):
    """Pages folds redundant bold and alignment into an unchanged named style.

    Report each removal. Never infer missing defaults, additions, shifts of
    role, missing parents or any other differences. Keep raw reads literal.
    """
    from .cell_styles import origin,ALIGN
    result=[]
    for oid,obj in one['objects'].items():
        table=obj.get('table')
        target=two['objects'].get(oid,{}).get('table')
        if not table or not target or table.get('model_id')!=target.get('model_id'):continue
        mid=table.get('model_id')
        if mid not in a.objects or mid not in b.objects:continue
        for x,y in zip(table.get('cells',[]),target.get('cells',[])):
            raw=x.get('cell_style')
            if not raw or 'unmodeled_styles' in x or 'unmodeled_styles' in y:continue
            if (x['row'],x['column'])!=(y['row'],y['column']):continue
            pos=x['row']-1,x['column']-1
            parent=origin(a.body(mid),pos,6)
            if not parent or origin(b.body(mid),pos,6)!=parent:continue
            u,v=a.objects.get(parent),b.objects.get(parent)
            if not u or not v or u.kind!=2022 or v.kind!=2022 or u.payloads!=v.payloads:continue
            if len(u.payloads)!=1 or not u.body.sub(1).get(1) or u.body.sub(1).get(4):continue
            for key,n in [('bold',11),('align',12)]:
                if key not in raw or key in y.get('cell_style',{}):continue
                expected=ALIGN.index(raw[key]) if key=='align' else int(raw[key])
                if u.body.sub(n).all(1)!=[expected]:continue
                result.append(dict(object=oid,row=x['row'],column=x['column'],property=key,
                                   inherited=raw.pop(key),unchanged_parent=parent))
            if not raw:x.pop('cell_style')
    return result


def running_fields(a,b,one,two,ops):
    """Allow a different new 2043 ID only at the same requested slot and position."""
    from .text import runs_for
    verified=[]
    for op in ops:
        if op['op']!='running':continue
        key=op['storage']
        if key not in two['stories']:continue
        u=one['stories'][key]['runs'].get('attachment',[])
        v=two['stories'][key]['runs'].get('attachment',[])
        if len(u)!=len(v):continue
        for x,y in zip(u,v):
            i,j=x.get('ref'),y.get('ref')
            if not i or not j or i==j or i in b.objects or j in a.objects or x['offset']!=y['offset']:continue
            r,s=a.objects[i],b.objects[j]
            if r.kind!=2043 or s.kind!=2043 or len(r.payloads)!=1 or len(s.payloads)!=1:continue
            if r.changed(r.body,j).encode()!=s.encode():continue
            def owned(doc,oid):
                return ([(item.oid,p) for item in doc.of_kind(2001) for p,t in runs_for(item.body,9)
                         if t==oid]==[(key,x['offset'])] and
                        [item.oid for item in doc.objects.values()
                         if any(oid in info.packed(5) for info in item.infos)]==[key])
            if not owned(a,i) or not owned(b,j):continue
            y['ref']=i
            verified.append(dict(storage=key,offset=x['offset'],expected=i,actual=j,identical_payload=True))
    return verified


def note_replacements(a,b,one,two,ops):
    """Compare a requested plain note created independently in Pages."""
    from .text import runs_for,reference_table,refs_for,plain
    from .graph import record
    if len(ops)!=1 or ops[0]['op']!='add_note' or not isinstance(ops[0]['text'],str):return []
    op=ops[0]
    body=one['document']['body_id']
    if two['document']['body_id']!=body:return []

    def ids(d,m):
        root=d.body(body)
        obj=dict(runs_for(root,16)).get(op['at'])
        style=dict(runs_for(root,8)).get(op['at'])
        if not obj or not style:return
        r=d.objects[obj]
        sid=r.body.rid(2)
        if r.kind!=2008 or sid not in m['stories']:return
        s=d.body(sid)
        points=runs_for(s,9)
        if not (s.get(1)==2 and plain(s)=='\ufffc '+op['text'] and len(points)==1 and
                points[0][0]==0 and runs_for(s,8)==[(0,style),(1,None)]):return
        aid=points[0][1]
        if not aid or d.objects[aid].kind!=2004 or style not in m['styles']:return
        for target,owner in ((aid,sid),(sid,obj),(obj,body)):
            if ([v.oid for v in d.objects.values() if any(target in info.packed(5) for info in v.infos)]!=[owner]
                    or d.location[target]!=d.location[body]):return
        return obj,sid,aid,style

    initial=ids(a,one)
    saved=ids(b,two)
    if not initial or not saved or initial==saved:return []
    if len(set(initial))!=4 or len(set(saved))!=4:return []
    if any(i!=j and (i in b.objects or j in a.objects) for i,j in zip(initial,saved)):return []
    ref1,s1,mark1,c1=initial
    ref2,s2,mark2,c2=saved
    if any(len(d.objects[k].payloads)!=1 for d,subset in ((a,initial),(b,saved)) for k in subset):return []
    if any(a.objects[i].changed(a.body(i),j).encode()!=b.objects[j].encode()
           for i,j in ((mark1,mark2),(c1,c2))):return []
    if record(b.objects[ref2],b.body(ref2).put(2,ref(s1)),oid=ref1,refs=[s1]).encode()!=a.objects[ref1].encode():return []
    def clean(d,sid,style,aid):
        r=d.objects[sid]
        if set(r.infos[0].packed(5))!=set(refs_for(r.body)) or r.infos[0].packed(6):return
        m=r.body.replace(19,[]).replace(20,[]).put(8,reference_table([(0,c1),(1,None)]))
        m=m.put(9,reference_table([(0,mark1)]))
        return record(r,m,oid=s1,refs=refs_for(m)).encode()
    expected=clean(a,s1,c1,mark1)
    if expected is None or expected!=clean(b,s2,c2,mark2):return []
    if c1!=c2:
        for m,style,sid in ((one,c1,s1),(two,c2,s2)):
            uses=[(key,q['offset']) for key,s in m['stories'].items() for q in s['runs'].get('character',[])
                  if q.get('ref')==style]
            if sorted(uses)!=sorted([(body,op['at']),(sid,0)]):return []
        two['styles'][c1]=dict(two['styles'].pop(c2),id=c1)
    moved=two['stories'].pop(s2)
    moved['storage_id']=s1
    moved['runs']['attachment'][0]['ref']=mark1
    moved['runs']['character'][0]['ref']=c1
    two['stories'][s1]=moved
    for entry in two['stories'][body]['runs']['footnote']:
        if entry.get('ref')==ref2:entry.update(ref=ref1,note=s1)
    for entry in two['stories'][body]['runs']['character']:
        if entry.get('ref')==c2:entry['ref']=c1
    return [dict(expected=i,actual=j,type=a.objects[i].kind) for i,j in zip(initial,saved) if i!=j]


def contents_replacements(a,b,one,two):
    """A native heading edit creates fresh 2052 entries and 2010 labels.

    Match only a one-to-one set of identical records at the same position
    under the original two owners. Neither graph may hold both ID sets.
    """
    from .text import runs_for
    result=[]
    for oid,obj in one['objects'].items():
        if obj['kind']!='contents':continue
        other=two['objects'].get(oid,{})
        sid=obj['storage_id']
        if other.get('kind')!='contents' or other.get('storage_id')!=sid:continue
        left=obj['contents']['entries']
        right=other['contents']['entries']
        x=one['stories'][sid]['runs'].get('attachment',[])
        y=two['stories'][sid]['runs'].get('attachment',[])
        if not (0<len(x)==len(y)==len(left)==len(right)<=100):continue
        updates=[]
        valid=True
        for kind,owner,u,v,key in [(2052,oid,left,right,'id'),(2010,sid,x,y,'ref')]:
            old=[r.get(key) for r in u]
            new=[r.get(key) for r in v]
            if not all(old+new) or len(set(old))!=len(old) or len(set(new))!=len(new):
                valid=False
                break
            if kind==2052:
                if (a.body(oid).refs(3)!=old or b.body(oid).refs(3)!=new or
                        a.body(oid).all(4)!=b.body(oid).all(4)):
                    valid=False
                    break
            elif ([p for p,_ in runs_for(a.body(sid),9)]!=[p for p,_ in runs_for(b.body(sid),9)]):
                valid=False
                break
            for p,q,i,j in zip(u,v,old,new):
                if {**p,key:j}!=q or (i!=j and (i in b.objects or j in a.objects)):
                    valid=False
                    break
                r,s=a.objects[i],b.objects[j]
                if (r.kind!=s.kind or r.kind!=kind or len(r.payloads)!=1 or
                        r.changed(r.body,j).encode()!=s.encode() or
                        any([t.oid for t in d.objects.values() if any(val in info.packed(5) for info in t.infos)]!=[owner]
                            for d,val in ((a,i),(b,j)))):
                    valid=False
                    break
                if i!=j:updates.append((q,key,i,j,kind,owner))
            if not valid:break
        if valid:
            for row,key,i,j,kind,owner in updates:
                row[key]=i
                result.append(dict(owner=owner,type=kind,expected=i,actual=j,identical_payload=True))
    return result


def native(a,b,group_op=None,anchor_op=None,ops=()):
    from .check import structural
    before=structural(a)
    after=structural(b)
    one,two=semantics(a),semantics(b)
    thumbnails=added_thumbnails(one,two,b)
    notes=note_replacements(a,b,one,two,ops)
    contents=contents_replacements(a,b,one,two)
    masks=mask_replacements(a,b,one,two)
    posters=poster_replacements(a,b,one,two)
    changes=[]
    if group_op:changes,two=grouping(one,two,group_op)
    anchors=new_attachment(a,b,one,two,anchor_op['object']) if anchor_op else []
    from .table_style import equivalent
    styles=local_styles(a,b,one,two,ops)+equivalent(a,b,one,two,ops)
    from .line_style import equivalent as line_equivalent
    styles+=line_equivalent(a,b,one,two,ops)
    from .chart_format import equivalent as chart_equivalent
    charts=chart_equivalent(a,b,one,two,ops)
    from .equations import equivalent as equation_equivalent
    equations=equation_equivalent(a,b,one,two,ops)
    running=running_fields(a,b,one,two,ops)
    remapped=formula_ids(a,b,one,two)
    folded=inherited_cell_properties(a,b,one,two)
    diff=differences(one,two)
    return dict(ok=not diff,semantic_match=not diff,checked=list(one),
                reassigned_attachments=anchors,reassigned_styles=styles,verified_page_fields=running,verified_chart_roles=charts,
                verified_equation_renderings=equations,verified_contents_cache=contents,verified_note_records=notes,group_id_changes=changes,verified_inherited_cell_properties=folded,verified_formula_keys=remapped,
                verified_added_thumbnails=thumbnails,verified_reassigned_masks=masks,verified_reassigned_posters=posters,
                ignored=['language and dictation analysis','inline drawing origin','non-projected metadata'],
                differences=diff,limit=40,records_before=before['records'],records_after=after['records'],
                warnings_before=before['warnings'],warnings_after=after['warnings'])


def compare(source,destination,spec=None,assets=None,*,native_save=False):
    from .archive import Document
    from .check import repacked
    from .edit import edit,check_edit
    from tempfile import TemporaryDirectory
    from pathlib import Path
    require(spec is not None or not assets,'--asset needs an edit specification')
    with Document(destination) as out:
        if spec is not None:
            if not native_save:return check_edit(source,spec,out,assets)
            with TemporaryDirectory(prefix='pages-native-check-') as tmp:
                expected=Path(tmp)/'expected.pages'
                edit(source,spec,expected,assets)
                ops=spec['operations']
                group_op=ops[0] if len(ops)==1 and ops[0]['op'] in ('group','ungroup') else None
                anchor_op=ops[0] if len(ops)==1 and ops[0]['op'] in ('attach','anchor_offset') else None
                with Document(expected) as model:return native(model,out,group_op,anchor_op,ops)
        with Document(source) as original:
            return native(original,out) if native_save else repacked(original,out)
