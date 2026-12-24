# SPDX-License-Identifier: MPL-2.0
"""Searchable capability records linked to Apple's Pages for Mac guide.

The TSV is authoritative. FEATURES.md is a rendering, never an input.
"""
from __future__ import annotations
import csv
import re
from pathlib import Path
from .util import require,load

HERE=Path(__file__).resolve().parent.parent
GROUPS=[(28,'Introduction and version'),(34,'Document lifecycle'),(44,'Navigation and accessibility'),
        (56,'Assistant and integrations'),(58,'Text, fields and languages'),
        (75,'Typography and styles'),(95,'Paragraphs and text layout'),
        (104,'Pages, sections and templates'),(122,'Images, drawings and media'),
        (137,'Positioning and visual effects'),(148,'Tables and calculations'),(167,'Charts'),
        (176,'Writing and review'),(186,'Sharing and collaboration'),
        (197,'Export, storage and protection'),(210,'Troubleshooting and keys')]
KEEP={'model':'Modeled subset plus exact untouched records',
      'opaque':'Preserve unmodified raw data, review natively',
      'outside':'App, account, device or output state'}
PHASES=('read','create','edit')
LEVELS={
    'matched':'An independent native change or reference matched a bounded check',
    'rendered':'Opened in Pages and checked a native export for the named subset',
    'captured':'Feature in an app save or a controlled native change inspected locally',
    'local':'Structural check only, including archive and unit tests',
    'seen':'Menu, control or interface observed only',
    'untested':'No feature-specific test for this operation',
    'excluded':'Not exercised under the local-only scope or available infrastructure',
    'na':'No corresponding operation in this row',
}
CHECKS=[phase+'_check' for phase in PHASES]
FIELDS=['id','topic','read','create','edit','preserve','evidence','route']+CHECKS


def index():
    guide=load(HERE/'research/guide.json')
    links={int(v['id'][1:]):v['source'] for v in guide['topics']}
    require(set(links)==set(range(28,216)) and len(guide['topics'])==188,'guide inventory mismatch')
    require(all(u.startswith('https://support.apple.com/guide/pages/') and u.endswith('/mac')
                for u in links.values()),'unexpected guide URL')
    rows=[]
    ids=set()
    with (HERE/'research/features.tsv').open(encoding='utf-8',newline='') as stream:
        reader=csv.DictReader(stream,delimiter='\t',quoting=csv.QUOTE_NONE)
        require(reader.fieldnames==FIELDS,'unexpected feature columns')
        for row in reader:
            require(not (set(row)-set(FIELDS)) and all(v and v.strip()==v and '|' not in v for v in row.values()),
                    'incomplete feature entry')
            key=row['id']
            match=re.fullmatch(r'G(\d+)[a-z]*',key)
            require(match and key not in ids and row['preserve'] in KEEP,'duplicate or invalid entry '+key)
            require(all(row[p] in LEVELS for p in CHECKS),'invalid check for '+key)
            num=int(match[1])
            require(num in links,'unknown guide topic')
            ids.add(key)
            row.update(group=next(label for k,label in reversed(GROUPS) if num>=k),
                       source=links[num],guide='G'+str(num))
            rows.append(row)
    require({'G'+str(k) for k in links}<=ids,'missing guide coverage')
    by_id={row['id']:row for row in rows}
    anchors=set()
    for topic in guide['topics']:
        key=topic['id']
        require(re.fullmatch(r'https://support[.]apple[.]com/guide/pages/[a-z0-9-]+/mac',topic['source']),
                'invalid guide source')
        tasks=topic['tasks']
        related=[r for r in rows if r['guide']==key]
        sections=topic.get('sections',[])
        require(all(isinstance(s,str) and 0<len(s)<=320 and not any(c in s for c in '\r\n\t|<>[]')
                    for s in [topic['title'],*sections,*(t['title'] for t in tasks)]),'invalid navigation heading')
        for row in related:
            row.update(article=topic['title'],guide_sections=sections,guide_tasks=[])
        for task in tasks:
            aid=task['anchor']
            require(re.fullmatch('[A-Za-z0-9_-]{3,96}',aid) and aid not in anchors,'invalid task anchor')
            anchors.add(aid)
            refs=task['workflows']
            require(refs and len(refs)==len(set(refs)) and all(k in by_id and by_id[k]['guide']==key for k in refs),
                    'task linked to wrong topic')
            for rid in refs:
                by_id[rid]['guide_tasks'].append(dict(title=task['title'],anchor=aid,source=topic['source']+'#'+aid))
        require(not tasks or all(row['guide_tasks'] for row in related),'unlinked workflow for '+key)
    return guide,rows


def terms(r):
    keys=[v for k,v in r.items() if isinstance(v,str) and k!='source']
    return ' '.join([*keys,*r['guide_sections'],*(t['title']+' '+t['anchor'] for t in r['guide_tasks'])]).casefold()


def tasks(query='',preserve=None,*,phase=None,verification=None,gaps=False):
    """Return an index of guide tasks with the related, independently scoped results."""
    g,rows=index()
    words=query.casefold().split()
    ids=[w for w in words if re.fullmatch('g[0-9]+[a-z]*',w)]
    result=lookup(' '.join(ids),preserve,phase=phase,verification=verification,gaps=gaps)
    matching={row['id'] for row in result['results']}
    sub=[]
    requested=set()
    for topic in g['topics']:
        group=[r['id'] for r in rows if r['guide']==topic['id']]
        items=topic['tasks'] or [dict(title=topic['title'],anchor=None,workflows=group)]
        for t in items:
            relevant=[k for k in t['workflows'] if k in matching]
            if not relevant:continue
            text=' '.join([topic['title'],t['title'],t['anchor'] or '',*topic.get('sections',[])]).casefold()
            if not all(w in text for w in words if w not in ids):continue
            requested.update(relevant)
            sub.append(dict(guide=topic['id'],title=t['title'],anchor=t['anchor'],
                            source=topic['source']+('#'+t['anchor'] if t['anchor'] else ''),workflows=relevant))
    summary={k:result[k] for k in ('platform','guide_version','checked','guide_topics','guide_tasks','entries')}
    return dict(**summary,matched=len(sub),tasks=sub,
                workflows={r['id']:{k:r[k] for k in FIELDS[1:]} for r in rows if r['id'] in requested},
                note='A task link is navigation. Apply each check only to its named evidence and verify the exact action on a copy.')


