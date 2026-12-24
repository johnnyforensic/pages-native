# SPDX-License-Identifier: MPL-2.0
"""Keep originals out of Pages and audit what a native save changed.

A clean audit verifies declared constraints, not universal compatibility or
visual fidelity. No application is opened and no file in the package is edited.
"""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from .archive import Document
from .check import structural
from .compare import differences,semantics
from .snapshot import snapshot,duplicate,fingerprint
from .util import require,fields,string,num,flag
from .wire import FormatError
from .inventory import raw_diff

ACTIVE='Work.pages'


def stage(source, folder):
    """A second byte-copy is the only file to open in the native application."""
    folder=Path(folder)
    result=snapshot(source,folder)
    prior=folder/'source.pages'
    before=fingerprint(prior)
    from .resources import unique_catalog
    with Document(prior) as captured:unique_catalog(captured.body(2,11006))
    with TemporaryDirectory(dir=folder,prefix='.work-') as temp:
        active=Path(temp)/ACTIVE
        duplicate(prior,active,before)
        require(fingerprint(active)==before,'work copy verification failed')
        snapshot(source,folder,verify=True)
        output=folder/ACTIVE
        require(not output.exists() and not output.is_symlink(),'work path already taken')
        if active.is_file():os.link(active,output)
        else:
            # Claim the directory exclusively before publishing its children.
            output.mkdir(mode=0o700)
            for child in active.iterdir():child.rename(output/child.name)
    require(fingerprint(output)==before,'work copy altered while publishing')
    return dict(**result,active=ACTIVE,baseline='source.pages',original_unchanged=True,
                work_sha256=before['sha256'],open_only='Work.pages')


def profile(d):
    model=semantics(d)
    info=structural(d,model=model)
    kinds=Counter(x['kind'] for x in model['objects'].values())
    counts=dict(stories=len(model['stories']),sections=len(model['sections']),
                comments=len(d.of_kind(3056)),placeholders=len(d.of_kind(2031)),
                replies=sum(bool(c['parents']) for c in model['comments'].values()),
                anchors=len(model['review']),revisions=len(d.of_kind(2060)),
                bookmarks=len(d.of_kind(2035)),jumps=len(d.of_kind(2039)),
                dates=len(d.of_kind(2034)),merges=len(d.of_kind(2036)),
                notes=len(d.of_kind(2008)),urls=len(d.of_kind(2032)),
                phonetic_guides=len(d.of_kind(2042)),masters=len(model['masters']),
                formulas=sum(o.get('table',{}).get('formula_cells',0) for o in model['objects'].values()),
                **kinds)
    data=Counter(sha256(d.read(name)).hexdigest() for name in d.source if name.startswith('Data/'))
    return model,counts,data,info


def record_delta(a,b):
    report={}
    changed={}
    for i in sorted(set(a.objects)|set(b.objects)):
        left=a.objects.get(i)
        right=b.objects.get(i)
        if left and right and left.encode()==right.encode():continue
        state='added' if not left else 'removed' if not right else 'changed'
        source=b if not left else a
        owner=source.location[i]
        area=('view' if 'ViewState' in owner else 'document' if owner==source.location[1] else
              'metadata' if owner==source.location[2] else 'styles' if owner==source.location.get(source.body(1).rid(2))
              else 'data_model')
        kind=(left or right).kind
        section=report.setdefault(area,{})
        bucket=section.setdefault(state,{})
        bucket[kind]=bucket.get(kind,0)+1
        if len(changed)<150 and area!='view':
            row=dict(state=state,kind=kind,area=area)
            if left and right:
                row['payload_count']=[len(left.payloads),len(right.payloads)]
                if left.kind!=right.kind:row['new_kind']=right.kind
                try:
                    m,n=left.body,right.body
                    row['changed_fields']=[k for k in sorted({f.n for f in m.fields+n.fields})
                                           if m.all(k)!=n.all(k)]
                except (FormatError,TypeError):
                    row['opaque_primary']=True
                row['descriptor_changed']=bytes(left.header)!=bytes(right.header)
            changed[i]=row
    return report,changed


def diff_count(a,b):
    return {k:[a.get(k,0),b.get(k,0)] for k in sorted(a.keys()|b.keys()) if a.get(k,0)!=b.get(k,0)}


