# SPDX-License-Identifier: MPL-2.0
"""Regressions for reported authoring boundaries; do not drop content silently."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from pages_lab.create import create
from pages_lab.archive import Document
from pages_lab.check import structural
from pages_lab.read import project
from pages_lab.wire import FormatError

ASSET=Path(__file__).resolve().parents[1]/'examples/Moth.png'
STYLE={'base':'Caption','font':'Baskerville','size':12,'bold':False,'italic':True,'caps':'normal'}
def table(caption=None):
    v={'table':[['Metric','Value'],['Count',2]],'width':300}
    if caption is not None:v['caption']=caption
    return v
def flow(blocks,**kw):
    return {'sections':[{'blocks':blocks}],**kw}

class BetaFeedback(TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.file=Path(self.tmp.name)/'output.pages'
    def rejects(self,spec,phrase,assets=None):
        with self.assertRaisesRegex(FormatError,phrase):create(spec,self.file,assets)
        self.assertFalse(self.file.exists())
    def creates(self,spec,assets=None):
        create(spec,self.file,assets)
        with Document(self.file) as d:
            self.assertTrue(structural(d)['ok'])
            return project(d)
    def test_one_caption(self):
        m=self.creates(flow([table('A caption')]))
        self.assertEqual(len(m['objects']),1)
    def test_multi_native_captions(self):
        m=self.creates(flow([table('First caption'),table('Second caption')]))
        captions=[o['caption'] for o in m['objects'].values() if o.get('kind')=='table']
        self.assertEqual(len(captions),2)
        self.assertEqual(len({c['id'] for c in captions}),2)
        self.assertEqual({m['stories'][c['storage_id']]['text'] for c in captions},{'First caption','Second caption'})
    def test_mixed_captions_eight_tables(self):
        blocks=[table(f'Legend {i}') if i%2==0 else table() for i in range(8)]
        m=self.creates(flow(blocks))
        tables=[o for o in m['objects'].values() if o.get('kind')=='table']
        self.assertEqual(len(tables),8)
        cs=[o['caption'] for o in tables if o.get('caption')]
        self.assertEqual(len(cs),4)
        self.assertEqual(len({c['id'] for c in cs}),4)
        self.assertEqual({m['stories'][c['storage_id']]['text'] for c in cs},{f'Legend {i}' for i in (0,2,4,6)})
    def test_headerless_caption_still_requires_native_app(self):
        block=table('Legend')
        block.update(header_rows=0,header_columns=0)
        self.rejects(flow([block]),'headerless table')
    def test_table_caption_soft_break(self):
        m=self.creates(flow([table('First\u2028second')]))
        obj=next(o for o in m['objects'].values() if o.get('caption'))
        self.assertEqual(m['stories'][obj['caption']['storage_id']]['text'],'First\u2028second')
    def test_multi_styled_legend(self):
        m=self.creates(flow([table(),{'text':'First legend','style':'Table Legend'},table(),{'text':'Second legend','style':'Table Legend'}],styles={'Table Legend':STYLE}))
        self.assertEqual(len(m['objects']),2)
        self.assertTrue(any(v.get('name')=='Table Legend' and v.get('caps')=='normal' for v in m['styles'].values()))
    def test_reserved_style(self):
        self.rejects(flow(['Body'],styles={'Caption':{'font':'Baskerville'}}),'reserved or duplicate style name')
    def test_image_caption_soft_break(self):
        m=self.creates(flow([{'image':'night','width':120,'caption':'First\u2028second'}]),{'night':ASSET})
        o=next(o for o in m['objects'].values() if o.get('caption'))
        self.assertEqual(m['stories'][o['caption']['storage_id']]['text'],'First\u2028second')
    def test_object_title_guard_unchanged(self):
        self.rejects(flow([{'image':'night','width':120,'title':'First\u2028second'}]),'plain text',{'night':ASSET})
    def test_image_paragraph(self):
        self.creates(flow([{'image':'night','width':120},{'text':'First\u2028second','style':'Image Legend'}],styles={'Image Legend':STYLE}),{'night':ASSET})
    def test_fixed_page_guarantee(self):
        fixed={'kind':'rectangle','page':2,'box':[90,90,50,50],'fill':'#DDAA66'}
        self.rejects(flow(['Body'],objects=[fixed]),'explicit section or page break')
        m=self.creates(flow(['Body',{'text':'Page two','break_before':'page'}],objects=[fixed]))
        self.assertEqual(len(m['objects']),1)
