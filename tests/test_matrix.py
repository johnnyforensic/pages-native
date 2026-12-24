# SPDX-License-Identifier: MPL-2.0
"""Evidence levels and offline browser filters from the same authoritative rows."""
from html.parser import HTMLParser
from collections import Counter
import json
import shutil
import subprocess
from unittest import skipUnless,TestCase
from pages_lab.capabilities import HERE,LEVELS,PHASES,lookup,index,markdown,tasks
from research.feature_view import html,FOOTER


class Parser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids=[]
        self.articles=[]
        self.links=[]
        self.inputs=[]
        self.scripts=0

    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if 'id' in attrs:self.ids.append(attrs['id'])
        if tag=='a':self.links.append(attrs['href'])
        if tag=='article':
            data={k[5:]:v for k,v in attrs.items() if k.startswith('data-')}
            self.articles.append({'id':attrs['id'],'dataset':data})
        if tag in ('input','select'):self.inputs.append(attrs['id'])
        if tag=='script':
            self.scripts+=1
            if 'src' in attrs:raise AssertionError('external script')


class BrowserTests(TestCase):
    def test_two_outputs(self):
        markdown_source=markdown()
        self.assertEqual(markdown_source,(HERE/'FEATURES.md').read_text())
        self.assertEqual(html(),(HERE/'FEATURES.html').read_text())
        p=Parser()
        p.feed(html())
        g,rows=index()
        self.assertEqual(len(p.ids),len(set(p.ids)))
        self.assertEqual(len(p.articles),len(rows))
        links={r['source'] for r in rows}|{t['source'] for r in rows for t in r['guide_tasks']}
        self.assertEqual(links,{l for l in p.links if l.startswith('https:')})
        self.assertEqual(len(links),188+499)
        for src in links:self.assertIn(']('+src+')',markdown_source)
        self.assertTrue(all(l.startswith(('https://support.apple.com/guide/pages/','#')) or
                        (HERE/l).is_file() for l in p.links))
        self.assertEqual(1,p.scripts)
        self.assertEqual({k['id'] for k in p.articles},{k['id'] for k in rows})
        self.assertEqual({k['dataset']['guide'] for k in p.articles},{k['id'] for k in g['topics']})
        self.assertEqual(len(p.inputs),6)

    def test_guide_actions(self):
        g,rows=index()
        result=tasks()
        self.assertEqual(result['matched'],540)
        self.assertEqual(len(result['workflows']),len(rows))
        self.assertEqual(len({x['anchor'] for x in result['tasks'] if x['anchor']}),499)
        self.assertEqual({x['guide'] for x in result['tasks']},{x['id'] for x in g['topics']})
        self.assertEqual(len({x['source'] for x in result['tasks']}),540)
        for task in result['tasks']:
            self.assertTrue(set(task['workflows'])<=result['workflows'].keys())
        single=tasks('add an image to a header')
        self.assertEqual(single['matched'],1)
        self.assertEqual(single['tasks'][0]['workflows'],['G116c'])
        self.assertEqual(tasks('G116c tan75ced9d37'),single)
        self.assertEqual(lookup('tan75ced9d37')['results'][0]['id'],'G116c')
        self.assertEqual(tasks('G116c tan75ced9d37',phase='edit',verification='excluded')['matched'],0)
        self.assertTrue(tasks('G165',phase='create',gaps=True)['tasks'])
        self.assertEqual(tasks('G123b')['tasks'][0]['anchor'],None)

    def test_phase_filters(self):
        for k in PHASES:
            ids=[]
            for level in LEVELS:
                filtered=lookup(phase=k,verification=level)
                self.assertTrue(all(r[k+'_check']==level for r in filtered['results']))
                ids.extend(r['id'] for r in filtered['results'])
            self.assertEqual(len(ids),lookup()['entries'])
            self.assertEqual(len(ids),len(set(ids)))
        # Check the gap predicate directly. A newly verified export should
        # remove that export from the list without weakening the test.
        for phase in PHASES:
            wanted=[r['id'] for r in index()[1] if r[phase]=='-' or
                    r[phase+'_check'] in ('untested','seen','excluded','local')]
            self.assertTrue(wanted and len(wanted)<lookup()['entries'])
            self.assertEqual([r['id'] for r in lookup(phase=phase,gaps=True)['results']],wanted)
        self.assertTrue(lookup('G197',phase='create',verification='rendered')['matched'])
        self.assertTrue(lookup('G73',phase='edit',verification='matched')['matched'])

    @skipUnless(shutil.which('node'),'Node not available')
    def test_local_filter_matches_cli(self):
        p=Parser()
        p.feed(html())
        script=FOOTER.split('<script>')[1].split('</script>')[0]
        checks=[dict(query=q,phase=k,verification=lv,gaps=g)
                for k in [None,*PHASES] for q,lv,g in [
                    ('',None,False),('G165',None,True),('G97a',None,False),
                    ('tan75ced9d37',None,False),('preserve row or column references',None,False),('Chart',None,True),('image mask',None,False),('tracking',None,False),
                    ('', 'matched',False),('','rendered',False),('','local',True),('','untested',False)]]
        checks.extend(dict(query='',preserve=k,phase='edit') for k in ('opaque','model','outside'))
        head="""
const [articles,checks]=JSON.parse(require('node:fs').readFileSync(0,'utf-8'));
const components={};
const document={
 getElementById:id=>components[id]??=( {value:'',checked:false,addEventListener(){}} ),
 querySelectorAll:k=>articles
};
"""
        run="""
const output=[];
for(const check of checks){
 for(const [key,prop] of [['query','query'],['phase','phase'],['level','verification'],['keep','preserve']]){
  get(key).value=check[prop]||'';
 }
 get('gaps').checked=Boolean(check.gaps);
 filter();
 output.push(articles.filter(a=>!a.hidden).map(a=>a.id));
}
process.stdout.write(JSON.stringify(output));
"""
        raw=json.dumps([p.articles,checks])
        got=subprocess.run(['node','-e',head+script+run],input=raw,text=True,capture_output=True,
                           check=True,timeout=15)
        for reply,query in zip(json.loads(got.stdout),checks,strict=True):
            self.assertEqual(reply,[r['id'] for r in lookup(**query)['results']],query)
