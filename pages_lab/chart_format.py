# SPDX-License-Identifier: MPL-2.0
"""Verified plot, axis, reference-line and series formatting for native Pages charts.

Styles live in DocumentStylesheet and stay immutable. Instance settings belong
to ObjectContainer. The row and column IDs in the chart grid never change here.
"""
from __future__ import annotations

from . import chart_series,chart_polar,chart_text,chart_axis,chart_theme,chart_scene,chart_radar
from .cell_styles import _paint,_describe_fill,_rgb,_describe_rgb
from .graph import record,source_records,native_uuid
from .paragraphs import pattern_name,stroke
from .util import enum,fields,flag,num,require,string
from .wire import Message,field,ref,scalar,FormatError

REFERENCES={'minimum':1,'maximum':2,'average':3,'median':4,'custom':5}
STROKES=('solid','short','medium','long','dot')
PLOT={'title','show_title','legend','border','background','text'}
SPACING={'corner_radius','outside_corners','column_gap','group_gap'}
CARTESIAN={'value_axis','category_axis','references'}
SERIES={'series'}
FORMATS={'radar':chart_radar.OPTIONS,
         '3d-column':chart_scene.OPTIONS,
         'column':PLOT|SPACING|CARTESIAN|SERIES,
         'line':PLOT|CARTESIAN|SERIES|{'shadow'},
         'pie':(PLOT-{'border'})|chart_polar.PLOT|{'preset','color_set'},
         'donut':(PLOT-{'border'})|chart_polar.DONUT}
REFS=(9,11,12,10,13,14,15,16,17)
EXTRAS={5022:1,5026:1,5028:2,5029:3,5031:0}


def ordered(m):
    return Message(b''.join(f.raw for f in sorted(m.fields,key=lambda x:x.n)))


def assert_unique(m):
    require(len({x.n for x in m.fields})==len(m.fields),'repeated or ambiguous chart property')


def override_map(q,k):
    block=q.sub(k)
    result={}
    for row in map(Message,block.all(2)):
        ix,oid=row.get(1),row.rid(2)
        require(type(ix) is int and ix not in result and oid and
                row.raw==field(1,ix)+field(2,ref(oid)),'unknown series override')
        result[ix]=oid
    require(block.raw==overrides(result).raw,'unrecognized series map')
    return result


def overrides(pairs):
    return Message(field(1,len(pairs))+b''.join(field(2,field(1,index)+field(2,ref(oid)))
                                                   for index,oid in sorted(pairs.items())))


def references(q):
    b=q.sub(10005)
    if not b.get(1):
        require(b.rid(3) and b.raw==field(3,ref(b.rid(3))),'unknown reference-line descriptor')
        return []
    entries=list(map(Message,b.sub(1).all(2)))
    require(entries and b.raw==line_group(b.rid(3),entries).raw and
            all(e.raw==field(1,ref(e.rid(1)))+field(2,e.get(2)) for e in entries),
            'unrecognized value-axis reference lines')
    return entries


def line_group(style,rows):
    result=Message()
    if rows:
        block=field(1,field(1,2)+field(2,0))+b''.join(field(2,item) for item in rows)
        result=result.put(1,block)
    return result.put(3,ref(style))


def normalize_keys(q,new):
    """Only clear the *new* UUIDs for exact replay. Retain all source UUIDs."""
    from .compare import pair_uuid
    rows=references(q)
    seen=set()
    known=set()
    result=[]
    for v in rows:
        key=pair_uuid(v.sub(2))
        require(key not in seen,'duplicate reference-line key')
        seen.add(key)
        if v.rid(1) in new:
            known.add(v.rid(1))
            v=v.put(2,b'')
        result.append(v)
    require(known==new,'reference-line owners differ')
    return q.put(10005,line_group(q.sub(10005).rid(3),result))


def role_ids(q):
    ids=[i for k in REFS for i in q.refs(k)]
    for k in (18,19):ids.extend(override_map(q,k).values())
    return ids+q.refs(20)+[row.rid(1) for row in references(q)]+[q.sub(10005).rid(3)]


def properties(body):
    return body.sub(10000)


def shape(kind,head,values):
    return Message(field(1,head)+field(10000,values)+
                   b''.join(field(10001+j,1) for j in range(EXTRAS[kind])))


