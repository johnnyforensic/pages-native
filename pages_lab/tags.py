# SPDX-License-Identifier: MPL-2.0
"""Inspect a local PDF structure tree. Do not treat a tag check as PDF/UA certification."""
from __future__ import annotations

from collections import Counter, defaultdict, deque
from pathlib import Path
import json
import os
import subprocess

from .read import project
from .snapshot import regular, fingerprint
from .util import require, fields, flag, num, string
from .wire import FormatError


def inspect_many(paths):
    paths = list(map(Path, paths))
    require(1 <= len(paths) <= 200, 'supply one to 200 local PDF exports')
    before = []
    for p in paths:
        require(p.suffix.lower() == '.pdf', 'choose a PDF export')
        with regular(p) as f:
            require(os.fstat(f.fileno()).st_size <= 256*1024**2 and f.read(5) == b'%PDF-',
                    'unexpected or oversized PDF')
        before.append(fingerprint(p))
    try:
        command = ['/usr/bin/xcrun', 'swift', str(Path(__file__).with_suffix('.swift').resolve())]
        result = subprocess.run(command + [str(p.resolve()) for p in paths],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                stdin=subprocess.DEVNULL, timeout=240)
    except subprocess.TimeoutExpired as exc:
        raise FormatError('PDF tag inspection timed out') from exc
    require(result.returncode == 0, 'failed to read local PDF structure. Check size, encryption and Xcode tools.')
    data = [json.loads(line) for line in result.stdout.splitlines() if line]
    require(len(data) == len(paths), 'incomplete local PDF inspection')
    for file, record, digest in zip(paths, data, before):
        require(fingerprint(file) == digest, 'PDF changed during inspection')
        record['pdf_sha256'] = digest['sha256']
    return data


def page_hints(nodes):
    """Infer a page from descendants only when every known page agrees."""
    result = [node['page'] for node in nodes]
    for i in range(len(result)-1, -1, -1):
        parent = nodes[i]['parent']
        require(-1 <= parent < i, 'invalid PDF structure traversal')
        if parent < 0 or not result[i]:
            continue
        if not result[parent]:
            result[parent] = result[i]
        elif result[parent] != result[i]:
            result[parent] = -1
    return [node['page'] or max(0, page) for node, page in zip(nodes, result)]


def active_objects(model):
    # The template prototypes are not additional figures on the page.
    parents = {int(p['id']) for p in model.get('masters', [])}
    masters = {obj['id'] for p in model.get('masters', []) for obj in p['objects']}
    fixed = {i: int(page) for page, ids in model['fixed_pages'].items() for i in ids}
    for oid, obj in model['objects'].items():
        parent = oid
        seen = set()
        while parent not in parents and parent not in masters and parent not in fixed:
            require(parent not in seen, 'cycle in object ancestry')
            seen.add(parent)
            parent = model['objects'].get(parent, {}).get('parent')
            if parent is None:
                break
        if parent not in parents and parent not in masters:
            yield oid, obj, fixed.get(parent, 0)


def descriptions(objects, nodes, hints):
    """Reserve exact-page matches before matching anchors whose page depends on flow."""
    expected = [(k, obj['description'], page) for k, obj, page in objects if obj.get('description')]
    slots = defaultdict(deque)
    for i, node in enumerate(nodes):
        if node.get('alt'):
            slots[(node['alt'], hints[i])].append(i)
    matches, missing, flow = [], [], []
    for oid, label, page in expected:
        if not page:
            flow.append((oid, label))
            continue
        available = slots[label, page]
        if available:
            matches.append((oid, available.popleft()))
        else:
            missing.append(oid)
    remaining = defaultdict(deque)
    for (label, page), indices in slots.items():
        remaining[label].extend(indices)
    for oid, label in flow:
        if remaining[label]:
            matches.append((oid, remaining[label].popleft()))
        else:
            missing.append(oid)
    return dict(expected=len(expected), matched=len(matches),
                unmatched_object_ids=sorted(missing),
                additional_pdf_labels=sum(map(len, remaining.values())),
                matches=[dict(object=oid, node=i, page=hints[i], inferred=not bool(nodes[i]['page']) and bool(hints[i]))
                         for oid, i in sorted(matches)])


