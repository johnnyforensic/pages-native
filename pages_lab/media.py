# SPDX-License-Identifier: MPL-2.0
"""Native TSD movie and sound records, validated assets and playback edits."""
from __future__ import annotations
from hashlib import sha256
from pathlib import Path
from struct import pack,unpack
from .util import fields,num,enum,string,require,pair_of
from .wire import Message,FormatError,ref,scalar
from .drawing import point
from .resources import checksum
from .snapshot import regular
from . import iso_media

REPEAT=('none','loop','back_and_forth')
OPTIONS={'start':3,'end':4,'poster':5,'volume':7,'repeat':24}

def describe(m):
    from .read import pair
    audio=m.get(9)==1
    kind='audio' if audio else 'movie'
    assets={kind:m.rid(14)}
    if m.get(15):assets['poster']=m.rid(15)
    tracks=[]
    for t in map(Message,m.sub(29).all(1)):
        tracks.append(dict(media=t.string(1),bytes=t.get(3),sample_checksum=t.string(4),
                           ticks=t.get(8),timescale=t.get(9),language=t.string(19),size=pair(t.sub(11))))
    playback={k:scalar(m.get(n)) for k,n in OPTIONS.items() if k!='repeat' and (not audio or k!='poster')}
    code=m.get(24)
    playback['repeat']=REPEAT[code] if code in range(3) else 'unknown'
    return dict(kind=kind,assets=assets,style_id=m.rid(19),source_size=pair(m.sub(21)),
                local_size=pair(m.sub(20)),tracks=tracks,playback=playback)

def eligible(obj):
    roles=[v['media'] for v in obj.get('tracks',[])]
    return ((obj['kind']=='audio' and roles==['soun'] and set(obj['assets'])=={'audio'}) or
            (obj['kind']=='movie' and roles in (['vide'],['vide','soun']) and
                set(obj['assets'])=={'movie','poster'}))

def control(audio):
    from .graph import source_records
    return (source_records('189-audio.pages')[1732754] if audio else
            source_records('179-movie.pages')[1732770])

def track_info(info):
    entries=[]
    for item in info['tracks']:
        proto=control(item['media']=='soun').body.sub(29,1)
        entries.append(proto.put(3,item['bytes']).put(4,item['sample_checksum']).put(8,item['ticks'])
                       .put(9,item['timescale']).put(11,point(item['width'],item['height'])))
    return control(False).body.sub(29).replace(1,entries)

def f32(x):
    return unpack('<f',pack('<f',x))[0]

def settings(spec,audio,length):
    fields(spec,OPTIONS.keys()-({'poster'} if audio else set()))
    stop=f32(length)
    v=dict(start=f32(num(spec.get('start',0),0,stop)),end=f32(num(spec.get('end',stop),0,stop)),
           volume=f32(num(spec.get('volume',1),0,1)),
           repeat=enum(spec.get('repeat','none'),REPEAT[:2] if audio else REPEAT))
    require(v['end']-v['start']>=.05,'use at least 50 milliseconds of playable media')
    if not audio:
        v['poster']=f32(num(spec.get('poster',0),0,stop))
        require(v['poster']<length,'poster must lie within the movie')
    return v

def apply(m,values):
    for k,v in values.items():
        m=m.put(OPTIONS[k],REPEAT.index(v) if k=='repeat' else v)
    return m

def embed(assets,data,stem,extension):
    tx=assets.tx
    digest=sha256(data).hexdigest()
    if digest not in assets.by_digest:
        from .resources import existing
        old=existing(tx,data)
        if old is not None:assets.by_digest[digest]=old
    if digest not in assets.by_digest:
        tx.next_data+=1
        aid=tx.next_data
        name=f'{stem}-{aid}.{extension}'
        row=Message().put(1,aid).put(2,checksum(data)).put(3,f'{stem}.{extension}').put(4,name).put(18,len(data))
        member='Data/'+name
        require(member not in tx.d.source and member not in tx.extra,'media filename collision')
        tx.new_data.append(bytes(row))
        tx.extra[member]=data
        assets.by_digest[digest]=aid
    return assets.by_digest[digest]

