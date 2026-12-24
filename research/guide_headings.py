# SPDX-License-Identifier: MPL-2.0
"""Opt-in update of public Apple guide navigation labels only.

The normal Pages tools never make network requests. This maintenance script reads
only public, validated Apple Pages guide URLs. No document paths, user information,
session cookies or local content are sent. It stores titles and navigation anchors,
not the articles, procedures or illustrations. Review before updating the index.
"""
from __future__ import annotations
from argparse import ArgumentParser
from html import unescape
import os,re
from pathlib import Path
from urllib.request import build_opener,HTTPRedirectHandler,Request
from urllib.error import HTTPError
from pages_lab.util import load,dump,require
from pages_lab.archive import write_new

PUBLIC=r'https://support[.]apple[.]com/guide/pages/[a-z0-9-]+/mac'
HEAD=r'<h([1-4])\b([^>]*)>(.*?)</h\1>'
ROOT=Path(__file__).resolve().parent.parent


class FixedGuide(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        require(re.fullmatch(PUBLIC,newurl),'guide redirect outside reviewed URL family')
        return super().redirect_request(req,fp,code,msg,headers,newurl)


def label(raw):
    text=' '.join(unescape(re.sub(r'<[^>]*>','',raw)).split())
    require(1<=len(text)<=320 and not any(c in text for c in '\t\n|<>'),'unexpected heading text')
    return text


def observe(html,version):
    found=re.search(r'product_version\s*:\s*"pages,\s*([0-9.]+)"',html,re.I)
    require(found and found[1]==version,'guide version has changed')
    titles=[]
    tasks=[]
    unknown=[]
    for m in re.finditer(HEAD,html,re.S):
        level,attrs,raw=m.groups()
        if 'ac-gf-label' in attrs:break
        if level=='1':
            titles.append(label(raw))
            continue
        if not titles:continue
        ref=re.search(r'aria-controls="aria-([A-Za-z0-9_-]+)"',attrs)
        if ref and 'class="Name"' in attrs:
            anchor=ref[1]
            require(f'id="{anchor}"' in html and f'id="aria-{anchor}"' in html,'task heading lacks matching anchor')
            tasks.append(dict(anchor=anchor,title=label(raw)))
        elif 'Name' in attrs:unknown.append(label(raw))
    require(len(titles)==1 and len({i['anchor'] for i in tasks})==len(tasks),'ambiguous task or page title')
    return dict(title=titles[0],tasks=tasks,additional_headings=unknown)


def retrieve(opener,topic,version):
    url=topic['source']
    require(re.fullmatch(PUBLIC,url),'unexpected guide path')
    req=Request(url,headers={'User-Agent':'Mozilla/5.0 (Macintosh) AppleWebKit/605.1.15 Safari/605.1.15',
                             'Accept-Language':'en-US,en;q=0.7'})
    with opener.open(req,timeout=30) as r:
        data=r.read(2_000_001)
        require(r.status==200 and len(data)<=2_000_000,'oversized or incomplete guide result')
        html=data.decode('utf-8')
    return dict(id=topic['id'],source=url,version=version,**observe(html,version))


def run(folder,*,fetch=False,selected=None):
    book=load(ROOT/'research/guide.json')
    require(folder.parent.resolve()==(ROOT/'scratch').resolve() and not folder.is_symlink(),
            'choose a private temporary subdirectory of scratch')
    folder.mkdir(exist_ok=True,mode=0o700)
    opener=build_opener(FixedGuide)
    valid=[]
    failed={}
    count=0
    for topic in book['topics']:
        name=topic['id']
        require(re.fullmatch(r'G[0-9]{2,3}',name),'invalid topic ID')
        if selected and name not in selected:continue
        dest=folder/f'{name}.json'
        try:
            if not dest.exists() and fetch:
                row=retrieve(opener,topic,book['version'])
                write_new(dest,dump(row))
            row=load(dest)
            require(row['id']==name and row['source']==topic['source'] and row['version']==book['version'],
                    'mismatched cached topic')
            valid.append(name)
            count+=len(row['tasks'])
            if len(valid)%20==0:print(len(valid),name,count,flush=True)
        except (OSError,ValueError,KeyError,UnicodeError) as e:
            failed[name]=type(e).__name__+' '+str(e)[:160]
            print(name,failed[name],flush=True)
            if isinstance(e,HTTPError) and e.code in (403,429):break
    print(dict(observed=len(valid),tasks=count,failed=len(failed)),flush=True)
    require(not failed,'review remaining guide navigation requests')


if __name__=='__main__':
    os.umask(0o077)
    p=ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('--fetch',action='store_true')
    p.add_argument('--topic',action='append')
    args=p.parse_args()
    run(args.folder,fetch=args.fetch,selected=args.topic)