def fragment_check(by_id, plans, found, nodes, hints):
    """Match page-ordered tag fragments separately from whole logical tables.

    A Pages PDF can split a table into body and heading tables on each sheet.
    No guess about pagination is allowed. Use the proven logical last row on
    each page and require the complete list of tags for every page.
    """
    require(isinstance(plans,list) and 0<len(plans)==len(by_id),
            'give a segment plan for each unmerged table in reading order')
    seen=set()
    expected=[]
    prior=0
    repeated_corners=0
    for rule in plans:
        fields(rule,{'object','segments'},{'object','segments'})
        oid=num(rule['object'],1,2**63-1,integer=True)
        require(oid in by_id and oid not in seen,'unknown or repeated table ID')
        seen.add(oid)
        t,rows=by_id[oid]
        segments=rule['segments']
        require(isinstance(segments,list) and 1<=len(segments)<=len(rows),'invalid tag segments')
        hr,hc=t['header_rows'],t['header_columns']
        repeat=t.get('repeat_headers') and hr and len(segments)>1
        done=0
        for i,item in enumerate(segments):
            fields(item,{'page','last_row','origin'},{'page','last_row'})
            page=num(item['page'],1,500,integer=True)
            require(page>=prior and (not i or page==prior+1),'tag pages must follow reading order')
            end=num(item['last_row'],max(done+1,hr+1),len(rows),integer=True)
            expected.append((page,rows[done:end]))
            if repeat and i:
                expected.append((page,('H'*(t['columns']-hc),)*hr))
            if repeat and hc:
                expected.append((page,('H'*hc,)*hr))
                if not i:repeated_corners+=hr*hc
            done,prior=end,page
        require(done==len(rows),'table tag plan ends early')
    actual=[(hints[index],tuple(''.join(row) for row in table)) for index,table in found.items()]
    return dict(expected_fragments=len(expected),observed_fragments=len(actual),
                repeated_corner_tags=repeated_corners,fragments_match=actual==expected)


def tables(objects, nodes, plans=None, hints=None):
    """Compare the TH/TD sequence for each row. This does not compare cell contents."""
    expected = Counter()
    by_id = {}
    unsupported = []
    count = 0
    for oid, obj, _ in objects:
        if obj['kind'] != 'table':
            continue
        t = obj['table']
        rows, cols = t['rows'], t['columns']
        count += rows*cols
        if t.get('merges') or count > 200000 or not rows or not cols:
            unsupported.append(oid)
            continue
        h, w = t['header_rows'], t['header_columns']
        f=t.get('footer_rows',0)
        require(0<=w<=cols and 0<=h<=rows and 0<=f<=rows-h,'invalid header or footer size')
        # Pages tags every footer cell TH, even when it is a numeric result.
        signature=('H'*cols,)*h + ('H'*w+'D'*(cols-w),)*(rows-h-f) + ('H'*cols,)*f
        expected[signature] += 1
        by_id[oid]=(t,signature)
    found = {}
    ancestors = {}
    invalid = 0
    for i, node in enumerate(nodes):
        table, row = ancestors.get(node['parent'], (None, None))
        role = node['role']
        if role == 'Table':
            table, row = i, None
            found[i] = []
        if role == 'TR':
            if table is None:
                invalid += 1
            else:
                row = []
                found[table].append(row)
        if role in ('TH', 'TD'):
            if row is None:
                invalid += 1
            else:
                row.append(role[-1])
        ancestors[i] = table, row
    actual = Counter(tuple(''.join(row) for row in table) for table in found.values())
    fragments={}
    if plans is not None:
        require(not unsupported and not invalid,'cannot compare incomplete table fragments')
        fragments=fragment_check(by_id,plans,found,nodes,hints or page_hints(nodes))
    return dict(**fragments,expected=sum(expected.values())+len(unsupported), tagged=len(found),
                matching_header_grids=sum((expected & actual).values()), orphan_nodes=invalid,
                unmodeled_table_ids=unsupported,
                all_grids_match=not unsupported and not invalid and expected == actual)