class Props:
    """Resolve an explicit zero or empty submessage before looking at the parent."""
    def __init__(self,current,base=None):
        self.current=current
        self.base=base if base is not None else Message()
        self.initial=current.raw
        assert_unique(current)
        assert_unique(self.base)

    def get(self,k,default=None):
        return self.current.get(k,self.base.get(k,default))

    def sub(self,k):
        return Message(self.get(k,b''))

    def text(self,k,default=''):
        return self.get(k,default.encode()).decode('utf8')

    def set(self,k,v,wire=None):
        if v is not None:
            new=Message(field(k,v,wire)).fields[0]
            previous=[x for x in (*self.current.fields,*self.base.fields) if x.n==k]
            require(all(x.wire==new.wire for x in previous),'unexpected chart property encoding')
        if v is None or self.base.get(k)==new.value:
            self.current=self.current.replace(k,[])
        else:self.current=ordered(self.current.put(k,v,wire))

    @property
    def changed(self):
        return self.initial!=self.current.raw


class Style(Props):
    def __init__(self,getter,oid,kind,expected=None,*,root=None):
        self.oid=oid
        self.kind=kind
        child=getter(oid)
        require(child and child.kind==kind and len(child.payloads)==1,'missing or unfamiliar chart style')
        parent=child.body.sub(1).rid(3)
        self.parent=parent or oid
        self.template=getter(self.parent)
        require(self.template and self.template.kind==kind and not self.template.body.sub(1).rid(3),
                'use a chart with a single style ancestor')
        if expected is not None:
            require(self.template.body.sub(1).string(2)==expected,'different chart family')
        if root is not None:require(root==self.parent,'series override belongs to a different palette')
        self.sheet=self.template.body.sub(1).rid(5)
        if parent:
            local=properties(child.body)
            require(self.build(local).raw==child.body.raw and child.infos[0].packed(5)==[parent]
                    and not child.infos[0].packed(6),'unknown local style dependencies')
        else:local=Message()
        super().__init__(local,properties(self.template.body))

    def build(self,local):
        head=field(3,ref(self.parent))+field(4,1)+field(5,ref(self.sheet))
        return shape(self.kind,head,local)

    def save(self,tx):
        if not self.changed:return self.oid
        require(self.sheet==tx.sheet,'wrong chart stylesheet')
        if not self.current.fields:return self.parent
        return tx.add_style(self.kind,self.build(self.current),[self.parent],
                            proto=self.template,parent=self.parent)


class Settings(Props):
    def __init__(self,getter,oid,kind):
        self.oid=oid
        self.kind=kind
        if not oid:
            require(kind in (5029,5031),'missing instance settings')
            super().__init__(Message())
            return
        self.obj=getter(oid)
        require(self.obj and self.obj.kind==kind and len(self.obj.payloads)==1 and
                not self.obj.infos[0].packed(5) and not self.obj.infos[0].packed(6),
                'unrecognized plot settings or attached resources')
        super().__init__(properties(self.obj.body))

    def save(self,plan):
        tx=plan.tx
        if not self.changed:return self.oid
        if self.oid:
            m=self.obj.body.put(10000,self.current)
            if self.oid in tx.d.objects:
                require(tx.d.location[self.oid]==tx.d.location[61] and
                        tx.d.body(61).refs(2).count(self.oid)==1 and
                        [r.oid for r in tx.d.objects.values() if any(self.oid in x.packed(5) for x in r.infos)]
                        ==[plan.oid],'do not change shared chart instance settings')
                return tx.update(self.oid,m)
            require(tx.created and self.oid in tx.by_id and tx.chart_links.count(self.oid)==1,
                    'unexpected new chart settings')
            entries=tx.new[tx.added_components[61]]
            i=entries.index(self.obj)
            entries[i]=tx.by_id[self.oid]=record(self.obj,m)
            return self.oid
        name={5029:'657-series-number.pages',5031:'642-ref-average.pages'}[self.kind]
        proto=next(r for r in source_records(name).values() if r.kind==self.kind)
        new=tx.add(self.kind,shape(self.kind,b'',self.current),component=61,proto=proto)
        plan.added.append(new)
        return new


def describe_stroke(m,visible):
    name=pattern_name(m)
    result=dict(visible=bool(visible),width=scalar(m.get(2)),color=_describe_rgb(m.sub(1)),
                pattern='solid' if name=='square' else name)
    return result


def stroke_data(spec):
    pattern=enum(spec['pattern'],STROKES)
    k='square' if pattern=='solid' else pattern
    return stroke(k,'#000000',spec['width']).put(1,_rgb(spec['color'])).put(4,0)


