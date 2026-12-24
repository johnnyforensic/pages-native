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
    def test_multi_caption_then_styled_legend(self):
        self.rejects(flow([table('First'),table('Second')]),'multiple or headerless tables')
        m=self.creates(flow([table(),{'text':'First legend','style':'Table Legend'},table(),{'text':'Second legend','style':'Table Legend'}],styles={'Table Legend':STYLE}))
        self.assertEqual(len(m['objects']),2)
        self.assertTrue(any(v.get('name')=='Table Legend' and v.get('caps')=='normal' for v in m['styles'].values()))
    def test_reserved_style(self):
        self.rejects(flow(['Body'],styles={'Caption':{'font':'Baskerville'}}),'duplicate or ambiguous style name')
    def test_image_caption_soft_break_then_paragraph(self):
        self.rejects(flow([{'image':'night','width':120,'caption':'First\u2028second'}]),'plain text',{'night':ASSET})
        self.creates(flow([{'image':'night','width':120},{'text':'First\u2028second','style':'Image Legend'}],styles={'Image Legend':STYLE}),{'night':ASSET})
    def test_fixed_page_guarantee(self):
        fixed={'kind':'rectangle','page':2,'box':[90,90,50,50],'fill':'#DDAA66'}
        self.rejects(flow(['Body'],objects=[fixed]),'integer from 1 to 1')
        m=self.creates(flow(['Body',{'text':'Page two','break_before':'page'}],objects=[fixed]))
        self.assertEqual(len(m['objects']),1)