def analyze(model, tree, expect=None, *, order=False):
    spec = expect if expect is not None else {}
    bools = ('marked', 'structure_tree', 'suspects', 'parent_tree', 'language_present',
             'all_pages_indexed', 'descriptions_match', 'table_grids_match')
    fields(spec, {*bools, 'pages', 'roles', 'sequence', 'language', 'table_segments'})
    nodes = tree['nodes']
    hints = page_hints(nodes)
    objects = list(active_objects(model))
    labels = descriptions(objects, nodes, hints)
    grid = tables(objects, nodes, spec.get('table_segments'), hints)
    if 'table_segments' in spec:
        require(grid.get('fragments_match'),'PDF table fragments do not match the page plan')
    roles = Counter(n['role'] for n in nodes)
    facts = {k:tree[k] for k in ('pages', 'marked', 'structure_tree', 'suspects', 'parent_tree',
                                  'indexed_pages', 'content_refs', 'unrecognized')}
    facts.update(language_present=bool(tree['language']), all_pages_indexed=tree['indexed_pages'] == tree['pages'],
                 descriptions_match=not labels['unmatched_object_ids'], table_grids_match=grid['all_grids_match'])
    for k in bools:
        if k in spec:
            require(flag(spec[k]) == facts[k], 'PDF tag expectation failed for '+k)
    if 'pages' in spec:
        require(num(spec['pages'],1,500,integer=True) == facts['pages'], 'unexpected tag page count')
    if 'language' in spec:
        require(string(spec['language'],limit=100) == tree['language'], 'unexpected document language')
    planned = spec.get('roles', {})
    require(isinstance(planned, dict), 'roles must be a count map')
    for k, count in planned.items():
        require(roles[string(k, limit=512)] == num(count,0,150000,integer=True), 'unexpected PDF role count')
    if 'sequence' in spec:
        seq = spec['sequence']
        require(isinstance(seq, list) and 1 <= len(seq) <= 150000, 'expect a nonempty sequence of roles')
        roles_in_order = iter(n['role'] for n in nodes)
        for k in seq:
            require(string(k,limit=512) in roles_in_order, 'expected structure subsequence missing')
    issues = []
    for k in ('marked','structure_tree','parent_tree','language_present','all_pages_indexed',
              'descriptions_match','table_grids_match'):
        if not facts[k]:
            issues.append(k)
    if tree['suspects'] or tree['unrecognized']:
        issues.append('inspect_structure_nodes')
    out = dict(ok=True, assertions=len(spec)-int('roles' in spec)+len(planned),
               **facts, nodes=len(nodes), roles=dict(sorted(roles.items())), descriptions=labels, tables=grid,
               actual_text_nodes=sum(bool(n.get('actual')) for n in nodes),
               scoped_header_cells=sum(n['role']=='TH' and bool(n.get('scope')) for n in nodes),
               language_nodes=sum(bool(n.get('language')) for n in nodes),
               pdf_sha256=tree.get('pdf_sha256'), review=issues,
               scope='Structure traversal and explicit assertions only. Check reading order and assistive technology independently.')
    if order:
        out['order'] = [dict(index=i, role=n['role'], parent=n['parent'], page=n['page'],
                             page_hint=hints[i], has_alt=bool(n.get('alt'))) for i,n in enumerate(nodes)]
    return out


def tags(document, pdf, expect=None, *, order=False):
    before = fingerprint(document.path)
    tree, = inspect_many([pdf])
    out = analyze(project(document), tree, expect, order=order)
    require(fingerprint(document.path)==before, 'document changed during tag inspection')
    out['source_sha256'] = before['sha256']
    return out
