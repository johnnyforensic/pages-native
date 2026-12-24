# SPDX-License-Identifier: MPL-2.0
"""Native bookmarked text, internal destinations, dates and mail merge tags."""
from __future__ import annotations
from datetime import date, datetime, timezone
import calendar

from .graph import fresh_uuid, source_records
from .util import fields, enum, require, string
from .wire import field, scalar
from .text import runs_for, utf16slice, plain, units

DONOR='88-recipient-all.pages'
TAGS={'first_name':(1733027,'First Name'), 'last_name':(1733170,'Last Name'),
      'full_name':(1733171,'Full Name'), 'job_title':(1733172,'Job Title'),
      'company':(1733173,'Company'), 'home_email':(1733174,'Home Email'),
      'mobile_phone':(1733337,'Mobile Phone'), 'home_address':(1733338,'Home Address'),
      'work_address':(1733339,'Work Address')}
ATTR={2034:(1,),2035:(1,),2036:(1,1),2039:(1,1),2042:(1,)}
EPOCH=978307200
MONTHS='January February March April May June July August September October November December'.split()
DAYS='Monday Tuesday Wednesday Thursday Friday Saturday Sunday'.split()


def date_value(iso):
    day=date.fromisoformat(string(iso,limit=10))
    require(iso==day.isoformat() and 1900<=day.year<=2199,'supply an ISO date from 1900 to 2199')
    at=calendar.timegm((day.year,day.month,day.day,12,0,0))-EPOCH
    value=f'{DAYS[day.weekday()]}, {MONTHS[day.month-1]} {day.day}, {day.year}'
    return value,at


def tag_key(m):
    return tuple(m.string(i) for i in (2,3,4))


EXTRA_TAGS={
    ('emailAddresses',None,'_$!<Work>!$_'):'work_email',
    ('phoneNumbers',None,'_$!<Work>!$_'):'work_phone',
    ('phoneNumbers',None,'_$!<Home>!$_'):'home_phone',
    ('phoneNumbers',None,'_$!<HomeFAX>!$_'):'home_fax',
    ('phoneNumbers',None,'_$!<WorkFAX>!$_'):'work_fax',
    ('urlAddresses',None,'_$!<HomePage>!$_'):'home_page',
    ('urlAddresses',None,'_$!<Work>!$_'):'work_url',
    ('postalAddresses','TPMailMerge_PostalAddressSingleLinePseudoKey','_$!<Home>!$_'):'home_address_single_line',
    ('postalAddresses','TPMailMerge_PostalAddressSingleLinePseudoKey','_$!<Work>!$_'):'work_address_single_line',
    ('birthday',None,None):'birthday'}


def recipient(tx,key):
    """Matched synthetic recipient fields, each with two independent new identities."""
    code,text=TAGS[enum(key,TAGS)]
    proto=source_records(DONOR)[code]
    obj=proto.body.within((1,1),lambda m:m.put(1,fresh_uuid())).put(8,fresh_uuid())
    return tx.add(2036,obj,proto=proto),text


def describe(r):
    m=r.body
    kind=r.kind
    result={}
    if kind==2042:
        result.update(field='ruby',reading=m.string(2))
    elif kind==2035:
        result.update(field='bookmark',bookmark_id=m.sub(1).string(1))
    elif kind==2039:
        result.update(field='jump',destination=m.string(2))
    elif kind==2034:
        result.update(field='date',pattern=m.string(2),locale=m.string(3))
        value=scalar(m.sub(8).get(1))
        if value is not None and -60_000_000_000<value<200_000_000_000:
            result['timestamp_utc']=datetime.fromtimestamp(value+EPOCH,timezone.utc).isoformat()
    elif kind==2036:
        tag=tag_key(m)
        key=next((k for k,(i,_) in TAGS.items() if tag_key(source_records(DONOR)[i].body)==tag),None)
        result.update(field='merge',property=tag[0],key=key or EXTRA_TAGS.get(tag,'other'),
                      role_code=m.get(5),template_code=m.get(11))
    return result


