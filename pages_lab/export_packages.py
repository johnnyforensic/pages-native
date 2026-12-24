# SPDX-License-Identifier: MPL-2.0
"""Bounded ZIP/XML inspection of supplementary exports. Never execute or fetch content."""
from __future__ import annotations
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit, unquote
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_STORED
import io
import gzip
import re

from .archive import _zip_index, _package_index
from .snapshot import regular
from .export_rtf import FormattedText
from .util import require
from .wire import FormatError

XML_LIMIT=16*1024**2


@contextmanager
def members(path):
    if path.is_file():
        with regular(path) as f, ZipFile(f) as z:
            index=_zip_index(z)
            def read(name):
                require(name in index and index[name].file_size<=XML_LIMIT,'missing or oversized export part')
                return z.read(index[name])
            yield index,read
    else:
        index=_package_index(path)
        def read(name):
            require(name in index and index[name].resolve().is_relative_to(path.resolve()),
                    'missing or changed package member')
            with regular(index[name]) as f:
                data=f.read(XML_LIMIT+1)
                require(len(data)<=XML_LIMIT,'oversized export part')
                return data
        yield index,read


def target(base,uri):
    """Resolve a local reference against an archive member. Do not open it."""
    require(isinstance(uri,str) and 0<len(uri)<=8192,'bad export relationship')
    parts=urlsplit(uri)
    require(not parts.netloc and not parts.scheme and not parts.query,'unexpected external relationship')
    decoded=unquote(parts.path, errors='strict')
    require('\\' not in decoded and ':' not in decoded and '\x00' not in decoded,'unsafe export relationship')
    if not decoded:return base
    stack=[] if decoded.startswith('/') or not base else base.split('/')[:-1]
    for part in decoded.split('/'):
        if part in ('','.'):continue
        if part=='..':
            require(stack,'relationship escapes export')
            stack.pop()
        else:
            stack.append(part)
    require(stack,'empty export target')
    return '/'.join(stack)


def local(tag):return tag.split('}')[-1]


def parse(raw):
    require(len(raw)<=XML_LIMIT and b'\x00' not in raw,'require UTF-8 XML up to 16 MiB')
    # Allow the simple HTML5 declaration. No DTDs, custom entities or XInclude loading.
    decoded=raw.decode('utf-8-sig')
    decoded=re.sub(r'<!DOCTYPE\s+html\s*>','',decoded,flags=re.I,count=1)
    require(not re.search(r'<!\s*(?:DOCTYPE|ENTITY)',decoded,re.I),'unsupported XML declaration')
    try:
        tree=ET.fromstring(decoded)
    except ET.ParseError as e:
        raise FormatError('invalid XML in export') from e
    todo=[(tree,0)]
    count=0
    while todo:
        current,level=todo.pop()
        count+=1
        require(count<=500000 and level<=128,'export XML complexity limit')
        todo.extend((child,level+1) for child in current)
    return tree


def loader(index,read):
    total=0
    def xml(name):
        nonlocal total
        require(name in index,'missing export part')
        data=read(name)
        total+=len(data)
        require(total<=128*1024**2,'total XML processing limit')
        return parse(data)
    return xml


def html_text(node,separate=False):
    def walk(item):
        tag=local(item.tag)
        if tag in ('script','style','head','noscript'):return
        if separate and tag in ('sup','sub'):yield ' '
        if item.text:yield item.text
        for child in item:
            yield from walk(child)
            if child.tail:yield child.tail
        if separate and tag in ('sup','sub'):yield ' '
        if tag in ('p','div','br','td','th','li','h1','h2','h3','h4','h5','h6','tr','section','aside','nav'):
            yield '\n'
    return ''.join(walk(node))


