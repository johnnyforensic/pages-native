# SPDX-License-Identifier: MPL-2.0
"""Static offline companion. The TSV and guide index remain the only feature data."""
from html import escape
from pages_lab.capabilities import lookup,GROUPS,LEVELS,KEEP,PHASES,terms as search_terms

PREFIX='<!doctype html>\n<!-- Pages Format Lab feature browser -->'


def options(mapping,title):
    return '<option value="">'+escape(title)+'</option>'+''.join(
        f'<option value="{escape(k)}">{escape(v)}</option>' for k,v in mapping.items())


def feature(r):
    ident=escape(r['id'])
    terms=escape(search_terms(r))
    links=''.join(f'<li><a href="{escape(t["source"])}" rel="noreferrer">{escape(t["title"])}</a></li>'
                  for t in r['guide_tasks'])
    labels=''.join(f'<li>{escape(s)}</li>' for s in r['guide_sections'])
    guide=(f'<details><summary>Apple guide · {escape(r["article"])}</summary>'
           f'<ul>{links}{labels}</ul></details>') if links or labels else ''
    head=f'<p class="meta">{ident} &ensp; {escape(r["group"])}</p><h2>{escape(r["topic"])}</h2>'
    flags=[]
    blocks=[]
    for key in PHASES:
        test=escape(r[key+'_check'])
        gap=r[key]=='-' or test in ('untested','seen','excluded','local')
        flags.append(f'data-{key}="{test}" data-{key}gap="{int(gap)}"')
        desc={'-':'No direct operation','~':'Does not apply'}.get(r[key],r[key])
        blocks.append(f'<div><dt>{key.title()} <span class="level {test}">{test}</span></dt>'
                      f'<dd>{escape(desc)}</dd></div>')
    return (f'<article id="{ident}" data-guide="{escape(r["guide"])}" data-group="{escape(r["group"])}" '
            f'data-index="{terms}" data-keep="{r["preserve"]}" {" ".join(flags)}>{head}'
            f'<dl class="grid">{"".join(blocks)}</dl>'
            f'<dl class="bounds"><dt>Preservation</dt><dd>{escape(KEEP[r["preserve"]])}</dd>'
            f'<dt>Evidence</dt><dd>{escape(r["evidence"])}</dd>'
            f'<dt>In Pages</dt><dd>{escape(r["route"])}</dd></dl>{guide}'
            f'<a href="{escape(r["source"])}" rel="noreferrer">Apple guide for {ident}</a> '
            f'<a class="here" href="#{ident}">Link to {ident}</a></article>')


def html():
    data=lookup()
    view=(PREFIX+'\n'+HEADER).replace('%VERSION%',escape(data['guide_version']))
    view=view.replace('%DATE%',escape(data['checked'])).replace('%N%',str(data['entries']))
    view=view.replace('%TASKS%',str(data['guide_tasks']))
    view=view.replace('%TOPICS%',str(data['guide_topics']))
    view=view.replace('%GROUPS%',options({g:g for _,g in GROUPS},'All topics'))
    view=view.replace('%PHASES%',options({v:v.title() for v in PHASES},'Any operation'))
    view=view.replace('%LEVELS%',options({v:v.title() for v in LEVELS},'All evidence'))
    view=view.replace('%KEEP%',options({v:v.title() for v in KEEP},'All scopes'))
    view=view.replace('%KEY%',''.join(f'<dt>{k}</dt><dd>{escape(v)}</dd>' for k,v in LEVELS.items()))
    return view+'\n'.join(map(feature,data['results']))+FOOTER


