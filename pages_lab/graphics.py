# SPDX-License-Identifier: MPL-2.0
"""Editable Pages drawables and fixed-page layers."""
from __future__ import annotations
from collections import defaultdict
from .drawing import encode_path, shape_commands, point
from .graph import prototype
from .story import shape_story, put_story
from .wire import Message, ref, field
from .util import fields, string, require, enum, num, box_of


PARAMETRIC={'rounded','triangle','right_triangle','arrow','double_arrow','diamond','bubble','callout','star','regular_polygon'}


def rect(w,h,kind='rectangle',points=None):
    return field(2,point(w,h))+field(3,encode_path(shape_commands(kind,w,h,points)))


def geometry(g,box):
    x,y,w,h=box
    return g.put(1,point(x,y)).put(2,point(w,h))


class Drawings:
    def __init__(self,styles,assets,canvas):
        self.tx=styles.tx
        self.styles=styles
        self.assets=assets
        self.canvas=canvas
        self.fixed=defaultdict(list)
        self.anchored=[]
        self.connector_styles={}
        self.next_wrap=None
        self.in_run=False

    def caption(self,owner,width,value,*,title=False):
        if value is None:return self.tx.add(3097,Message())
        text=string(value,limit=2048,soft=not title)
        sid=put_story(self.tx,shape_story(self.styles,[text],'Object Title' if title else 'Object Caption'))
        helper=self.tx.add(634,Message().put(1,7 if title else 1).put(2,1 if title else 7))
        src=prototype(633,1737592)
        m=src.body.sub(1).put(2,ref(sid)).put(4,ref(sid))
        m=m.within((1,1),lambda d:d.put(2,ref(owner)).within((1,),lambda g:geometry(g,(0,0,width,0))))
        # Native automatic-height caption boxes keep their 100×100 prototype path.
        # A zero-height vector path makes the text invisible at export.
        m=m.within((1,3,5),lambda p:p.put(2,point(width,0)))
        if title:m=m.within((1,),lambda x:x.put(2,ref(1732135)))
        data=src.body.put(1,m).put(2,ref(helper))
        if title:data=data.put(3,2)
        return self.tx.add(633,data,
                           [m.sub(1).rid(2),sid,helper],proto=src)

    def base(self,draw,oid,box,spec,inline,owner=None):
        from .effects import transform
        title=self.caption(oid,box[2],spec.get('title'),title=True)
        caption=self.caption(oid,box[2],spec.get('caption'))
        draw=draw.within((1,),lambda g:geometry(g,box))
        draw=transform(draw,spec,box,self.canvas)
        draw=draw.replace(2,[ref(self.tx.root)] if inline else ([ref(owner)] if owner else []))
        draw=draw.within((3,),lambda m:m.put(1,0 if inline or self.in_run else 5))
        if self.next_wrap is not None:
            from .wrapping import patch
            draw=draw.within((3,),lambda m:patch(m,self.next_wrap,picture=spec.get('kind')=='image'))
            self.next_wrap=None
        if 'alt' in spec:
            draw=draw.put(8,string(spec['alt'],limit=2048))
        return draw.put(10,ref(title)).put(11,ref(caption)),[caption,title]

    def image(self,spec,aid,im,box,*,inline,owner=None):
        _,_,w,h=box
        require(abs(h-w*im.height/im.width)<=.25,'use the image’s natural aspect ratio')
        oid=self.tx.alloc()
        donor=prototype(3005,1732770)
        m=donor.body
        draw,refs=self.base(m.sub(1),oid,box,spec,inline,owner)
        if 'effects' in spec:m=m.put(3,ref(self.styles.shape(spec,image=True)))
        m=(m.put(1,draw).put(4,point(w,h)).put(9,point(*im.size)).put(11,ref(aid))
           .replace(12,[]).put(19,encode_path(shape_commands('rectangle',*im.size))))
        refs.append(m.rid(3))
        if 'mask' in spec:
            from .masks import add_mask
            require(not inline and not set(spec)&{'title','caption','angle','flip_horizontal'},
                    'use masks on unrotated, untitled fixed images')
            mid=add_mask(self.tx,oid,(w,h),spec['mask'])
            m=m.put(5,ref(mid))
            refs.append(mid)
        data=[aid]
        if 'adjustments' in spec:
            from .adjustment import create
            require(owner is None,'use adjustments outside templates and groups')
            m,data=create(self.tx,self.assets.bindings,m,im,spec['adjustments'])
        return self.tx.add(3005,m,refs,oid=oid,proto=donor,data=data)

    def inline_image(self,spec,max_width,max_height):
        fields(spec,{'image','width','alt','caption','title','style','effects','adjustments'},{'image'})
        aid,im=self.assets.get(spec['image'])
        w=num(spec.get('width',min(im.width,max_width)),5,max_width)
        h=w*im.height/im.width
        require(h<=max_height,'inline image exceeds available page height')
        oid=self.image(spec,aid,im,(0,0,w,h),inline=True)
        m=prototype(2003,1736323).body.put(1,ref(oid))
        return self.tx.add(2003,m,[oid])

    def shape(self,spec,box,owner=None,placeholder_text=False,linked=None,*,open_source=None):
        kind=spec['kind']
        textbox=kind=='textbox'
        require(('points' in spec)==(kind in ('polygon','path')),'only polygons and paths require points')
        require(not ('blocks' in spec and ('text' in spec or 'style' in spec)),
                'choose blocks or a single styled text value')
        require('style' not in spec or 'text' in spec,'style needs text')
        default='Body' if textbox else 'Label'
        if 'blocks' in spec:blocks=spec['blocks']
        else:blocks=[{'text':spec.get('text',''),'style':spec.get('style',default)}]
        if textbox:require('blocks' in spec or 'text' in spec,'a text box needs text')
        style=self.styles.shape(spec,textbox=textbox)
        from . import inline_place
        if inline_place.has_object(blocks):
            sid=inline_place.textbox(self,spec,blocks,box,owner,placeholder_text,linked)
        else:
            story=shape_story(self.styles,blocks,default)
            if placeholder_text:
                from .masters import placeholder
                story=placeholder(self.tx,story)
            sid=put_story(self.tx,story)
        oid=self.tx.alloc()
        donor=prototype(2011,1737943 if textbox else 1738302)
        m=donor.body
        draw,refs=self.base(m.sub(1,1),oid,box,spec,False,owner)
        if open_source is not None:
            path=open_source
        elif textbox:
            require('parameters' not in spec and 'contours' not in spec,'use a plain textbox')
            path=m.sub(1,3).put(5,rect(*box[2:]))
        else:
            from .paths import closed
            path=closed({k:v for k,v in spec.items() if k in ('kind','points','parameters','contours')},box,self.canvas)
        shape=m.sub(1).put(1,draw).put(2,ref(style)).put(3,path)
        m=m.put(1,shape).put(2,ref(sid)).put(4,ref(sid))
        refs.extend([style,sid])
        if linked:
            from .threads import linked_shape
            donor,m,refs=linked_shape(m,refs,*linked)
        return self.tx.add(2011,m,refs,oid=oid,proto=donor)

    def item(self,spec,owner=None,placeholder_text=False):
        common={'kind','page','box','caption','title','alt'}
        appearance={'effects','angle','flip_horizontal','locked'}
        require(isinstance(spec,dict),'each fixed object is an object')
        if spec.get('kind') in ('line','polyline','curve'):
            from .paths import open_path
            require(owner is None and not self.in_run and not self.next_wrap and not placeholder_text,
                    'place lines directly on a page')
            fields(spec,{'kind','points','stroke','page','alt','locked','endpoints'},{'kind','points','stroke'})
            stroke=fields(spec['stroke'],{'width','color','pattern'},{'width','color'})
            box,path=open_path(spec['kind'],spec['points'],self.canvas,stroke['width'])
            obj={k:v for k,v in spec.items() if k in ('page','alt','locked')}
            from .line_style import edge_check
            tips=fields(spec.get('endpoints',{}),{'start','end'})
            edge_check(box,self.canvas,dict(stroke,**tips))
            obj.update(kind='rectangle',box=box,fill=None,effects={'stroke':stroke},endpoints=tips)
            return self.shape(obj,box,open_source=path)
        if spec.get('kind')=='group':
            from .groups import make
            require(owner is None and not placeholder_text,'place groups outside templates')
            return make(self,spec)
        if spec.get('kind')=='equation':
            from .equations import fixed
            require(owner is None and not placeholder_text,'place equations directly on a page')
            return fixed(self,spec)
        if spec.get('kind')=='model3d':
            from .scene import make
            require(owner is None and not placeholder_text,'place models outside templates')
            return make(self,spec,box_of(spec.get('box'),self.canvas))
        if spec.get('kind')=='gallery':
            from .gallery import make
            require(owner is None and not placeholder_text,'place galleries outside templates')
            return make(self,spec,box_of(spec.get('box'),self.canvas))
        if spec.get('kind') in ('movie','audio'):
            from .media import make
            require(owner is None and not placeholder_text,'place media outside templates')
            return make(self,spec,box_of(spec.get('box'),self.canvas) if spec['kind']=='movie' else None)
        kind=enum(spec.get('kind'),('image','textbox','rectangle','ellipse','polygon','path','compound','node_path','chart',*PARAMETRIC))
        fields(spec,common|({'type','grid','dataset','format','legend_box'} if kind=='chart' else appearance|{'asset','mask','adjustments'} if kind=='image' else
                            appearance|{'fill','points','text','style','blocks','vertical','insets','parameters','contours'}),{'kind','box'})
        box=box_of(spec['box'],self.canvas)
        if kind=='chart':
            from .charts import make
            return make(self,spec,box)
        if kind=='image':
            aid,im=self.assets.get(spec.get('asset'))
            return self.image(spec,aid,im,box,inline=False,owner=owner)
        return self.shape(spec,box,owner,placeholder_text)

    def objects(self,items,page_limit,instances=()):
        require(isinstance(items,list) and len(items)+len(instances)<=1000,'use at most 1000 fixed objects')
        tags=[]
        for spec,tag,marker in instances:
            oid=self.item(spec,placeholder_text=marker)
            self.fixed[spec['page']].append(oid)
            tags.append(field(1,tag)+field(2,ref(oid)))
        count=len(instances)
        for spec in items:
            require(isinstance(spec,dict),'each fixed object is an object')
            if spec.get('kind')=='thread':
                from .threads import build
                build(self,spec,page_limit)
                count+=len(spec['frames'])
                require(count<=1000,'use at most 1000 fixed objects')
                continue
            count+=1
            require(count<=1000,'use at most 1000 fixed objects')
            requested=spec.get('page',1)
            if type(requested) is int and requested>page_limit:
                require(False,f'fixed object targets page {requested}; guarantee it with an explicit section or page break (currently {page_limit} page(s))')
            page=num(requested,1,page_limit,integer=True)
            if spec.get('kind')=='connector':
                from .connections import make
                oid=make(self,spec,page)
            else:
                from .wrapping import fixed
                oid=fixed(self,spec)
            self.fixed[page].append(oid)
        if not self.fixed and not self.anchored:return
        doc=self.tx.d.body(1)
        pages=doc.rid(3)
        ordered=doc.rid(20)
        ids=[]
        rows=[]
        for page,oids in sorted(self.fixed.items()):
            ids.extend(oids)
            rows.append(ref(page-1)+b''.join(field(4,field(1,ref(i))) for i in oids))
        layer=self.tx.d.body(pages,10010).replace(1,rows)
        if tags:layer=layer.put(2,Message().replace(1,tags))
        self.tx.update(pages,layer,refs=ids)
        ids=[self.tx.root,*ids,*self.anchored]
        order=self.tx.d.body(ordered,10015).replace(1,map(ref,ids))
        self.tx.update(ordered,order,refs=ids)