def paint_line(style,visible,k,options):
    fields(options,{'visible','color','width','pattern'})
    require(options,'supply at least one stroke property')
    if 'visible' in options:style.set(visible,int(flag(options['visible'])))
    if set(options)-{'visible'}:
        current=style.sub(k)
        old=describe_stroke(current,style.get(visible))
        require(current.raw==stroke_data(old).raw,'unrecognized native line drawing')
        style.set(k,stroke_data({**old,**options}))


def line_description(instance):
    t=instance.get(1)
    result=dict(type=chart_series.name(REFERENCES,t),name=instance.text(5),
                show_name=bool(instance.get(3)),show_value=bool(instance.get(4)))
    if t==5:result['value']=scalar(instance.sub(6).get(1))
    return result


def line_props(instance,v):
    keys={'type','name','show_name','show_value','value'}
    fields(v,keys,{'type'})
    kind=enum(v['type'],REFERENCES)
    require(('value' in v)==(kind=='custom'),'only custom lines take a fixed value')
    if instance.oid:
        require(instance.get(1)==REFERENCES[kind] and instance.get(2)==1,
                'edit an existing reference line without changing its type')
        require(instance.current.raw==line_bytes(line_description(instance)),
                'unrecognized reference line')
    if 'value' in v:num(v['value'],-1e12,1e12)
    instance.current=Message(line_bytes(v))


def line_bytes(v):
    custom=v['type']=='custom'
    label=string(v.get('name','Custom' if custom else v['type'].title()),limit=128)
    return (field(1,REFERENCES[v['type']])+field(2,1)+field(3,int(flag(v.get('show_name',True))))+
            field(4,int(flag(v.get('show_value',custom))))+field(5,label)+
            (field(6,field(1,v['value'],1)) if custom else b''))


def percent(x):
    return round(scalar(x)*100,5)


def describe_plot(style,settings):
    return dict(show_title=bool(settings.get(21)),title=settings.text(23),legend=bool(settings.get(20)),
                border=describe_stroke(style.sub(12),style.get(18)),
                background=_describe_fill(style.sub(14)),
                corner_radius=percent(style.get(122,0)),outside_corners=bool(style.get(123,0)),
                column_gap=scalar(style.get(16)),group_gap=scalar(style.get(17)))


def update_plot(style,settings,props):
    if 'title' in props:settings.set(23,string(props['title'],limit=128))
    if 'show_title' in props:settings.set(21,int(flag(props['show_title'])))
    if 'legend' in props:settings.set(20,int(flag(props['legend'])))
    if 'border' in props:paint_line(style,18,12,props['border'])
    if 'background' in props:
        old=style.sub(14)
        require(style.get(8) in (None,b'') and _paint(_describe_fill(old)).raw==old.raw,
                'use Pages to replace a custom plot fill')
        style.set(8,b'')
        style.set(14,_paint(props['background']))
    if 'corner_radius' in props:style.set(122,num(props['corner_radius'],0,100)/100,5)
    if 'outside_corners' in props:style.set(123,int(flag(props['outside_corners'])))
    if 'column_gap' in props:style.set(16,num(props['column_gap'],0,100),5)
    if 'group_gap' in props:style.set(17,num(props['group_gap'],0,150),5)


def same(old,v):
    if type(old) in (float,int) and type(v) in (float,int):return abs(old-v)<1e-6
    if type(old)!=type(v):return False
    if isinstance(old,list):return len(old)==len(v) and all(same(x,y) for x,y in zip(old,v))
    if isinstance(old,dict):return old.keys()==v.keys() and all(same(old[k],v[k]) for k in old)
    return old==v


def sample(current,target):
    """Project exactly the requested fields to build an explicit before-value guard."""
    require(type(target) is dict and target,'choose at least one format property')
    result={}
    for k,v in target.items():
        if k=='all' and current and all(z.isdecimal() for z in current):
            matches=[sample(values,v) for values in current.values()]
            require(all(same(x,matches[0]) for x in matches),'series have different values, name individual series')
            result[k]=matches[0]
        else:
            require(k in current,'unavailable chart property '+k)
            result[k]=(sample(current[k],v) if isinstance(v,dict) and k not in ('background','fill') else current[k])
    return result