def insert(story, spec):
    kind, = [k for k in ('bookmark','jump','date','merge','field') if k in spec]
    fields(spec,{kind,'text'} if kind in ('jump','bookmark') else {kind})
    if kind=='field':
        story.page_field(enum(spec[kind],('page','pages'))=='pages')
        return
    require(story.kind==0,'use native fields in body paragraphs')
    donor=source_records(DONOR)
    key=string(spec[kind],limit=80)
    if kind=='bookmark':
        require(key not in story.defined,'duplicate bookmark name')
        text=string(spec['text'],limit=1024)
        proto=donor[1732760]
        uid=story.targets.setdefault(key,fresh_uuid())
        story.defined.add(key)
        obj=proto.body.put(1,field(1,uid))
        oid=story.tx.add(2035,obj,proto=proto)
        story.bookmarks.append((story.pos,oid))
        story.append(text)
        return
    if kind=='jump':
        text=string(spec['text'],limit=1024)
        proto=donor[1732801]
        uid=story.targets.setdefault(key,fresh_uuid())
        obj=proto.body.put(1,field(1,field(1,fresh_uuid()))).put(2,'#'+uid)
    if kind=='date':
        proto=donor[1732847]
        text,value=date_value(key)
        obj=proto.body.put(1,field(1,fresh_uuid())).put(8,field(1,value,1))
    if kind=='merge':
        oid,text=recipient(story.tx,key)
        story.append(text,None,oid)
        return
    story.append(text,1731540 if kind=='jump' else None,story.tx.add(proto.kind,obj,proto=proto))


def normalize(tx,r,uuid4):
    """Substitute tokens while still checking which bookmark each link targets."""
    m=r.body
    path=ATTR[r.kind]
    uuid4(m.sub(*path).string(1))
    m=m.within(path,lambda v:v.put(1,'field'))
    if r.kind==2036:
        uuid4(m.string(8))
        m=m.put(8,'recipient field')
    if r.kind==2039:
        value=m.string(2)
        require(value.startswith('#'),'expected an internal destination')
        uuid4(value[1:])
        m=m.put(2,'internal')
    return r.changed(m).encode()


def check_targets(tx,d):
    added={oid for oid,r in tx.by_id.items() if r.kind==2036}
    if added:
        def identities(m):return m.sub(1,1).string(1),m.string(8)
        reserved={v for r in tx.d.of_kind(2036) for v in identities(r.body) if v}
        fresh=[v for oid in added for v in identities(d.body(oid,2036))]
        require(len(set(fresh))==len(fresh) and not reserved.intersection(fresh),
                'each recipient field requires independent identifiers')
    known={}
    actual={}
    if not any(r.kind in (2035,2039) for r in tx.by_id.values()):return
    existing={r.oid:r for r in tx.d.of_kind(2035) if r.oid not in tx.consumed}
    for oid,r in {**existing,**tx.by_id}.items():
        if r.kind!=2035:continue
        original='#'+r.body.sub(1).string(1)
        observed='#'+d.body(oid,2035).sub(1).string(1)
        require(original not in known and observed not in actual,'duplicate bookmark identifier')
        known[original]=actual[observed]=oid
    for oid,r in tx.by_id.items():
        if r.kind==2039:
            require(r.body.string(2) in known and
                    known[r.body.string(2)]==actual.get(d.body(oid,2039).string(2)),
                    'internal link target differs')


def change(editor,op):
    from .edit import change_text
    from .util import num
    keys={'op','storage','at','from','to'}
    fields(op,keys,keys)
    sid,m=editor.storage(op)
    at=num(op['at'],0,units(plain(m)),integer=True)
    pairs=runs_for(m,11)
    oid=dict(pairs).get(at)
    require(oid and sum(v==oid for r in editor.d.of_kind(2001) for _,v in runs_for(r.body,11))==1,
            'select a unique date or mail merge run by its start')
    obj=editor.tx.current(oid)
    kind=op['op']
    donor=source_records(DONOR)
    if kind=='date':
        old,_=date_value(op['from'])
        new,value=date_value(op['to'])
        require(obj.kind==2034 and obj.body.string(2)=='EEEE, MMMM d, y' and
                obj.body.string(3)=='en_US' and obj.body.get(4)==4,'change other date formats in Pages')
        require(all(obj.body.get(k)==0 for k in (5,6,7,10)),'unsupported date field flags')
        updated=obj.body.within((8,),lambda x:x.put(1,value,1))
    else:
        old_id,old=TAGS[enum(op['from'],TAGS)]
        new_id,new=TAGS[enum(op['to'],TAGS)]
        require(obj.kind==2036,'expected a mail merge field')
        require(bytes(obj.body.put(1,b'').put(8,b''))==
                bytes(donor[old_id].body.put(1,b'').put(8,b'')) and
                obj.body.sub(1).get(2)==0,'unsupported recipient field')
        updated=donor[new_id].body.put(1,obj.body.sub(1)).put(8,obj.body.get(8))
    end=next((p for p,_ in pairs if p>at),units(plain(m)))
    require(utf16slice(plain(m),at,end)==old,'unexpected field value')
    out=change_text(m,dict(old=old,new=new,at=at))
    editor.tx.update(oid,updated)
    editor.tx.update(sid,out)

