// SPDX-License-Identifier: MPL-2.0
// Offline mock state tests. No access to applications, documents or accounts.
const assert = require('node:assert/strict')
const vm = require('node:vm')
const fs = require('node:fs')
const src = fs.readFileSync(__dirname+'/work.js','utf8')
const make=vm.runInNewContext(src+'\npagesWork',Object.create(null))
const dir='/private/example/Red Folder'
const url='file:///private/example/Red%20Folder/Work.pages'
const start='Window: "Work.pages", App: Pages.\n0 standard window Work.pages, URL: '+url+', Secondary Actions: Raise\n'
const paragraph='21 text entry area (selectable, settable) Description: Body, Help: Type, Value: A sample of light\n22 container Description: Footer'
const selection='\nSelected text: \x60\x60\x60\nsample\n\x60\x60\x60\n\nNote: Selection'
let tree=start+paragraph
let writes=0
let presses=0
const app={
  getAXState:async()=>tree,
  typeText:async t=>{writes++;tree=start+paragraph.replace('sample',t)},
  selectText:async(i,t)=>{assert.equal(i,21);assert.equal(t,'sample');tree+=selection},
  pressKey:async k=>{presses++;if(k==='super+w')tree='0 standard window Open, ID: open-panel'},
  click:async()=>{throw Error('unexpected click')},
  setValue:async()=>{throw Error('unexpected slider change')}
}
async function tests(){
  for(const f of [dir+'/source.pages','a/Work.pages','/a/../Work.pages','/a.pages/Work.pages'])
    assert.throws(()=>make(app,f))
  const w=make(app,dir+'/Work.pages')
  assert((await w.report(['sample'])).markers[0])
  tree=start.replace(url,url+'/')+paragraph
  assert((await w.report(['sample'])).markers[0])
  for (const suffix of ['/Index/Document.iwa','x','//','/source.pages','%2F']) {
    tree=start.replace(url,url+suffix)+paragraph
    await assert.rejects(()=>w.report())
  }
  tree=start+paragraph
  await assert.rejects(()=>w.replace('sample','proof'))
  assert((await w.body('sample')).exact)
  tree+=' The focused UI element is 79 text field'
  await assert.rejects(()=>w.replace('sample','proof'))
  tree=start+paragraph
  await w.body('sample')
  tree=tree.replace('of light','of shade')
  await assert.rejects(()=>w.replace('sample','proof'))
  tree=start+paragraph.replace('sample','sample sample')
  assert.equal((await w.body('sample')).uniqueInBody,false)
  await assert.rejects(()=>w.replace('sample','proof'))
  tree=start+paragraph
  await w.body('sample')
  await assert.rejects(()=>w.replace('sample','proof\n'))
  assert((await w.replace('sample','proof')).bodyMatches)
  await assert.rejects(()=>w.replace('sample','again'))
  assert.equal(writes,1)
  await assert.rejects(()=>w.save(['absent']))
  tree+='\n27 text Work.pages Edited'
  await assert.rejects(()=>w.close())
  assert.equal(presses,0)
  tree=start+paragraph+'\n0 sheet Description: save, ID: save-panel'
  await assert.rejects(()=>w.live())
  tree=start.replace('Red%20Folder','Blue%20Folder')+paragraph
  await assert.rejects(()=>w.live())
  tree=start+paragraph+'\n23 button Export, ID: OKButton'
  await assert.rejects(()=>w.exportPDF())
  await assert.rejects(()=>w.clickControl('button Export,',''))
  await assert.rejects(()=>w.slider('button Export,','button',0))
  await w.save(['sample'])
  assert((await w.close()).closed)
  assert.equal(presses,2)
  console.log('Native helper mock checks passed')
}
tests().catch(e=>{console.error(e); process.exitCode=1})
