# SPDX-License-Identifier: MPL-2.0
"""Tables of contents have their own drawing, entry styles and cached page numbers."""
from .wire import Message, field, ref
from .text import data_table
from .styles import PARAGRAPH, LISTS
from .story import Story, put_story
from .graph import source_records
from .util import fields, num, string, require


def contents_model(d, m):
    shape = m.sub(1)
    sid = shape.rid(2) or shape.rid(4)
    entries = []
    for oid in m.refs(3):
        entry = d.body(oid, 2052)
        entries.append(dict(id=oid, paragraph_index=entry.get(1), cached_page=entry.get(2),
                            title=entry.string(4), paragraph_style=entry.rid(5),
                            list_style=entry.rid(6), number_format=entry.string(9)))
    settings = d.body(m.rid(2), 2051)
    rules = [dict(source=v.rid(1), entry=v.rid(2), visible=bool(v.get(3)))
             for v in map(Message, settings.all(3))]
    return dict(storage_id=sid, style_id=shape.sub(1).rid(2),
                contents=dict(settings=m.rid(2), style=settings.string(1), rules=rules,
                              scope_code=m.get(5), entries=entries))


class Contents:
    """One document-wide TOC driven by explicit native Heading paragraphs.

    The displayed numbers are caches. Pages can recompute them on open or
    when the user edits the document. Always check them against a PDF.
    """
    def __init__(self, styles):
        self.styles = styles
        self.src = source_records('46-contents.pages')
        self.tx = styles.tx
        self.entries = []
        self.levels = 1
        self.oid = None

    def insert(self, story, block):
        from .contents_edit import numbers
        fields(block, {'contents'}, {'contents'})
        require(self.oid is None, 'use one document-wide table of contents')
        options=block['contents']
        if not isinstance(options,dict):options={'levels':options}
        fields(options,{'levels','styles','pages'},{'levels'})
        self.levels=num(options['levels'],1,3,integer=True)
        self.entry_options=fields(options.get('styles',{}),{str(i+1) for i in range(self.levels)})
        self.pages=None
        if 'pages' in options:
            require(isinstance(options['pages'],list),'give an array of cached page numbers')
            self.pages=numbers(options['pages'],len(options['pages']))
        self.oid = self.tx.alloc()
        wrapper = self.src[1732693]
        m = wrapper.body.within((1,), lambda v: v.put(1, ref(self.oid)))
        story.begin()
        story.attach_field(self.tx.add(2241, m, [self.oid], proto=wrapper))

    def collect(self, story, block, page):
        style = block.get('style', 'Body')
        for level, name in enumerate(('Heading', 'Heading 2', 'Heading 3'), 1):
            if style == name:
                self.entries.append((level, len(story.paragraphs)-1, page, block))

    def build(self, width):
        if self.oid is None:
            return
        tx = self.tx
        heading = [PARAGRAPH[s] for s in ('Heading','Heading 2','Heading 3')][:self.levels]
        entry_styles = [1732144, 1732145, 1732146][:self.levels]
        from .contents_edit import settings,style_change,right_tabs,numbers
        config = self.src[1732696]
        cfg,refs=settings(config,self.levels)
        mapping=tx.add(2051,cfg,refs,proto=config)
        if self.pages is not None:numbers(self.pages,sum(1 for row in self.entries if row[0]<=self.levels))
        entry = self.src[1732694]
        page_field = self.src[1732697]
        s = Story(self.styles, 7)
        entries, ranges = [], []
        for level, index, page, block in self.entries:
            if level > self.levels:
                continue
            require('text' in block and block.get('list', 'none') == 'none',
                    'contents headings must have plain text without a list')
            text = string(block['text'], limit=200)
            require(text.strip() == text and '\t' not in text, 'use a plain heading')
            if self.pages is not None:page=self.pages[len(entries)]
            style = heading[level-1]
            item = entry.body.put(1,index).put(2,page).put(4,text).put(5,ref(style))
            entries.append(tx.add(2052, item, [style,LISTS['none']], proto=entry))
            if s.pos:
                s.append('\n')
            s.begin()
            s.paragraphs[-1] = (s.pos, entry_styles[level-1])
            s.append(text + '\t')
            ranges.append(field(1,s.pos) + field(2,1))
            cache = page_field.body.put(2, str(page))
            s.attach_field(tx.add(2010, cache, proto=page_field))
        require(1 <= len(entries) <= 100, 'contents needs 1 to 100 matching headings')
        sid = put_story(tx, s.build().put(24, data_table([(0,65535,65535)])))
        # The Blank paper's TOC styles have a fixed right tab in points.
        for level,i in enumerate(entry_styles,1):
            style=tx.current(i).body
            if abs(width-468)>.001:style=right_tabs(style,width)
            if str(level) in self.entry_options:style=style_change(style,self.entry_options[str(level)])
            if bytes(style)!=bytes(tx.current(i).body):tx.update(i,style)
        base = self.src[1732681]
        shape_style = tx.add_style(2025, base.body, [1731559], parent=1731559, proto=base)
        caption, title = [tx.add(3097,Message()) for _ in range(2)]
        proto = self.src[1732682]
        shape = proto.body.sub(1).put(2,ref(sid)).put(4,ref(sid))
        shape = shape.within((1,),lambda m: m.put(2,ref(shape_style)))
        shape = shape.within((1,1),lambda m: m.put(2,ref(tx.root)).put(10,ref(title)).put(11,ref(caption)))
        obj = proto.body.put(1,shape).put(2,ref(mapping)).replace(3,map(ref,entries)).replace(4,ranges)
        tx.add(2240, obj, [caption,title,shape_style,sid,*entries,mapping], oid=self.oid, proto=proto)

