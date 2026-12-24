# SPDX-License-Identifier: MPL-2.0
"""Content-free manifests and raw deltas, including unrecognized records and resources."""
from __future__ import annotations
from collections import Counter
from hashlib import sha256
import json

from .archive import Document
from .graph import PREVIEWS
from .snapshot import fingerprint
from .util import require
from .wire import FormatError,Message

VERSION=1
GENERATED={'Metadata/Properties.plist','Metadata/DocumentIdentifier',
           'Metadata/BuildVersionHistory.plist'}|PREVIEWS


def digest(data):
    return sha256(data).hexdigest()


def category(d,name):
    if name in d.components:
        if 'ViewState' in name:return 'view'
        if name==d.location[1]:return 'document'
        if name==d.location[2]:return 'metadata'
        if name==d.location.get(d.body(1).rid(2)):return 'styles'
        return 'model'
    if name.startswith('Data/'):return 'resource'
    return 'generated' if name in GENERATED else 'other'


def manifest(d,*,dependencies=False):
    """Name hashes let reports describe unknown member changes without exposing paths."""
    members={}
    objects={}
    modes={name:category(d,name) for name in d.source}
    names={name:digest(name.encode('utf-8')) for name in d.source}
    for name in sorted(d.source):
        raw=d.read(name)
        members[names[name]]=dict(group=modes[name],bytes=len(raw),sha256=digest(raw))
    for key,obj in sorted(d.objects.items()):
        path=d.location[key]
        row=dict(type=obj.kind,group=modes[path],member=names[path],sha256=digest(obj.encode()),
                 payloads=len(obj.payloads),size=sum(map(len,obj.payloads)))
        if dependencies:
            row.update(refs=sorted(set(i for info in obj.infos for i in info.packed(5))),
                       data=sorted(set(i for info in obj.infos for i in info.packed(6))))
        objects[key]=row
    return dict(version=VERSION,container=d.container,members=members,objects=objects)


def raw_diff(a,b):
    """Use only with both archives open. No interpretation of embedded links or media."""
    left,right=[manifest(d) for d in (a,b)]
    counts=Counter()
    changes={}
    for section in ('members','objects'):
        first,second=left[section],right[section]
        group=changes[section]={}
        for k in sorted(first.keys()|second.keys()):
            u=first.get(k)
            v=second.get(k)
            if u==v:continue
            state='added' if u is None else 'removed' if v is None else 'changed'
            item=u or v
            counts[section+'.'+item['group']+'.'+state]+=1
            record=dict(action=state,group=item['group'],before=u,after=v)
            if section=='objects' and u and v:
                x,y=a.objects[k],b.objects[k]
                record['descriptor_changed']=bytes(x.header)!=bytes(y.header)
                try:
                    m,n=x.body,y.body
                    record['primary_fields']=[f for f in sorted({p.n for p in m.fields+n.fields})
                                               if m.all(f)!=n.all(f)]
                except (FormatError,TypeError):
                    record['opaque_primary']=True
                record['secondary_changed']=x.payloads[1:]!=y.payloads[1:]
            group[k]=record
    return dict(version=VERSION,changes=changes,summary=dict(sorted(counts.items())),
                matched_objects=len(left['objects'])-len(set(changes['objects'])&set(left['objects'])),
                matched_members=len(left['members'])-len(set(changes['members'])&set(left['members'])))


def inventory(source,other=None):
    paths=[source] if other is None else [source,other]
    initial=[fingerprint(p) for p in paths]
    with Document(source) as a:
        if other is None:result=manifest(a,dependencies=True)
        else:
            with Document(other) as b:result=raw_diff(a,b)
    require(initial==[fingerprint(p) for p in paths],'input changed during inventory')
    result['source_sha256']=initial[0]['sha256']
    if other is not None:result['other_sha256']=initial[1]['sha256']
    return result

