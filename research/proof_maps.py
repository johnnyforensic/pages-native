# SPDX-License-Identifier: MPL-2.0
"""Check exact reference pages or an intentional bounded change on a direct derivative."""
from pages_lab.proof import proof
from pages_lab.archive import Document
from pages_lab.util import require


def compare_pages(*,direct,expect,source,scale):
    rules=dict(expect)
    if direct.stem=='NoRepeat':
        # The native renderer also overprints the corner of the first two heading rows.
        rules['differences']=[{'page':1,'box':[70,116,194,69]},{'page':2,'box':[68,68,469,382]}]
    if direct.stem=='Handles':
        rules['differences']=[{'page':1,'box':[57,442,126,137]}]
    with Document(direct) as doc:
        values=proof(doc,direct.with_suffix('.pdf'),rules,scale=scale,reference=source.with_suffix('.pdf'))
    result=values['comparison']
    required={r['page'] for r in rules.get('differences',[])}
    require({r['page'] for r in result if not r['identical']}==required,'unexpected source page changes')
    return result