def map_links(q,ids):
    """Return q with changed chart-role IDs, leaving the data UUIDs untouched."""
    for k in (*REFS,20):
        group=q.refs(k)
        if any(i in ids for i in group):q=q.replace(k,[ref(ids.get(i,i)) for i in group])
    for k in (18,19):
        group=override_map(q,k)
        q=q.put(k,overrides({i:ids.get(v,v) for i,v in group.items()}))
    new=[v.put(1,ref(ids.get(v.rid(1),v.rid(1)))) for v in references(q)]
    return q.put(10005,line_group(q.sub(10005).rid(3),new))


class Plot:
    def __init__(self,getter,q,kind,*,writing=False):
        from .charts import read_data
        self.getter=getter
        self.q=q
        self.kind=kind
        self.keys=FORMATS.get(kind,PLOT)
        self.grid=read_data(q.sub(7))
        self.preset=chart_theme.family(getter,q,writing)
        family=f'chart-{self.preset-1}' if writing else ''
        self.style=Style(getter,q.rid(9),5022,family+'-chart' if writing else None)
        self.settings=Settings(getter,q.rid(10),5023)
        self.text=chart_text.Text(getter,q,writing,self.preset)
        self.axes={}
        self.lines=[]
        self.by_index={}
        self.spares={}
        if 'value_axis' in self.keys:
            for stem,k in [('value',13),('category',15)]:
                name=f'{family}-{stem}axis_0' if writing else None
                self.axes[stem+'_axis']=(Style(getter,q.refs(k)[0],5026,name),
                                         Settings(getter,q.refs(k+1)[0],5027))
            self.lines=[(row,Settings(getter,row.rid(1),5031)) for row in references(q)]
        if self.keys&{'series','segments'}:
            styles,settings=(override_map(q,n) for n in (18,19))
            palette=q.refs(17)
            count=len(self.grid['rows'])
            require(palette and 1<=count<=100 and all(i<count for i in settings)
                    and all(i<max(count,len(palette)) for i in styles),
                    'unknown chart series count or palette')
            for i,oid in styles.items():
                if i<count:continue
                expected=f'{family}-series_{i}' if writing else None
                self.spares[i]=Style(getter,oid,5028,expected,root=palette[i])
            for i in range(count):
                j=i%len(palette)
                parent=palette[j]
                expected=f'{family}-series_{j}' if writing else None
                self.by_index[i]=(Style(getter,styles.get(i,parent),5028,expected,root=parent),
                                  Settings(getter,settings.get(i),5029))

    def describe(self):
        result={k:v for k,v in describe_plot(self.style,self.settings).items() if k in self.keys}
        if self.axes:
            axis={'3d-column':chart_scene.axis,'radar':chart_radar.axis}.get(self.kind,chart_axis.describe)
            for k,(s,a) in self.axes.items():result[k]=axis(s,a,k=='category_axis')
            if 'references' in self.keys:
                result['references']=[line_description(v) for _,v in self.lines]
        if self.kind=='3d-column':
            result.update(scene=chart_scene.scene(self),shadow=chart_scene.shadows(self))
        result['text']=self.text.describe()
        if self.kind=='radar':result.update(chart_radar.describe(self))
        if 'segments' in self.keys:result.update(chart_polar.describe(self))
        if 'preset' in self.keys:result['preset']=self.preset
        if 'color_set' in self.keys:
            result.update(color_set=chart_theme.current(self),last_color_set=chart_theme.history(self))
        if self.kind=='line':result['shadow']=chart_polar.describe_shadow(self,39,group=False)
        if 'series' in self.keys:
            result['series']={str(i+1):chart_series.describe(s,a,self.kind)
                              for i,(s,a) in self.by_index.items()}
        return result


def describe(d,q,kind):
    return Plot(d.objects.get,q,kind).describe()


