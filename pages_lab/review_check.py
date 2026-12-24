# SPDX-License-Identifier: MPL-2.0
"""Verify a narrowly declared native review action on a closed work copy.

An independent model check, in addition to stage/audit and raw inventory.
It never accepts, rejects or removes anything from an actual document.
"""

from .archive import Document
from .compare import semantics,differences
from .check import structural
from .util import fields,require,string,enum,num,flag
from .text import units,utf16slice

ACTIONS=('reply','edit_comment','remove_reply','remove_thread','accept','reject')


def lines(m):
    """Compare comments by native stable identities across numeric renumbering."""
    comments=m.pop('comments')
    roots={}
    messages={}
    others=[]
    def token(i):
        v=comments[i]['thread_token']
        require(v and comments[i]['time_utc'] and comments[i]['author_id']
                and not comments[i].get('other_fields'),'unrecognized annotation metadata')
        return v
    for row in m['review']:
        if row['table'] not in (23,25):
            others.append(row)
            continue
        key=row.get('anchor_token')
        cid=row.get('comment_id')
        require(key and key not in roots and cid in comments and
                comments[cid]['owners']==[{'id':row['ref'],'type':2013}] and not comments[cid]['parents'],
                'unmapped, shared or multiply anchored thread')
        roots[key]=dict(start=row['start'],end=row['end'],storage=row['storage_id'],
                        text=row['text'],root=token(cid))
    m['review']=others
    for st in m['stories'].values():st['runs'].pop('highlight',None)
    for i,c in comments.items():
        k=token(i)
        require(k not in messages and len(c['parents'])<=1 and
                ((c['parents'] and not c['owners']) or (not c['parents'] and len(c['owners'])==1)),
                'cannot audit detached or multiply owned conversation')
        messages[k]=dict(text=c['text'],author=c['author_id'],time=c['time_utc'],
                         children=[token(v) for v in c['replies']])
    pending=[v['root'] for v in roots.values()]
    seen=set()
    while pending:
        t=pending.pop()
        require(t not in seen,'reused or cyclic reply')
        pending+=messages[t]['children']
        seen.add(t)
    require(seen==messages.keys(),'unanchored or nontext comments require manual inspection')
    return roots,messages


def thread(before,after,plan):
    action=plan['action']
    keys={'action','comment','old'}|({'new'} if action in ('edit_comment','reply') else set())
    fields(plan,keys,keys)
    i=num(plan['comment'],1,2**63-1,integer=True)
    verify=before['comments'].get(i)
    require(verify and verify['text']==string(plan['old'],allow_empty=True,multiline=True),
            'exact original comment required')
    key=verify['thread_token']
    roots,left=lines(before)
    next_roots,right=lines(after)
    changed=left[key]
    if action=='edit_comment':
        changed['text']=string(plan['new'],multiline=True)
        require(changed['text']!=plan['old'],'unchanged comment')
    if action=='reply':
        require(not verify['parents'],'select the root for a reply')
        more=set(right)-set(left)
        require(len(more)==1,'expected precisely one new reply')
        child,=more
        message=right[child]
        require(message['text']==string(plan['new'],multiline=True) and not message['children'],
                'unexpected reply content')
        changed['children'].append(child)
        left[child]=message
    if action=='remove_reply':
        require(verify['parents'] and not changed['children'],'expected a single leaf reply')
        del left[key]
        for v in left.values():
            if key in v['children']:v['children'].remove(key)
    if action=='remove_thread':
        require(not verify['parents'],'select a complete root conversation')
        removed=[key]
        while removed:removed.extend(left.pop(removed.pop())['children'])
        roots={k:v for k,v in roots.items() if v['root']!=key}
    require(roots==next_roots,'anchor or surrounding content changed')
    require(left==right,'a comment, author, timestamp or reply order differs')
    return dict(remaining_threads=len(roots),remaining_messages=len(right))


def resolve(before,after,plan):
    """Expect all pending plain text changes, explicitly enumerated by source IDs."""
    keys={'action','changes'}
    fields(plan,keys|{'stop_tracking'},keys)
    if flag(plan.get('stop_tracking',False)):
        require(before['document']['tracking'],'tracking was already off')
        before['document']['tracking']=False
        before['document'].pop('saved_review_view',None)
    stated=plan['changes']
    require(isinstance(stated,list) and stated,'list each pending change by ID')
    for value in stated:num(value,1,2**63-1,integer=True)
    changes=[v for v in before['review'] if v['action'] in ('insertion','deletion')]
    require(all('change_code' in v and v.get('change_token') for v in changes)
            and sorted(stated)==sorted(v['ref'] for v in changes)
            and len(set(stated))==len(stated),'expected the exact set of native text revisions')
    remove='deletion' if plan['action']=='accept' else 'insertion'
    reading='current_text' if remove=='deletion' else 'original_text'
    before['review']=[v for v in before['review'] if v not in changes]
    for sid in {r['storage_id'] for r in changes}:
        st=before['stories'][sid]
        order=sorted([r for r in changes if r['storage_id']==sid],key=lambda r:r['start'])
        pos=0
        patches=[]
        for row in order:
            start,end=row['start'],row['end']
            require(pos<=start<end and not set(row['text'])&set('\n\x04\x05\x0c\x0e\ufffc\u2028\u2029'),
                    'overlapping, structural or attachment changes require manual inspection')
            pos=end
            if row['action']==remove:patches.append((start,end))
        def shift(offset):
            require(not any(left<offset<right for left,right in patches),
                    'review intersects another formatting boundary')
            return offset-sum(right-left for left,right in patches if right<=offset)
        st['text']=st[reading]
        st['utf16_units']=units(st['text'])
        for k in ('current_text','original_text'):st.pop(k,None)
        for k in ('insertion','deletion'):st['runs'].pop(k,None)
        for rows in st['runs'].values():
            for r in rows:r['offset']=shift(r['offset'])
        for row in before['review']:
            if row['storage_id']==sid:
                row['start']=shift(row['start'])
                row['end']=shift(row['end'])
                require(utf16slice(st['text'],row['start'],row['end'])==row['text'],
                        'the change overlaps an unrelated annotation')
        if sid==before['document']['body_id']:
            for section in before['sections']:section['offset']=shift(section['offset'])
            for item in before['objects'].values():
                for anchor in item['anchors']:
                    if anchor.get('storage_id')==sid:anchor['offset']=shift(anchor['offset'])
    return dict(resolved=len(changes),remaining_annotations=len(before['review']))


def check_review(source,destination,plan):
    fields(plan,{'action','changes','comment','old','new','stop_tracking'},{'action'})
    action=enum(plan['action'],ACTIONS)
    with Document(source) as a,Document(destination) as b:
        one,two=semantics(a),semantics(b)
        structural(a,model=one)
        structural(b,model=two)
        require(not one['history'] and not two['history'],'operation history requires manual review')
        for r in a.of_kind(212):
            if r.oid in b.objects:
                require(r.encode()==b.objects[r.oid].encode(),'existing reviewer attributes changed')
        if action in ('accept','reject'):
            require(len(a.of_kind(2060))==len(plan.get('changes',[])) and not b.of_kind(2060),
                    'expect an independently resolved copy with all listed changes addressed')
            report=resolve(one,two,plan)
        else:report=thread(one,two,plan)
        diff=differences(one,two)
        return dict(ok=not diff,action=action,differences=diff,
                    checked=list(one),**report)