def make(drawings,spec,box=None,*,inline=None):
    audio=spec['kind']=='audio'
    required={'kind','asset'}
    args=required|{'alt','playback'}
    if inline is None:
        args|={'page','point'} if audio else {'page','box','title','caption'}
        required|={'point'} if audio else {'box'}
    else:args|={'width','title','caption','style'}
    fields(spec,args,required)
    assets=drawings.assets
    tx=drawings.tx
    key=string(spec['asset'],limit=64)
    require(key in assets.bindings,'media needs a local --asset NAME=PATH')
    tx.used_assets.add(key)
    with regular(Path(assets.bindings[key])) as f:blob=f.read(iso_media.CAP+1)
    assets.total+=len(blob)
    require(assets.total<=200*1024**2,'combined media input exceeds 200 MiB')
    values=fields(spec.get('playback',{}),OPTIONS)
    poster=None if audio else f32(num(values.get('poster',0),0,3600))
    info=iso_media.inspect(blob,poster)
    tr=info['tracks'][0]
    require(audio==(tr['media']=='soun'),'wrong primary media type')
    values=settings(values,audio,info['seconds'])
    if audio:
        require(inline is None,'audio needs a fixed point on the page')
        x,y=pair_of(spec['point'],*drawings.canvas)
        require(22<=x<=drawings.canvas[0]-22 and 22<=y<=drawings.canvas[1]-22,
                'inset the sound control by at least 22 points')
        box=x,y,0,0
        aid=embed(assets,blob,'Sound','m4a')
        data=[aid]
    else:
        w,h=tr['width'],tr['height']
        if inline is not None:
            width=num(spec.get('width',min(w,inline[0])),10,inline[0])
            box=(0,0,width,width*h/w)
            require(box[3]<=inline[1],'movie exceeds available space')
        require(abs(box[2]*h/w-box[3])<.25,'use the native movie aspect ratio')
        aid=embed(assets,blob,'Movie','mp4')
        pid=embed(assets,info['poster'],'posterImage','png')
        data=[aid,pid]
    oid=tx.alloc()
    proto=control(audio)
    m=proto.body
    base,refs=drawings.base(m.sub(1),oid,box,spec,inline is not None)
    m=m.put(1,base).put(14,ref(aid)).put(29,track_info(info))
    if not audio:
        m=m.put(15,ref(pid)).put(20,point(*box[2:])).put(21,point(w,h))
    style=m.rid(19)
    require(tx.current(style) and tx.current(style).body.sub(1).string(2)=='movie-0-movieStyle',
            'no compatible movie style in the seed')
    return tx.add(3007,apply(m,values),refs+[style],proto=proto,oid=oid,data=data)

def update_data(editor,oid,aid,blob,extension):
    row=editor.model['media'][aid]
    name=row['member']
    require(row['available'] and row['owners']==[oid] and aid not in editor.touched_assets
            and name.lower().endswith('.'+extension) and sum(x['member']==name for x in editor.model['media'].values())==1,
            'shared or unsupported media resource')
    tx=editor.tx
    original=tx.d.read(name)
    rows=[]
    for raw in tx.meta.all(4):
        m=Message(raw)
        if m.get(1)==aid:
            require(m.get(2)==checksum(original) and m.get(18)==len(original)
                    and {x.n for x in m.fields}=={1,2,3,4,18},'unknown media resource descriptor')
            raw=bytes(m.put(2,checksum(blob)).put(18,len(blob)))
        rows.append(raw)
    tx.meta=tx.meta.replace(4,rows)
    tx.extra[name]=blob
    editor.touched_assets.add(aid)

def change(editor,op):
    from .object_edit import recent
    swap=op['op']=='clip'
    keys={'op','object','sha256','asset'} if swap else {'op','object','from','to'}
    fields(op,keys,keys)
    tx=editor.tx
    recent(tx)
    oid=op['object']
    obj=editor.drawable(oid,('movie','audio'))
    r=tx.current(oid)
    m=r.body
    require(len(r.payloads)==1 and eligible(obj) and {k.n for k in m.fields}=={k.n for k in control(obj['kind']=='audio').body.fields},
            'unsupported movie descriptor')
    if swap:return replace(editor,oid,m,obj,op)
    before=fields(op['from'],OPTIONS)
    after=fields(op['to'],OPTIONS)
    state=describe(m)['playback']
    require(before and before.keys()==after.keys() and before.keys()<=state.keys(),
            'supply the same supported playback properties before and after')
    for k,v in before.items():
        require((v if k=='repeat' else f32(num(v,0,3600)))==state[k],'playback precondition failed')
    audio=obj['kind']=='audio'
    row=editor.model['media'][obj['assets'][obj['kind']]]
    require(row['available'],'movie or sound is unavailable')
    poster=f32(num(after['poster'],0,3600)) if 'poster' in after else None
    current=tx.extra.get(row['member']) or tx.d.read(row['member'])
    info=iso_media.inspect(current,poster)
    require(bytes(track_info(info))==m.get(29),'embedded media does not match its native track descriptor')
    updated=settings({**state,**after},audio,info['seconds'])
    require(updated!=state,'no change to playback settings')
    if poster is not None and poster!=state['poster']:
        update_data(editor,oid,obj['assets']['poster'],info['poster'],'png')
    tx.update(oid,apply(m,{k:updated[k] for k in after}))


def replace(editor,oid,m,obj,op):
    tx=editor.tx
    audio=obj['kind']=='audio'
    aid=obj['assets'][obj['kind']]
    row=editor.model['media'][aid]
    require(row['available'] and row['sha256']==op['sha256'],'media unavailable or changed')
    name=string(op['asset'],limit=64)
    require(name in editor.assets,'clip replacement needs a matching --asset')
    with regular(Path(editor.assets[name])) as f:blob=f.read(iso_media.CAP+1)
    require(sha256(blob).hexdigest()!=row['sha256'],'identical clip')
    prior=iso_media.inspect(tx.d.read(row['member']))
    require(bytes(track_info(prior))==m.get(29),'original track metadata mismatch')
    values=describe(m)['playback']
    updated=iso_media.inspect(blob,values.get('poster'))
    def signature(info):
        return (f32(info['seconds']),[{k:v for k,v in r.items() if k not in ('bytes','sample_checksum')}
                                      for r in info['tracks']])
    require(signature(prior)==signature(updated),'use the same track layout, timing and dimensions')
    settings(values,audio,updated['seconds'])
    update_data(editor,oid,aid,blob,'m4a' if audio else 'mp4')
    if not audio:update_data(editor,oid,obj['assets']['poster'],updated['poster'],'png')
    tx.used_assets.add(name)
    tx.update(oid,m.put(29,track_info(updated)))