class Plan(Plot):
    def __init__(self,tx,r):
        from .charts import BY_CODE,grid
        self.tx=tx
        self.oid=r.oid
        self.added=[]
        self.draw=r.body.sub(1)
        q=r.body.sub(10000)
        kind=enum(BY_CODE.get(q.get(1)),FORMATS)
        require(q.get(5)==1 and len(q.all(7))==1 and q.rid(4) in chart_theme.ROOTS and
                [len(q.all(i)) for i in range(9,21)]==[1,1,1,1,2,2,1,1,6,1,1,30] and
                len(q.all(10005))==1 and q.get(21)==0,'unexpected chart structure or orientation')
        require(r.infos[0].packed(5)==self.strong(q),'unknown chart links')
        super().__init__(tx.current,q,kind,writing=True)
        grid(self.grid)
        require(self.oid in tx.by_id or (61 in tx.d.objects and tx.d.objects[61].kind==11008
                and tx.d.location[61]=='Index/ObjectContainer.iwa'),'missing chart object container')
        require(all(v in (None,0) for v in [q.get(10021)]),'use a static chart')

    def strong(self,q):
        return list(dict.fromkeys([self.draw.rid(11),self.draw.rid(10),*role_ids(q)]))

    def update_lines(self,items):
        require(isinstance(items,list) and len(self.lines)<=len(items)<=5,
                'update existing reference lines in order or append up to five lines')
        unique=set()
        for ix,entry in enumerate(items):
            require(type(entry) is dict,'each reference line needs a type')
            t=enum(entry.get('type'),REFERENCES)
            if t!='custom':
                require(t not in unique,'add only one line per statistical reference')
                unique.add(t)
            if ix==len(self.lines):self.lines.append((None,Settings(self.getter,None,5031)))
            v=self.lines[ix][1]
            if v.oid:
                fields(entry,line_description(v),line_description(v))
            line_props(v,entry)

    def update_series(self,items):
        fields(items,{'all',*(str(i+1) for i in self.by_index)})
        require(items and ('all' not in items or len(items)==1),'choose all series or individual one-based series')
        for i,(s,a) in self.by_index.items():
            params=items.get('all',items.get(str(i+1)))
            if 'all' in items or str(i+1) in items:
                chart_series.apply(s,a,params,self.grid['values'][i],self.kind)

    def update(self,data,before=None):
        fields(data,self.keys)
        require(data,'specify chart properties')
        old=self.describe()
        if not self.tx.created:
            require(same(sample(old,data),before),'chart format precondition failed')
        if 'preset' in data:
            require(self.tx.created or len(data)==1,'apply a full preset reset separately')
            chart_theme.reset(self,data['preset'])
        if 'color_set' in data:chart_theme.apply(self,data['color_set'])
        update_plot(self.style,self.settings,data)
        for k,(s,a) in self.axes.items():
            if k in data:
                update={'3d-column':chart_scene.edit_axis,'radar':chart_radar.edit_axis}.get(self.kind,chart_axis.update)
                update(s,a,data[k],self.style,k=='category_axis')
            if k=='value_axis':chart_axis.positive(a,self.grid)
        if self.kind=='3d-column':chart_scene.update(self,data)
        if self.kind=='radar':chart_radar.update(self,data)
        if 'text' in data:self.text.update(data['text'])
        if 'segments' in self.keys:chart_polar.update(self,data)
        if self.kind=='line' and 'shadow' in data:
            chart_polar.update_shadow(self,data['shadow'],39,group=False)
        if 'series' in data:self.update_series(data['series'])
        if 'references' in data:self.update_lines(data['references'])
        require(not same(old,self.describe()),'chart appearance unchanged')
        return self.save()

    def links(self,q):
        if not self.added:return
        tx=self.tx
        expected=[*q.refs(12),*q.refs(10),*q.refs(14),*q.refs(16),
                  *override_map(q,19).values(),*(v.rid(1) for v in references(q))]
        require(len(expected)==len(set(expected)) and set(self.added)<=set(expected),
                'invalid or repeated instance setting')
        old=self.tx.chart_links if tx.created else tx.d.body(61).refs(2)
        require(all(old.count(i)==1 for i in expected if i not in self.added),'missing chart settings owner')
        links=list(old)
        # Insert only our new entries. Other charts and gallery items can share
        # ObjectContainer and must retain their original order and identities.
        for j,i in enumerate(expected):
            if i in self.added:links.insert(links.index(expected[j-1])+1,i)
        if tx.created:tx.chart_links=links
        else:tx.update(61,tx.d.body(61).replace(2,map(ref,links)))

    def save(self):
        tx=self.tx
        q=self.q
        if self.by_index:
            styles,settings={},{}
            for i,(s,a) in self.by_index.items():
                style=s.save(tx)
                if style!=s.parent:styles[i]=style
                instance=a.save(self)
                if instance:settings[i]=instance
            for i,s in self.spares.items():
                style=s.save(tx)
                if style!=s.parent:styles[i]=style
            q=q.put(18,overrides(styles)).put(19,overrides(settings))
        if self.lines:
            newlines=[]
            for row,a in self.lines:
                oid=a.save(self)
                if row is None:
                    row=Message(field(1,ref(oid))+field(2,native_uuid()))
                    tx.chart_keys.setdefault(self.oid,set()).add(oid)
                newlines.append(row)
            q=q.put(10005,line_group(q.sub(10005).rid(3),newlines))
        q=self.text.save(tx,q)
        q=q.put(9,ref(self.style.save(tx)))
        self.settings.save(self)
        for name,(s,a) in self.axes.items():
            n=13 if name=='value_axis' else 15
            q=q.replace(n,[ref(s.save(tx)),*q.all(n)[1:]])
            a.save(self)
        self.links(q)
        require(self.q.get(7)==q.get(7),'chart data changed')
        r=tx.current(self.oid)
        m=r.body.put(1,self.draw).put(10000,q)
        refs=self.strong(q)
        if self.oid in tx.by_id:
            require(tx.created,'unexpected new plot')
            entries=tx.new[tx.document]
            j=entries.index(r)
            entries[j]=tx.by_id[self.oid]=record(r,m,refs=refs)
        elif m.raw!=r.body.raw:tx.update(self.oid,m,refs=refs)
        require(same(self.describe(),Plot(tx.current,q,self.kind).describe()),'saved chart appearance differs')
        return self.oid


