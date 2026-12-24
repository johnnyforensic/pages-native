# SPDX-License-Identifier: MPL-2.0
"""Independent Pages controls for linked text, including native placeholder behavior."""
from .arrange import file
from pages_lab.read import project
from pages_lab.archive import Document
from pages_lab.util import require
from pages_lab.snapshot import fingerprint

def read(src):
    with Document(src) as d:return project(d)

def signature(m):
    def frame(k):
        o=m['objects'][k]
        return (o['pages'][0],o['box'],o['locked'],o['style_id'])
    return sorted([(t['number'],[frame(k) for k in t['frames']],
                    m['stories'][t['storage_id']]['text'],m['stories'][t['storage_id']]['runs'])
                   for t in m['threads'].values()],key=lambda v:v[0])


def checks():
    from tempfile import TemporaryDirectory
    from pathlib import Path
    from pages_lab.edit import edit
    story=read(file(336))['stories'][1732680]['text']
    opened={}
    positions=[[[65]],[[65,325]],[[65,325,72]],[[325,65,72]],[[325,65,72]],[[325,65,72]],
               [[65,72]],[[65],[72]],[[65,72]],[[72]],[]]
    for i,expected in enumerate(positions,325):
        src=file(i)
        m=read(src)
        threads=signature(m)
        require([[frame[1][0] for frame in t[1]] for t in threads]==expected,'thread order changed')
        require(len([s for s in m['stories'].values() if s['text']==story])==1,'thread duplicated or dropped')
        require(all(frame[2]==(i==329) for t in threads for frame in t[1]),'unexpected thread lock')
        if expected:require(threads[0][2]==story,'missing thread story')
        if i==332:require(threads[1][2]=='Type to enter text','unexpected new Pages placeholder')
        if i==335:
            require(any(m['stories'][o['storage_id']]['text']==story and o['pages']==[2]
                        for o in m['objects'].values()),'last box must retain the text')
        opened[str(i)]=dict(expected=expected,locked=i==329,sha256=fingerprint(src)['sha256'])
    with TemporaryDirectory() as td:
        for n,(source,target,ids) in enumerate([(336,325,[1732681]),(325,326,[1733006,1732685]),
              (326,327,[1733006,1733824,1732689]),(327,328,[1733824,1733006,1734507]),
              (328,329,True),(330,331,[1733006,1734507]),(333,334,[1737647])]):
            src=file(source)
            row=next(iter(read(src)['threads'].values()),{})
            spec={'operations':[{'op':'thread_lock' if ids is True else 'thread',
                    'storage':row.get('storage_id',1732680),'thread':row.get('id'),
                    'from':row.get('frames',[]),'to':ids}]}
            out=Path(td,f'thread-{n}.pages')
            edit(src,spec,out)
            # UI linking allocates new IDs. Compare its whole story and ordered frames,
            # separately from unlinked boxes, which Pages replaces with placeholders.
            require(signature(read(out))==signature(read(file(target))),'linked story or frames differ from Pages')
            opened[str(target)]['linked_content_replay']=source
    return opened