HEADER="""<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="no-referrer">
<title>Pages for Mac • Local feature guide</title>
<style>
:root{color-scheme:light dark;--paper:#f7f7f1;--panel:#fff;--ink:#192f32;--sub:#38585a;--link:#005d60;--edge:#beccc9;
--sea:#d7eee5;--warm:#f6e7ce;--muted:#e9ecec;--focus:#a33400;--ok:#144f3e;--wait:#734009;--dim:#36474a}
@media(prefers-color-scheme:dark){:root{--paper:#111d21;--panel:#192a2d;--ink:#eef4ed;--sub:#c2d5d5;--link:#82e3d8;
--edge:#4a6667;--sea:#22483c;--warm:#583a24;--muted:#35464c;--focus:#ffd198;--ok:#c6ffdf;--wait:#ffddb5;--dim:#e5eeee}}
*{box-sizing:border-box}body{margin:0 auto;background:var(--paper);color:var(--ink);font:17px/1.48 -apple-system,BlinkMacSystemFont,sans-serif;
max-width:72rem;padding:clamp(1rem,4vw,3.4rem)}h1,h2{font-family:Georgia,serif;font-weight:400;line-height:1.18;letter-spacing:-.02em}
h1{font-size:clamp(2.2rem,5vw,4.3rem);margin:.35rem 0 .8rem}h2{font-size:clamp(1.5rem,3.8vw,2.05rem);margin:.3rem 0 1rem}
a{color:var(--link);text-underline-offset:.19em}a:hover{text-decoration-thickness:.15em}a:focus-visible,input:focus-visible,
select:focus-visible,summary:focus-visible,button:focus-visible{outline:3px solid var(--focus);outline-offset:4px}
header{max-width:56rem}header p{margin:.5rem 0 1rem}header nav a,article a{display:inline-block;min-height:2.5rem;margin-right:1.15rem}
.meta{font-weight:700;font-size:.82rem;letter-spacing:.09em;text-transform:uppercase;color:var(--sub);margin:0}
details,form{border-top:1px solid var(--edge);padding:1rem 0}summary{cursor:pointer;font-weight:650}
.filters,.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:1rem}.wide{grid-column:span 2}
label{font-weight:600;display:block}input,select,button{max-width:100%;font:inherit;border:1px solid var(--sub);border-radius:.42rem;
padding:.54rem .65rem;min-height:2.8rem;background:var(--panel);color:var(--ink)}input[type=search],select{width:100%;margin-top:.25rem;font-weight:400}
input[type=checkbox]{width:1.25rem;height:1.25rem;min-height:0;accent-color:var(--link);vertical-align:middle;margin:0 .55rem 0 0}
button{cursor:pointer;padding:.45rem 1.15rem;font-weight:600}.controls{display:flex;gap:1rem;align-items:center;flex-wrap:wrap;margin-top:1rem}
#count{font-weight:650;margin:0 0 1rem;color:var(--sub)}article{padding:clamp(1rem,3vw,1.7rem);margin:0 0 1.35rem;background:var(--panel);
border:1px solid var(--edge);border-radius:.8rem;overflow-wrap:anywhere}article:target{border-color:var(--link);box-shadow:0 0 0 2px var(--link)}
dl{margin:.8rem 0 1rem}dt{font-weight:650}dd{margin:0;color:var(--sub)}.level{display:inline-block;font-weight:650;font-size:.81rem;border-radius:.3rem;
padding:.07rem .42rem;margin-left:.3rem;background:var(--muted);color:var(--dim)}.matched,.rendered,.captured{background:var(--sea);color:var(--ok)}
.untested,.seen,.local{background:var(--warm);color:var(--wait)}.grid dd{margin-top:.35rem}.bounds{display:grid;grid-template-columns:9rem auto;
gap:.42rem;padding-top:1rem;border-top:1px solid var(--edge)}article details{margin-bottom:.6rem}article li+li{margin-top:.22rem}article a{min-height:2rem;font-size:.91rem}.here{color:var(--sub)}
[hidden]{display:none!important}footer{padding-bottom:3.5rem}.jump{position:fixed;bottom:.8rem;right:1rem;background:var(--panel);padding:.5rem .9rem;
border:1px solid var(--edge);border-radius:.6rem}small{display:block;color:var(--sub);font-size:.92rem;margin-top:.6rem}
@media(max-width:47rem){.filters,.grid,.bounds{grid-template-columns:1fr}.wide{grid-column:auto}.bounds{gap:.15rem}.bounds dd{margin-bottom:.45rem}}
@media print{form,nav,.jump,.here{display:none}article{break-inside:avoid}body{background:#fff;color:#111;font-size:10pt;max-width:none;padding:0}}
</style></head><body id="top">
<header><p class="meta">Apple Pages %VERSION% &ensp; / &ensp; Mac &ensp; / &ensp; %DATE%</p>
<h1>What works in Pages</h1>
<p>Find a document feature, see what the local tools can do, and check how it was tested. Search %TOPICS% Apple guide topics and %TASKS% named tasks. Open the guide within an entry to find the relevant steps. Evidence applies only to the particular operation described. For a request that spans several features, check each one.</p>
<nav aria-label="Local references"><a href="#results">Skip to results</a><a href="AUTHORING.md">Authoring</a><a href="NATIVE.md">Native actions</a><a href="VERIFY.md">Verification</a></nav></header>
<details><summary>How to read the evidence</summary><p>Check Read, Create and Edit separately. A verified result on one sample applies only to the operation in its evidence. A menu can exist without a working direct command. Even the strongest comparison can cover only some properties.</p><dl class="bounds">%KEY%</dl>
<p>Preservation covers direct edits to copies. A native save can rewrite other records. Keep the original closed and verify every derivative. App, account and device state is outside the file. Apple guide links open external documentation only when selected.</p></details>
<form id="search" role="search" aria-label="Filter features" hidden>
<div class="filters"><label class="wide">Search<input id="query" type="search" placeholder="Try page number, formula or G165" autocomplete="off" spellcheck="false"></label>
<label>Topic<select id="group">%GROUPS%</select></label>
<label>Operation<select id="phase">%PHASES%</select></label>
<label>Evidence<select id="level">%LEVELS%</select></label>
<label>Preservation<select id="keep">%KEEP%</select></label></div>
<div class="controls"><label><input id="gaps" type="checkbox">Show gaps only</label><button id="reset" type="button">Clear filters</button></div>
<small>A gap means a direct operation is missing or the phase lacks a native check. With “Any operation”, one matching phase is enough. Filtering runs here and saves nothing.</small>
</form>
<main id="results" tabindex="-1"><p id="count" role="status" aria-live="polite">%N% entries</p>
"""
FOOTER="""
</main><footer>Private local feature guide. Use individual results within their tested scope. <a href="#top" class="jump">Back to top</a></footer>
<script>
'use strict';
const get=id=>document.getElementById(id);
const items=Array.from(document.querySelectorAll('article')).map(node=>({node,text:node.dataset.index}));
function filter(){
 const words=get('query').value.toLowerCase().split(/\\s+/).filter(Boolean);
 const group=get('group').value, phase=get('phase').value, level=get('level').value, keep=get('keep').value;
 const phases=phase?[phase]:['read','create','edit'];
 let n=0;
 for(const {node,text} of items){
  const d=node.dataset;
  const show=(!group||d.group===group)&&(!keep||d.keep===keep)&&phases.some(k=>
    (!level||level===d[k])&&(!get('gaps').checked||d[k+'gap']==='1'))&&words.every(w=>
      /^g\\d+[a-z]*$/.test(w)?[node.id.toLowerCase(),d.guide.toLowerCase()].includes(w):text.includes(w));
  node.hidden=!show;
  if(show) n++;
 }
 get('count').textContent=n===0?'No matches. Try fewer words or clear a filter.':n+' of '+items.length+' entries';
}
const form=get('search');form.hidden=false;
form.addEventListener('submit',e=>e.preventDefault());
form.addEventListener('input',filter);
get('reset').addEventListener('click',()=>{form.reset();filter();get('query').focus()});
filter();
</script></body></html>
"""