def change(editor,op):
    from .object_edit import recent
    keys={'op','object','from','to'}
    fields(op,keys,keys)
    recent(editor.tx)
    args=op['to']
    require(type(args) is dict,'supply chart properties')
    segments=args.get('segments',{})
    require(type(segments) is dict,'name the target segments')
    adjust=any(isinstance(x,dict) and 'separation' in x for x in segments.values())
    editor.drawable(op['object'],('chart',),fixed=adjust)
    Plan(editor.tx,editor.tx.current(op['object'])).update(op['to'],op['from'])


def align(a,b,oid,fresh=0):
    """Prove the active native plot graph is byte-equivalent after renumbering.

    Pages often creates replacement 5023/27/29 records when editing one property.
    Compare the complete body, all active local payloads and the strong reference
    sequence. Only freshly added reference lines can have new stable UUIDs.
    """
    x,y=a.objects[oid],b.objects[oid]
    require(x.kind==y.kind==5021,'expected one matching pair of charts')
    u,v=x.body.sub(10000),y.body.sub(10000)
    left,right=role_ids(u),role_ids(v)
    require(len(left)==len(right),'chart role counts differ')
    ids=dict(zip(left,right))
    require(len(ids)==len(set(ids.values())) and [ids[i] for i in left]==right,
            'chart style sharing differs')
    moves={}
    for i,j in ids.items():
        first,second=a.objects[i],b.objects[j]
        if i!=j:
            require(first.kind in (2022,5022,5023,5026,5027,5028,5029,5031) and
                    (first.kind not in (2022,5022,5026,5028) or first.body.sub(1).rid(3)),
                    'named style or text role changed')
            moves[i]=j
        require(first.header.put(1,j).raw==second.header.raw and first.payloads==second.payloads,
                f'linked chart record differs at role {left.index(i)}, kind {first.kind}')
    u=map_links(u,ids)
    if fresh:
        rows=references(v)
        require(len(rows)>=fresh,'new reference lines missing')
        added={entry.rid(1) for entry in rows[-fresh:]}
        u=normalize_keys(u,added)
        v=normalize_keys(v,added)
    # Pages orders the drawing's alt text before its caption links on save.
    r=record(x,x.body.within((1,),ordered).put(10000,u),refs=[ids.get(i,i) for i in x.infos[0].packed(5)])
    require(r.encode()==y.changed(y.body.within((1,),ordered).put(10000,v)).encode(),'plot geometry, grid or chart metadata differs')
    return moves


def equivalent(a,b,one,two,ops):
    if len(ops)!=1 or ops[0].get('op')!='chart_format':return []
    op=ops[0]
    oid=op['object']
    old=op['from'].get('references',[])
    new=op['to'].get('references',[])
    try:
        result=[]
        for obj in a.of_kind(5021):
            key=obj.oid
            moves=align(a,b,key,len(new)-len(old) if key==oid else 0)
            u,v=(x['objects'][key]['chart'] for x in (one,two))
            if u.get('settings_id') in moves and moves[u['settings_id']]==v.get('settings_id'):
                v['settings_id']=u['settings_id']
            result.append(dict(object=key,renumbered=len(moves),active_payloads=True,grid=True,all_role_links=True))
        return result
    except (FormatError,KeyError,TypeError,IndexError,AttributeError):
        # Different hidden settings must not pass a projected comparison.
        two['unverified_chart_record']=oid
        return []

