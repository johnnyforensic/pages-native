# SPDX-License-Identifier: MPL-2.0
"""Test the installed non-premium Pages template library. Store counts and IDs only."""
from collections import Counter
from pathlib import Path
from argparse import ArgumentParser
import os

from .probe import TEMPLATES
from pages_lab.archive import Document, write_new
from pages_lab.read import project
from pages_lab.check import structural
from pages_lab.util import dump


def files():
    for family in sorted(TEMPLATES.iterdir()):
        if not family.is_dir() or family.is_symlink() or family.name.endswith('_PM'):
            continue
        for path in sorted(family.glob('*.template')):
            if path.name in ('Traditional.template', 'ISO.template') and path.is_file() and not path.is_symlink():
                yield path


def text_fills(d):
    """Inspect only structural style data and verify the measured glyph fallback rule."""
    from pages_lab.text_paint import simple
    from pages_lab.paragraphs import count
    result=Counter()
    for r in d.of_kind(2022):
        c=r.body.sub(11)
        if c.sub(46).get(2):
            result['gradient']+=1
            try:simple(c)
            except (ValueError,TypeError,KeyError,IndexError):continue
            if r.body.get(10)==count(c,r.body.sub(12)):
                result['two_stop_fallback_verified']+=1
        if c.sub(46).get(3):result['picture']+=1
    return dict(result)


def merge_fields(d):
    """Measure installed document field variants without resolving a Data Source."""
    from pages_lab.forms import inventory
    forms=inventory(d)
    counts=Counter()
    for row in forms['fields']:
        counts['field_records']+=1
        counts['key_'+row['key']]+=1
        counts['role_'+str(row['role_code'])+'_template_'+str(row['template_code'])]+=1
        counts['body_fields_verified']+=int(row['standard_body_field'])
    return dict(counts)


def sample(path):
    item = {'template': str(path.relative_to(TEMPLATES)), 'stage': 'read'}
    try:
        with Document(path) as d:
            s = d.stats()
            for k in ('records', 'types', 'iwa', 'exact_uncompressed_roundtrips', 'multi_payload'):
                item[k] = s[k]
            item['stage'] = 'project'
            m = project(d)
            from .path_checks import template_shapes
            item['section_art']=dict(Counter(str(o['variant']) for o in m['objects'].values()
                                             if o['placement']=='section'))
            item.update(text_fills=text_fills(d),merge_fields=merge_fields(d),mode=m['document']['mode'], sections=len(m['sections']), geometry=template_shapes(d,m),
                        objects=dict(Counter(x['kind'] for x in m['objects'].values())),
                        placements=dict(Counter(x['placement'] for x in m['objects'].values())),
                        assets=sum(f['available'] for f in m['media'].values()),
                        story_types=dict(Counter(x['kind'] for x in m['stories'].values())),
                        run_kinds=dict(Counter(k for st in m['stories'].values() for k in st['runs'])),
                        attachment_kinds=dict(Counter(r.get('type', 0) for st in m['stories'].values()
                                                       for r in st['runs'].get('attachment', []))))
            item['stage'] = 'validate'
            result = structural(d, model=m)
            item['warnings'] = result['warnings']
            item['stage'] = 'complete'
    except Exception as e:
        item.update(problem=type(e).__name__, detail=str(e)[:140])
    return item


def study():
    observations = [sample(path) for path in files()]
    paths=Counter()
    glyphs=Counter()
    recipients=Counter()
    layout=Counter()
    for item in observations:
        recipients.update(item.get('merge_fields',{}))
        layout.update(item.get('section_art',{}))
        glyphs.update(item.get('text_fills',{}))
        paths.update(item.get('geometry',{}))
    return {'root': str(TEMPLATES), 'count': len(observations), 'geometry':dict(paths),'text_fills':dict(glyphs),'merge_fields':dict(recipients),'section_art':dict(layout),
            'stages': dict(Counter(a['stage'] for a in observations)),
            'modes': dict(Counter(a.get('mode', 'unknown') for a in observations)),
            'records': sum(a.get('records', 0) for a in observations),
            'streams': sum(a.get('iwa', 0) for a in observations),
            'exact': sum(a.get('exact_uncompressed_roundtrips', 0) for a in observations),
            'observations': observations}


if __name__ == '__main__':
    os.umask(0o077)
    p = ArgumentParser(description=__doc__)
    p.add_argument('-o', '--output', type=Path, required=True)
    args = p.parse_args()
    stats = study()
    write_new(args.output, dump(stats))
    print({k: v for k, v in stats.items() if k != 'observations'})

