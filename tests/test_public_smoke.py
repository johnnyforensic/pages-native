# SPDX-License-Identifier: MPL-2.0
"""Portable smoke tests requiring only the public kit and local blank seeds."""
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest
from pages_lab.create import create
from pages_lab.archive import Document
from pages_lab.check import structural
from pages_lab.edit import edit
from pages_lab.read import project
from pages_lab.snapshot import fingerprint
from pages_lab.util import load
from pages_lab.compare import compare
from pages_lab.graph import PINS,control
from pages_lab.charts import CATALOG,control as chart_control
ROOT=Path(__file__).resolve().parents[1]
class PublicSmoke(unittest.TestCase):
 def test_all_required_native_controls(self):
  for name in PINS:
   if name in ('90-mathml.pages','971-math-floating.pages'):continue
   with control(name) as d: self.assertTrue(structural(d)['ok'])
  for name in CATALOG:
   if name.endswith('-next'):continue
   with chart_control(name) as d: self.assertTrue(structural(d)['ok'])
 def test_create_edit_read_flow(self):
  with TemporaryDirectory() as t:
   a,b=Path(t)/'a.pages',Path(t)/'b.pages'
   spec={'sections':[{'blocks':['Seven birds','Another line']}]}
   create(spec,a);sha=fingerprint(a)
   patch={'operations':[{'op':'replace','storage':'body','old':'Seven','new':'Eight'}]}
   edit(a,patch,b)
   self.assertEqual(fingerprint(a),sha)
   self.assertTrue(compare(a,b,patch)['ok'])
   with Document(b) as d:self.assertTrue(structural(d)['ok'])
 def test_declaration_native_layout(self):
  with TemporaryDirectory() as t:
   a=Path(t)/'Declaration.pages'
   create(load(ROOT/'examples/Declaration.json'),a)
   with Document(a) as d:
    check=structural(d)
    self.assertTrue(check['ok'])
    self.assertEqual(check['sections'],5)
    self.assertEqual(check['objects'],54)
if __name__=='__main__':unittest.main()