def epub(index,read):
    info=index.get('mimetype')
    require(info is not None and next(iter(index))=='mimetype' and getattr(info,'compress_type',None)==ZIP_STORED
            and read('mimetype')==b'application/epub+zip','invalid EPUB mimetype or ordering')
    xml=loader(index,read)
    container=xml('META-INF/container.xml')
    roots=[n.get('full-path') for n in container.iter() if local(n.tag)=='rootfile']
    require(len(roots)==1,'expected one EPUB package')
    opf=target('',roots[0])
    protected=set()
    if 'META-INF/encryption.xml' in index:
        # Leave protected entries opaque. Never transform or decrypt fonts or book content.
        for n in xml('META-INF/encryption.xml').iter():
            if local(n.tag)=='CipherReference':protected.add(target('',n.get('URI')))
        require(protected and protected<=set(index) and opf not in protected,'protected or ambiguous EPUB')
    package=xml(opf)
    require(local(package.tag)=='package','invalid EPUB root')
    sections={local(n.tag):n for n in package}
    require({'manifest','metadata','spine'}<=sections.keys(),'incomplete EPUB package')
    props={}
    for node in sections['metadata']:
        name=local(node.tag)
        value=''.join(node.itertext()).strip()
        if name=='meta':
            name=node.get('property',node.get('name',''))
            value=node.get('content',value)
        if name and value:props.setdefault(name,[]).append(value)
    manifest={}
    for n in sections['manifest']:
        if local(n.tag)!='item':continue
        key=n.get('id')
        require(key and key not in manifest,'duplicate or missing EPUB identifier')
        path=target(opf,n.get('href'))
        require(path in index,'missing EPUB resource')
        manifest[key]=(path,n.get('media-type',''),set(n.get('properties','').split()))
    spine=[]
    for ref in sections['spine']:
        if local(ref.tag)!='itemref':continue
        key=ref.get('idref')
        require(key in manifest,'unresolved EPUB spine item')
        spine.append(manifest[key][0])
    require(0<len(spine)<=2000,'unexpected EPUB spine length')
    nav={path for path,typ,flags in manifest.values() if 'nav' in flags or typ=='application/x-dtbncx+xml'}
    cover={path for path,typ,flags in manifest.values() if 'cover-image' in flags}
    for key in props.get('cover',[]):
        require(key in manifest,'unknown EPUB cover')
        cover.add(manifest[key][0])
    layout=props.get('rendition:layout',['reflowable'])[0]
    require(layout in ('pre-paginated','reflowable'),'unsupported EPUB layout')
    facts=dict(spine=len(spine),manifest=len(manifest),cover=bool(cover),navigation_files=len(nav),
               layout='fixed' if layout=='pre-paginated' else layout,
               embedded_fonts=sum(bool(re.search(r'(?i)\.(?:ttf|otf|woff2?)$',path)) or typ.startswith('font/')
                                  for path,typ,flags in manifest.values()),
               protected_parts=len(protected),
               images=sum(typ.startswith('image/') for path,typ,flags in manifest.values()),
               scripts=sum('scripted' in flags for path,typ,flags in manifest.values()))
    text=[]
    boundaries=[]
    anchors=set()
    refs=set()
    counts=Counter()
    require(len(set(spine))==len(spine),'repeated EPUB spine document needs separate inspection')
    reading=set(spine)
    linked=reading|nav
    for path in dict.fromkeys([*spine,*sorted(nav)]):
        require(path not in protected,'protected EPUB text left untouched')
        root=xml(path)
        if path in reading:
            require(local(root.tag) in ('html','svg'),'unexpected EPUB reading document')
            page=html_text(root)
            text.append(page)
            boundaries.append(html_text(root,True))
            if not page.strip():counts['nontext_spine_items']+=1
        for n in root.iter():
            tag=local(n.tag)
            if n.get('id'):anchors.add((path,n.get('id')))
            if tag in ('sup','sub'):counts[tag]+=1
            if tag=='a':counts['links']+=1
            if tag in ('navPoint','a') and path in nav:counts['navigation_links']+=1
            if tag=='table':counts['tables']+=1
            if tag=='img' and n.get('alt','').strip():counts['image_descriptions']+=1
            if tag=='meta' and n.get('name')=='viewport':counts['viewports']+=1
            if tag=='nav' and 'toc' in n.get('{http://www.idpf.org/2007/ops}type','').split():counts['contents']+=1
            for attr in ('href','src','{http://www.w3.org/1999/xlink}href'):
                uri=n.get(attr)
                if not uri:continue
                parsed=urlsplit(uri)
                if parsed.scheme or parsed.netloc:
                    counts['external_references']+=1
                else:
                    dest=target(path,uri)
                    require(dest in index,'missing local EPUB link')
                    if parsed.fragment and dest in linked:
                        refs.add((dest,unquote(parsed.fragment,errors='strict')))
    facts.update(superscripts=counts['sup'],subscripts=counts['sub'],
                 nontext_spine_items=counts['nontext_spine_items'],
                 referenced_fragments=len(refs),unresolved_fragments=len(refs-anchors))
    for k in ('links','navigation_links','tables','image_descriptions','viewports','contents','external_references'):
        facts[k]=counts[k]
    return facts,FormattedText('\n'.join(text),'\n'.join(boundaries)),{k:props.get(k,[]) for k in (
        'title','creator','language','subject','rendition:spread','identifier')}


W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'