def lookup(query='',preserve=None,*,phase=None,verification=None,gaps=False):
    from collections import Counter
    require(phase is None or phase in PHASES,'unknown phase')
    require(verification is None or verification in LEVELS,'unknown verification')
    guide,rows=index()
    words=query.casefold().split()
    def selected(r):
        if preserve and r['preserve']!=preserve:return False
        phases=[phase] if phase else PHASES
        if not any((not verification or r[k+'_check']==verification) and
                   (not gaps or r[k]=='-' or r[k+'_check'] in ('untested','seen','excluded','local'))
                   for k in phases):return False
        view=terms(r)
        return all((w==r['id'].casefold() or w==r['guide'].casefold())
                   if re.fullmatch('g[0-9]+[a-z]*',w) else w in view for w in words)
    filtered=[row for row in rows if selected(row)]
    return dict(platform=guide['platform'],guide_version=guide['version'],guide_index=guide['index'],
                checked=guide['retrieved_utc'],guide_topics=len(guide['topics']),entries=len(rows),
                guide_tasks=sum(len(t['tasks']) for t in guide['topics']),
                matched=len(filtered),legend={'-':'No direct implementation','~':'Not applicable',**KEEP},
                verification=LEVELS,
                breakdown={k:dict(Counter(r[k+'_check'] for r in filtered)) for k in PHASES},
                results=filtered)


def guide_links(row):
    links=[f"[{t['title']}]({t['source']})" for t in row['guide_tasks']]
    return '<br>'.join(links) if links else row['article']


def markdown():
    result=lookup()
    intro=f"""# Apple Pages feature matrix

This index covers {result['guide_topics']} topics in the [Pages {result['guide_version']} User Guide for Mac]({result['guide_index']}) and {result['entries']} distinct workflow entries. It reflects the installation tested on {result['checked']}. Each ID links to its Apple topic. Additional letters separate operations with different support. The last column connects {result['guide_tasks']} named tasks to related workflows. For articles without subheadings the article title stands in. Links are navigation only. Only the specific evidence listed for each workflow has been tested.

Read **Evidence** narrowly. A control number refers to an immutable native capture in `research/controls`. Names refer to the local examples, diagnostic cases and proofs described in [the test report](REPORT.md). A native menu sighting does not confirm a successful operation. Guide-only actions have no live test claim. Excluded actions require separate authority, infrastructure, devices or account access. The native route gives a procedure or a boundary. It does not promise unattended control.

**Read**, **Create** and **Edit** describe the local implementation or a named Pages action. The label below each operation gives the strongest check for the **specific subset** in Evidence. A native control may exist even when the direct operation is absent. It does not establish automated coverage for other variations. An independent check may be structural, numerical or visual. See Evidence for the distinction.

{chr(10).join('- **'+k+'** means '+v[0].lower()+v[1:]+'.' for k,v in LEVELS.items())}

Read, create and edit are assessed separately. A dash means no direct implementation. A tilde means the operation is not applicable. For features with no direct operation, follow [the native workflow](NATIVE.md) on a verified copy. Recheck the inspector, save, reopen, audit, and inspect the rendered result.

**Preservation** has three meanings.

- **model** includes a semantic check of the named subset plus byte verification of untouched records on direct edits.
- **opaque** means keep the original record or member unchanged. If the operation touches a related object or the parser refuses it, use the app and inspect manually.
- **outside** covers settings, devices, accounts and actions beyond the source archive.

All baseline snapshots preserve source bytes. Direct output regenerates document identity and removes obsolete previews. Any app save can rewrite or remove unrelated data. No row promises universal retention. Compare changes using [the verification procedure](VERIFY.md).

Search locally with `python3 -m pages_lab capabilities "footnote"` or `python3 -m pages_lab capabilities G197`. Filter by phase and evidence with `python3 -m pages_lab capabilities --phase edit --verification matched` or `python3 -m pages_lab capabilities --phase create --gaps`. Find a named guide task with `python3 -m pages_lab capabilities --tasks "add an image to a header"`. The [offline guide](FEATURES.html) includes the same operation filters. The source of this generated view is `research/features.tsv`, paired with `research/guide.json`. Update the source and run `python3 -m research.matrix` after new tests.

## Contents
"""
    def anchor(g):return re.sub('[^a-z0-9 ]','',g.lower()).replace(' ','-')
    out=[intro]+[f'- [{g}](#{anchor(g)})' for _,g in GROUPS]
    for _,group in GROUPS:
        out.extend(['',f'## {group}','','| Guide | Capability | Read | Create | Edit | Preservation | Evidence | Native route or boundary | Related Apple instructions |',
                    '|---|---|---|---|---|---|---|---|---|'])
        for row in result['results']:
            if row['group']!=group:continue
            values=[f"[{row['id']}]({row['source']})",row['topic']]
            values.extend(row[k].replace('~','∼')+'<br>**'+row[k+'_check']+'**' for k in PHASES)
            values.extend(row[k] for k in ('preserve','evidence','route'))
            out.append('| '+' | '.join([*values,guide_links(row)])+' |')
    return '\n'.join(out)+'\n'

