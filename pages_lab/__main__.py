# SPDX-License-Identifier: MPL-2.0
"""Local native Apple Pages reader, copy editor and author."""
from __future__ import annotations
import argparse
import os
from pathlib import Path
import sys
from zipfile import BadZipFile
import plistlib

from .archive import Document,write_new
from .check import structural,repacked
from .compare import compare
from .create import create,check_spec
from .edit import edit
from .graph import PINS,control
from .proof import proof
from .read import project,summary,outline,style,resource_map,STYLE_TYPES
from .resources import extract
from .snapshot import snapshot,fingerprint
from .util import load,dump,bindings,require


def parser():
    p=argparse.ArgumentParser(prog='python3 -m pages_lab',description=__doc__)
    commands=p.add_subparsers(dest='command',required=True,metavar='COMMAND')
    def command(name,help,*args,media=False):
        c=commands.add_parser(name,help=help,description=help)
        for key in args:c.add_argument(key,type=Path)
        if media:
            c.add_argument('--asset',action='append',default=[],metavar='NAME=PATH',
                           help='explicit local input, repeated for each referenced name')
        c.add_argument('-o','--output',type=Path,help='new report path, default stdout')
        return c
    c=command('capabilities','Search the Apple guide index and local coverage by words or ID')
    c.add_argument('query',nargs='*',help='all terms must match, e.g. charts, G165 or page number')
    c.add_argument('--preserve',choices=('model','opaque','outside'))
    from .capabilities import LEVELS,PHASES
    c.add_argument('--phase',choices=PHASES,help='operation to use for filtering')
    c.add_argument('--verification',choices=tuple(LEVELS),help='evidence level for the selected operation')
    c.add_argument('--tasks',action='store_true',help='search Apple task titles or anchors and return the scoped workflow evidence')
    c.add_argument('--gaps',action='store_true',help='show missing direct or native validation for this phase')
    c=command('fonts','Look up locally installed font descriptors by family, style or PostScript name')
    c.add_argument('query',nargs='*')
    c=command('font-check','Match projected style face names to local fonts and an optional PDF','source')
    c.add_argument('--pdf',type=Path)
    c.add_argument('--require',action='append',default=[],metavar='POSTSCRIPT')
    command('doctor','Check local runtime and pinned native controls')
    c=command('snapshot','Capture or verify exact bytes of a file or directory package','source','folder')
    c.add_argument('--verify',action='store_true')
    command('stage','Make a baseline and independent Work.pages copy for native use','source','folder')
    c=command('audit','Audit a closed staged work copy and verify original checksums','source','folder')
    c.add_argument('--expect',type=Path,help='specific path allowances and expected outcomes')
    command('review-check','Check an explicit native review decision or comment operation','source','destination','plan')
    command('summary','List structure and counts, omitting story text','source')
    c=command('inventory','Hash every member and native record, or show raw changes between files','source')
    c.add_argument('--against',type=Path,help='optional candidate to compare with this baseline')
    c=command('read','Project native content and objects into structured JSON','source')
    c.add_argument('--hash-media',action='store_true')
    c=command('diagnose','Locate page breaks, section artwork, drawing ownership and visible layout issues','source')
    c.add_argument('--pdf',type=Path,help='full Pages export for independent page observations')
    c.add_argument('--section-pages',type=int,nargs='+',metavar='PAGE',help='observed first physical page of each flow section')
    c.add_argument('--probe-page',type=int,metavar='PAGE',help='evaluate blank-layout-page preconditions in memory without editing')
    command('recipients','Inspect mail merge tags without returning any record values','source')
    c=command('merge-batch','Create or verify local editable copies from explicit records','source','plan','folder')
    c.add_argument('--csv',type=Path,help='explicit local UTF-8 data with recipient key headers')
    c.add_argument('--verify',action='store_true',help='replay each output and compare the existing manifest')
    command('equations','Inspect editable source, glyph styles, placement and rendering fingerprints','source')
    c=command('counts','Measure text by native storage or a selected UTF-16 range','source')
    c.add_argument('--reading',choices=['current','original','raw'],default='current')
    c.add_argument('--storage',metavar='body|ID')
    c.add_argument('--at',type=int)
    c.add_argument('--length',type=int)
    c.add_argument('--pdf',type=Path)
    command('running','Inspect section ownership and running header and footer fields','source')
    command('cells','Inspect native cell values, retained formats and predicted displays by A1 address','source')
    command('lists','Inspect list styles, restart values, levels, markers and registered styles','source')
    command('styles','List paragraph, character, list, layout and graphic style IDs','source')
    c=command('outline','Extract text, table scalars, notes and field placeholders','source')
    c.add_argument('--ids',action='store_true',help='include storage and drawing IDs')
    c.add_argument('--running',action='store_true',help='include nonempty header and footer slots')
    c.add_argument('--review',action='store_true',help='append revision ranges and comments')
    c.add_argument('--reading',choices=['current','original','raw'],default='current')
    c=command('assets','List resources or extract selected native members without following locators','source')
    c.add_argument('--extract',type=Path,metavar='NEW_FOLDER')
    g=c.add_mutually_exclusive_group()
    g.add_argument('--id',action='append',type=int,help='one local resource ID, repeatable')
    g.add_argument('--all',action='store_true',help='extract all materialized resources')
    c=command('check','Test package structure or replay creation against a JSON spec','source',media=True)
    c.add_argument('--spec',type=Path)
    c=command('package','Write a new single file or folder and prove every record and resource','source','destination')
    c.add_argument('--as',dest='format',choices=('single','package','folder'),required=True,
                   help='ZIP, folder with Index.zip, or folder with loose Index files')
    c.add_argument('--compact',action='store_true',help='use lossless Snappy copies only when smaller')
    c.add_argument('--smaller',action='store_true',help='require a smaller content byte total before publication')
    command('repack','Re-encode IWA streams to a new ZIP and compare every record','source','destination')
    command('create','Author an editable native document from a local JSON composition','spec','destination',media=True)
    command('edit','Make preconditioned edits and publish a new verified document','source','patch','destination',media=True)
    c=command('compare','Compare a repack, exact edit replay, or modeled content after native save',
              'source','destination',media=True)
    c.add_argument('--patch',type=Path,help='expected edit operations')
    c.add_argument('--native',action='store_true',help='compare modeled semantics after an Apple Pages save')
    c=command('proof','Check an Apple Pages PDF export against the document and a layout plan','source','pdf')
    c.add_argument('--expect',type=Path,help='JSON page count, markers and color samples')
    c.add_argument('--render',type=Path,metavar='NEW_FOLDER',help='render each PDF page privately to PNG')
    c.add_argument('--scale',type=int,choices=(1,2,3),default=1,help='raster pixels per point')
    c.add_argument('--reference',type=Path,help='compare against this PDF, pixel for pixel outside specified boxes')
    c=command('check-export','Check supplementary EPUB, DOCX, TXT, RTF, RTFD, page image or legacy XML exports','source','export')
    c.add_argument('--expect',type=Path,help='file type, metadata, content and structure assertions')
    c=command('tags','Inspect local PDF tags and compare object descriptions and table headers','source','pdf')
    c.add_argument('--expect',type=Path,help='required tags, sequence and structure properties')
    c.add_argument('--order',action='store_true',help='return tag preorder without the label text')
    return p


