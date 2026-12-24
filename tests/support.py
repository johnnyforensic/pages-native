# SPDX-License-Identifier: MPL-2.0
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from pages_lab.archive import Document
from pages_lab.read import project
from pages_lab.util import load
from pages_lab.edit import edit
from pages_lab.create import create
from pages_lab.snapshot import fingerprint

ROOT=Path(__file__).resolve().parents[1]
EX=ROOT/'examples'
CONTROL=ROOT/'research/controls'
PAIRS=ROOT/'evidence/roundtrips'
DIAG=ROOT/'evidence/diagnostics'


def native(i):return next(CONTROL.glob(f'{i:02d}-*.pages'))
def doc(name):return EX/(name+'.pages')
def model(src):
    with Document(src) as d:return project(d,True)
def body(m):return m['stories'][m['document']['body_id']]
def one(text):return {'sections':[{'blocks':[text]}]}
def replace(old='Seven',new='Eight',**extra):
    return dict(op='replace',storage='body',old=old,new=new,**extra)


class Workspace(TestCase):
    """All outputs stay in a unique temporary directory. Never open user files."""
    def setUp(self):
        tmp=TemporaryDirectory(prefix='pages-unit-')
        self.addCleanup(tmp.cleanup)
        self.tmp=Path(tmp.name)
        self.out=self.tmp/'out.pages'

    def refuses(self,f,*args):
        with self.assertRaises((ValueError,OSError,KeyError,TypeError)):f(*args)
        self.assertFalse(self.out.exists(),'a failed write published an output')

    def bad_patch(self,src,*ops):
        h=fingerprint(src)
        self.refuses(edit,src,dict(operations=list(ops)),self.out)
        self.assertEqual(h,fingerprint(src))

