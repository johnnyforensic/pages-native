# SPDX-License-Identifier: MPL-2.0
"""Navigation edits compared to paired saves from the native Mac app."""
from pathlib import Path
from tempfile import TemporaryDirectory
from .arrange import file
from pages_lab.archive import Document
from pages_lab.compare import compare
from pages_lab.edit import edit
from pages_lab.read import project
from pages_lab.snapshot import fingerprint
from pages_lab.util import require


def simple_pages(src):
    with Document(src) as d:
        m=project(d)
        out=[]
        stories=set()
        for page,s in enumerate(m['sections'],1):
            items=[]
            for oid in m['fixed_pages'].get(page,[]):
                o=m['objects'][oid]
                sku={k:v for k,v in o.items() if k not in ('id','storage_id')}
                sid=o['storage_id']
                require(sid not in stories,'shared text between distinct boxes')
                stories.add(sid)
                story=m['stories'][sid]
                runs=story['runs']
                runs.pop('language',None)
                for link in runs.get('field',[]):
                    require(link['field']=='placeholder','unexpected field')
                    link.pop('ref')
                items.append([sku,story['text'],runs])
            out.append([{k:v for k,v in s.items() if k not in ('id','variants')},items])
        return out


def checks():
    result={}
    def expect(a,b,op,scope='semantics'):
        key=f'{a}-{b}-{op["op"]}'
        src=file(a)
        expected=file(b)
        spec=dict(source_sha256=fingerprint(src)['sha256'],operations=[op])
        with TemporaryDirectory() as tmp:
            out=Path(tmp)/'edited.pages'
            info=edit(src,spec,out)
            require(info['replay'] and not info['warnings'],'unexpected navigation replay warning')
            if scope=='semantics':
                report=(compare(src,expected,spec,native_save=True) if op['op']=='running' else
                        compare(out,expected,native_save=True))
                require(report['ok'],'navigation mismatch in '+key)
            elif scope=='layout, template, independent text and prompt ranges':
                require(simple_pages(out)==simple_pages(expected),'template page mismatch in '+key)
            else:
                require(scope=='body excluding the one new jump ID','unexpected scope')
                def normalized(p):
                    with Document(p) as d:
                        story=project(d)['stories'][d.body(1).rid(4)]
                        fields=story['runs']['field']
                        require(len(fields)==3 and fields[1]['field']=='jump','expected one internal link')
                        fields[1].pop('ref')
                        return story
                require(normalized(out)==normalized(expected),'new jump differs')
            result[key]={'compared':scope,'replay':True,'records':info['records']}
    for a,at,br in ((21,55,'page'),(28,117,'column')):
        for i,j,x,y in [(a,a+1,'none',br),(a+1,a,br,'none')]:
            expect(i,j,{'op':'break','storage':'body','at':at,'from':x,'to':y})
    from pages_lab.running import inventory
    for i,j,slot,old,new in [(18,19,1732553,'','GARDEN LOG'),
                              (19,20,1732592,'','{page}'),
                              (20,21,1732592,'{page}','{page} of {pages}'),
                              (148,149,1732433,'','VERSO')]:
        for a,b,x,y in [(i,j,old,new),(j,i,new,old)]:
            with Document(file(a)) as d:scope=inventory(d)['sections'][0]['scope']
            expect(a,b,{'op':'running','storage':slot,'scope':scope,'from':x,'to':y})
    expect(82,81,dict(op='unlink',storage='body',at=59,old='observer',object=1732801))
    expect(81,82,dict(op='link_range',storage='body',at=59,old='observer',target=1732760),
           'body excluding the one new jump ID')
    expect(157,156,dict(op='layout_remove_blank',section=1733876,name='Section'))
    expect(158,159,dict(op='layout_copy',after=1732567,section=1733876,name='Section'),
           'layout, template, independent text and prompt ranges')
    expect(158,159,dict(op='layout_insert',after=1732567,template=1733185,name='Section'),
           'layout, template, independent text and prompt ranges')
    return result


if __name__=='__main__':print(len(checks()),'verified navigation operations')