def doctor():
    import platform
    from importlib.util import find_spec
    from .graph import CONTROLS
    controls={}
    unavailable=[]
    for name in PINS:
        if name in {'90-mathml.pages','971-math-floating.pages'} and not (CONTROLS/name).exists():
            unavailable.append(name)
            continue
        with control(name) as d:
            controls[name]=structural(d)['records']
    path=Path('/Applications/Pages Creator Studio.app/Contents/Info.plist')
    if not path.exists():path=Path('/Applications/Pages.app/Contents/Info.plist')
    with path.open('rb') as f:
        app=plistlib.load(f)
    return dict(python=platform.python_version(),macOS=platform.mac_ver()[0],
                pages=app.get('CFBundleShortVersionString'),build=app.get('CFBundleVersion'),
                pillow=find_spec('PIL') is not None,xcrun=Path('/usr/bin/xcrun').is_file(),pins=controls,
                optional_equation_controls_unavailable=unavailable)


def run(a):
    op=a.command
    media=bindings(getattr(a,'asset',[]))
    if op=='doctor':return doctor()
    if op=='fonts':
        from .fonts import lookup
        return lookup(' '.join(a.query))
    if op=='capabilities':
        from .capabilities import lookup,tasks
        return (tasks if a.tasks else lookup)(' '.join(a.query),a.preserve,phase=a.phase,verification=a.verification,gaps=a.gaps)
    if op=='merge-batch':
        from .mail_merge import run as batch
        return batch(a.source,load(a.plan),a.folder,a.csv,a.verify)
    if op=='review-check':
        from .review_check import check_review
        return check_review(a.source,a.destination,load(a.plan))
    if op=='inventory':
        from .inventory import inventory
        return inventory(a.source,a.against)
    if op=='snapshot':return snapshot(a.source,a.folder,verify=a.verify)
    if op in ('stage','audit'):
        from .native import stage,audit
        return stage(a.source,a.folder) if op=='stage' else audit(a.source,a.folder,load(a.expect) if a.expect else None)
    if op=='package':
        from .packing import package
        return package(a.source,a.destination,a.format,compact=a.compact,smaller=a.smaller)
    if op=='create':return create(load(a.spec),a.destination,media)
    if op=='edit':return edit(a.source,load(a.patch),a.destination,media)
    if op=='compare':return compare(a.source,a.destination,load(a.patch) if a.patch else None,media,
                                     native_save=a.native)
    with Document(a.source) as d:
        if op=='font-check':
            from .fonts import check as font_check
            return font_check(d,a.pdf,a.require)
        if op=='summary':return {**summary(d),'source_sha256':fingerprint(a.source)['sha256']}
        if op=='read':return project(d,a.hash_media)
        if op=='diagnose':
            from .diagnose import diagnose
            return diagnose(d,a.pdf,a.section_pages,a.probe_page)
        if op=='recipients':
            from .forms import inventory as recipient_fields
            return dict(source_sha256=fingerprint(a.source)['sha256'],**recipient_fields(d))
        if op=='equations':
            from .equations import catalog
            return dict(source_sha256=fingerprint(a.source)['sha256'],**catalog(d))
        if op=='counts':
            from .counts import statistics
            return statistics(d,a.storage,a.at,a.length,a.reading,a.pdf)
        if op=='running':
            from .running import inventory as running
            return running(d)
        if op=='cells':
            from .cell_display import inventory as cell_details
            return cell_details(d)
        if op=='lists':
            from .lists import inventory as list_details
            return list_details(d)
        if op=='styles':
            return {i:style(d,i) for i,r in sorted(d.objects.items()) if r.kind in STYLE_TYPES}
        if op=='outline':
            return outline(d,reading=a.reading,include_review=a.review,show_ids=a.ids,
                           include_hf=a.running).encode('utf8')
        if op=='assets':
            if a.extract:
                require(a.id or a.all,'choose --id NUMBER or --all')
                return extract(d,a.extract,a.id)
            require(not a.id and not a.all,'--id and --all require --extract')
            return resource_map(d,True)
        if op=='check':
            if a.spec:return check_spec(d,load(a.spec),media)
            require(not media,'--asset requires --spec')
            return structural(d)
        if op=='repack':
            before=fingerprint(a.source)
            structural(d)
            def validate(out):
                result=repacked(d,out)
                require(before==fingerprint(a.source),'input changed before publication')
                return result
            result=d.save(a.destination,reencode=True,validate=validate)
            return {**result,'exact_logical_repack':True}
        if op=='check-export':
            from .exports import check_export
            return check_export(d,a.export,load(a.expect) if a.expect else None)
        if op=='tags':
            from .tags import tags
            return tags(d,a.pdf,load(a.expect) if a.expect else None,order=a.order)
        if op=='proof':
            return proof(d,a.pdf,load(a.expect) if a.expect else None,
                         render=a.render,reference=a.reference,scale=a.scale)
    raise RuntimeError('unhandled command')


def main():
    os.umask(0o077)
    a=parser().parse_args()
    try:
        if a.output:
            require(not a.output.exists() and not a.output.is_symlink() and a.output.parent.is_dir(),
                    'choose a fresh report path in an existing folder')
            require(a.output.suffix.lower() not in ('.pages','.key','.numbers','.template','.pdf'),
                    'use a text or JSON suffix for reports')
        result=run(a)
        data=result if isinstance(result,bytes) else dump(result)
        if a.output:write_new(a.output,data)
        else:sys.stdout.buffer.write(data)
        return int(isinstance(result,dict) and result.get('ok') is False)
    except (BadZipFile,OSError,ValueError,UnicodeError,KeyError,TypeError,IndexError,
            OverflowError,NotImplementedError,plistlib.InvalidFileException) as exc:
        print('Pages Lab:',str(exc) or type(exc).__name__,file=sys.stderr)
        return 2


if __name__=='__main__':
    sys.exit(main())

