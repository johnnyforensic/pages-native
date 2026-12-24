# SPDX-License-Identifier: MPL-2.0
"""Native chart-wide text settings and the 29 distinct paragraph style roles.

The initial group links its first role twice. Selecting a preset explicitly
can restore 30 distinct roles. Preserve either sharing pattern. Never rewrite the document's named chart-0 paragraph styles.
"""
from .drawing import FONTS
from .graph import source_records
from .util import fields,require,enum,num
from .wire import Message,field,ref,scalar

FACES={face:(j&1,(j&2)>>1) for faces in FONTS.values() for j,face in enumerate(faces)}
FACES.update({'AvenirNext-DemiBold':(1,0),'AvenirNext-DemiBoldItalic':(1,1)})


def points(value):
    return round(scalar(value),4)


def size_key(value):
    return format(points(value),'g')


def body(parent,sheet,base,face,size):
    props=Message()
    for n,v in enumerate(FACES[enum(face,FACES)],1):
        if base.get(n,0)!=v:props=props.put(n,v)
    if size!=points(base.get(3)):props=props.put(3,num(size,5,96),5)
    if face!=base.string(5):props=props.put(5,face)
    if not props.fields:return None
    origin=field(3,ref(parent))+field(4,1)+field(5,ref(sheet))
    return Message(field(1,origin)+field(10,len(props.fields))+field(11,props)+field(12,b''))


class Text:
    def __init__(self,getter,q,strict=False,preset=1):
        ids=q.refs(20)
        require(len(ids)==30 and (len(set(ids))==30 or (ids[0]==ids[27] and len(set(ids))==29)),
                'unexpected plot text role sequence')
        self.roles={}
        self.sizes={}
        faces=set()
        for index,oid in enumerate(ids):
            if oid in self.roles:continue
            r=getter(oid)
            require(r and r.kind==2022,'missing chart text record')
            m=r.body
            ancestor=m.sub(1).rid(3) or oid
            root=getter(ancestor)
            require(root and root.kind==2022 and not root.body.sub(1).rid(3),
                    'unexpected text inheritance')
            sheet=root.body.sub(1).rid(5)
            base=root.body.sub(11)
            local=m.sub(11)
            key=size_key(base.get(3))
            size=points(local.get(3,base.get(3)))
            if key in self.sizes and self.sizes[key]!=size:self.sizes[key]=None
            else:self.sizes[key]=size
            face=local.string(5,base.string(5))
            faces.add(face)
            if strict:
                require(root.body.sub(1).string(2)==f'chart-{preset-1}-paragraphStyle_{index}' and
                        base.string(5)=='HelveticaNeue' and not base.get(1) and not base.get(2)
                        and sheet and len(r.payloads)==1,'different plot text family')
                if oid!=ancestor:
                    standard=body(ancestor,sheet,base,face,size)
                    require(standard and m.raw==standard.raw and r.infos[0].packed(5)==[ancestor]
                            and not r.infos[0].packed(6),'edit custom chart typography with Pages')
            self.roles[oid]=(ancestor,sheet,base,key)
        self.face=next(iter(faces)) if len(faces)==1 else 'mixed'
        self.changed=False

    def describe(self):
        return dict(face=self.face,sizes=dict(self.sizes))

    def update(self,options):
        fields(options,{'face','sizes'})
        require(options and self.face in FACES and None not in self.sizes.values(),
                'select chart text with consistent sizes and faces')
        if 'face' in options:self.face=enum(options['face'],FACES)
        if 'sizes' in options:
            require(fields(options['sizes'],self.sizes),'specify one or more original size groups')
            for key,value in options['sizes'].items():
                require(num(value,5,96)==round(value,1),'supply point sizes in tenths')
                self.sizes[key]=value
        self.changed=True

    def save(self,tx,q):
        if not self.changed:return q
        proto=source_records('707-chart-font-larger.pages')[1733280]
        remap={}
        for old,(parent,sheet,base,key) in self.roles.items():
            require(sheet==tx.sheet,'unknown plot text owner')
            value=body(parent,sheet,base,self.face,self.sizes[key])
            if value is None:new=parent
            elif value.raw==tx.current(old).body.raw:new=old
            else:new=tx.add_style(2022,value,[parent],proto=proto,parent=parent)
            remap[old]=new
        return q.replace(20,[ref(remap[i]) for i in q.refs(20)])