def docx(index,read):
    xml=loader(index,read)
    require(local(xml('[Content_Types].xml').tag)=='Types','invalid DOCX content types')
    main=[]
    external=0
    relations={}
    for path in index:
        if not path.endswith('.rels'):continue
        prefix,sep,name=path.rpartition('_rels/')
        require(sep and ('/' not in name),'unexpected relationship location')
        base=prefix+name[:-5]
        require(base=='' or base in index,'missing relationship owner')
        require(base not in relations,'duplicate relationship collection')
        rels=relations[base]={}
        for r in xml(path):
            key=r.get('Id')
            require(key and key not in rels and r.get('Target'),'bad DOCX relationship')
            if r.get('TargetMode')=='External':
                external+=1
                rels[key]=None
                continue
            dest=target(base,r.get('Target'))
            require(dest in index,'missing internal DOCX relationship')
            rels[key]=dest
            if base=='' and r.get('Type','').endswith('/officeDocument'):
                main.append(dest)
    require(len(main)==1,'expected one main DOCX part')
    root=xml(main[0])
    require(root.tag=='{'+W+'}document','expected a WordprocessingML document')
    for node in root.iter():
        for name,value in node.attrib.items():
            if name.startswith('{'+R+'}'):
                require(value in relations.get(main[0],{}),'unknown main document relationship')
    counts=Counter(local(n.tag) for n in root.iter() if n.tag.startswith('{'+W+'}'))
    facts={k:counts[v] for k,v in dict(paragraphs='p',tables='tbl',cells='tc',sections='sectPr',
        links='hyperlink',drawings='drawing',textboxes='txbxContent',insertions='ins',deletions='del',
        bookmarks='bookmarkStart',footnote_refs='footnoteReference',endnote_refs='endnoteReference',
        comment_refs='commentReference',equations='oMath').items()}
    facts.update(equations=sum(local(n.tag)=='oMath' for n in root.iter()),
                 external_references=external,
                 image_descriptions=sum(local(n.tag)=='docPr' and bool(n.get('descr')) for n in root.iter()),
                 headers=sum(bool(re.fullmatch(r'word/header\d*\.xml',p)) for p in index),
                 footers=sum(bool(re.fullmatch(r'word/footer\d*\.xml',p)) for p in index),
                 styles='word/styles.xml' in index,numbering='word/numbering.xml' in index,
                 images=sum(p.startswith('word/media/') for p in index))
    for part,item,attr in [('comments','comment',None),('footnotes','footnote','type'),('endnotes','endnote','type')]:
        path='word/'+part+'.xml'
        facts[part]=sum(local(n.tag)==item and (not attr or n.get('{'+W+'}type','normal')=='normal')
                        for n in xml(path).iter()) if path in index else 0
    text=[]
    for n in root.iter():
        if n.tag=='{'+W+'}t':text.append(n.text or '')
        elif n.tag in ('{'+W+'}p','{'+W+'}br','{'+W+'}tab','{'+W+'}cr'):text.append('\n')
    meta={}
    if 'docProps/core.xml' in index:
        for n in xml('docProps/core.xml'):
            if local(n.tag) in ('title','creator','language','subject') and n.text:
                meta.setdefault(local(n.tag),[]).append(n.text)
    return facts,''.join(text),meta


def legacy(index,read):
    names=set(index)&{'index.xml','index.xml.gz'}
    require(len(names)==1 and 'Index/Document.iwa' not in index and 'Index.zip' not in index,
            'expected a legacy XML package')
    data=read(next(iter(names)))
    if 'index.xml.gz' in names:
        with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
            data=stream.read(XML_LIMIT+1)
    root=parse(data)
    require(root.tag in {'{http://developer.apple.com/namespaces/sl}document',
                         '{http://developer.apple.com/namespaces/sf}document'},'unexpected legacy document type')
    sf='{http://developer.apple.com/namespaces/sf}'
    storages=list(root.iter(sf+'text-storage'))
    bodies=[n for n in root if n.tag==sf+'text-storage' and n.get(sf+'kind')=='body']
    facts=dict(xml_index=True,compressed_index='index.xml.gz' in names,members=len(index),
               storages=len(storages),body_storages=len(bodies),
               tables=sum(1 for _ in root.iter(sf+'tabular-model')),
               textboxes=sum(n.get(sf+'kind')=='textbox' for n in storages),
               footnote_storages=sum(n.get(sf+'kind')=='footnote' for n in storages))
    if len(bodies)!=1:return facts,None,{}
    body=bodies[0].find(sf+'text-body')
    if body is None:return facts,None,{}
    counts=Counter(local(n.tag) for n in body.iter() if n.tag.startswith(sf))
    facts.update(paragraphs=counts['p'],sections=counts['section'],page_starts=counts['page-start'],
                 links=counts['link'],footnote_refs=counts['footnote'],attachments=counts['attachment-ref'])
    def visible(node):
        if node.tag in (sf+'br',sf+'pgbr',sf+'sectbr',sf+'contbr',sf+'tab',sf+'attachment-ref'):
            yield '\n'
            return
        if node.tag in (sf+'text-storage',sf+'footnote',sf+'annotation',sf+'attachments'):return
        if node.text:yield node.text
        for child in node:
            yield from visible(child)
            if child.tail:yield child.tail
        if node.tag==sf+'p':yield '\n'
    return facts,''.join(visible(body)),{}