def validate_expectations(before,after,counts,plan):
    """Each marker is checked at a specific storage ID. Never print its value."""
    problems=[]
    expected=plan.get('counts',{})
    require(isinstance(expected,dict),'expected counts must be an object')
    for k,v in expected.items():
        if counts.get(k,0)!=num(v,0,2**31-1,integer=True):problems.append('count '+str(k))
    for i,row in enumerate(plan.get('text',[])):
        fields(row,{'storage','before','after'},{'storage','after'})
        sid=row['storage']
        if sid=='body':sid=after['document']['body_id']
        num(sid,1,2**63-1,integer=True)
        for part,model in [('before',before),('after',after)]:
            if part not in row:continue
            value=row[part]
            require(isinstance(value,str) and len(value)<2_000_000,'invalid expected story')
            if model['stories'].get(sid,{}).get('text')!=value:
                problems.append(f'whole story mismatch at expectation {i+1} ({part})')
    return problems


def audit(source,folder,expect=None):
    """After closing the work copy, compare against the verified, untouched baseline."""
    plan=fields(expect if expect is not None else {},
                {'counts','text','allow_paths','allow_removed_types','allow_removed_media','require_change','reviewed_work_sha256'})
    folder=Path(folder)
    snapshot(source,folder,verify=True)
    baseline,work=folder/'source.pages',folder/ACTIVE
    initial=fingerprint(baseline)
    current=fingerprint(work)
    require(not work.samefile(baseline) and not work.samefile(source),'the work copy must be independent')
    with Document(baseline) as a,Document(work) as b:
        left,c1,d1,s1=profile(a)
        right,c2,d2,s2=profile(b)
        records,detail=record_delta(a,b)
        raw=raw_diff(a,b)
        other_losses={k:v for k,v in raw['changes']['members'].items()
                      if v['group']=='other' and v['before'] is not None}
        changed_nonview=sum(row['group']!='view' and row['action']!='added'
                            for row in raw['changes']['objects'].values())
        differences_found=differences(left,right,limit=501)
        missing=d1-d2
        allow_media=plan.get('allow_removed_media',[])
        allow_paths=plan.get('allow_paths',[])
        allow_types=plan.get('allow_removed_types',[])
        require(all(isinstance(x,list) for x in (allow_media,allow_paths,allow_types,plan.get('text',[]))),
                'use lists for audit expectations')
        require(all(isinstance(x,str) and x.startswith('document_model.') for x in allow_paths),
                'declare exact model paths, without wildcards')
        for i in allow_types:num(i,1,2**31-1,integer=True)
        require(all(isinstance(h,str) and len(h)==64 for h in allow_media),'use asset SHA-256 values')
        failures=validate_expectations(left,right,c2,plan)
        if flag(plan.get('require_change',False)) and not differences_found:
            failures.append('expected a visible model change')
        if len(differences_found)>500:failures.append('model difference limit exceeded')
        unknown_paths=sorted(set(differences_found)-set(allow_paths))
        unexpected_media=missing-Counter(allow_media)
        removed=set()
        for area,group in records.items():
            if area!='view':removed.update(group.get('removed',{}))
        unexpected_types=sorted(removed-set(allow_types))
        if unknown_paths:failures.append('model differences require review')
        reviewed=plan.get('reviewed_work_sha256')
        if reviewed is not None and reviewed!=current['sha256']:
            failures.append('candidate changed since raw review')
        if (changed_nonview or other_losses) and not reviewed:
            failures.append('review raw record and member deltas, then bind the reviewed work digest')
        if other_losses:failures.append('unmanaged package member changed or disappeared')
        if unexpected_media:failures.append('removed or replaced resources require review')
        if unexpected_types:failures.append('removed record types require review')
        if Counter(s2['warnings'])-Counter(s1['warnings']):failures.append('new structural warnings')
        if before_changed(initial,fingerprint(baseline),current,fingerprint(work)):
            raise ValueError('file changed during audit')
        snapshot(source,folder,verify=True)
    return dict(ok=not failures,failures=failures,original_unchanged=True,baseline_unchanged=True,
                same_bytes=initial==current,work_sha256=current['sha256'],
                original_sha256=initial['sha256'],counts_before=c1,counts_after=c2,
                changed_counts=diff_count(c1,c2),raw_summary=raw['summary'],unmanaged_losses=other_losses,
                nonview_changed_or_removed=changed_nonview,model_differences=differences_found[:500],
                unexpected_paths=unknown_paths[:500],records=records,nonview_detail_first_150=detail,
                unapproved_removal_types=unexpected_types,removed_data=dict(missing),
                added_data=dict(d2-d1),unapproved_data_losses=dict(unexpected_media),
                warnings_before=s1['warnings'],warnings_after=s2['warnings'],
                coverage='Declared model and loss checks only. Inspect raw deltas, document and PDF separately.')


def before_changed(initial,baseline,work,observed):
    return initial!=baseline or work!=observed

