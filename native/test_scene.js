// SPDX-License-Identifier: MPL-2.0
const assert=require('node:assert/strict')
const fs=require('node:fs'),vm=require('node:vm')
const helper=vm.runInNewContext(fs.readFileSync(__dirname+'/scene.js','utf8')+'\npagesScene',Object.create(null))
async function test(){
  let values=[0,0,0],active=-1,selected=false,foreign=false
  function snapshot(){
    if(foreign)throw Error('wrong URL')
    const fields=['X','Y','Z'].map((axis,i)=>(i+10)+' text field (settable) Help: Set the object’s angle of rotation around the '+axis+'-axis., Value: '+values[i]+'°, Placeholder: —')
    return ['2 layout item (selected) Description: 3D Object, Stone.usdz, A crystal, Help: Size',
            '3 handle 3D reorientation','4 radio button Description: 3D Object, Value: 1',
            '5 scroll area 3D Object formatter',...fields,
            active===-1?'':'The focused UI element is '+fields[active],
            selected?'Selected text: \x60\x60\x60\n'+values[active]+'°\n\x60\x60\x60':''].join('\n')
  }
  const app={async click(id){assert(id>=10&&id<=12);active=id-10},
      async pressKey(k){if(k==='super+a')selected=true;else{assert.equal(k,'Return');active=-1}},
      async typeText(s){assert(selected);values[active]=Number(s);selected=false}}
  const h=helper(app,{live:async()=>snapshot()})
  await assert.rejects(h.select('Stone.usdz','A bird'))
  assert.equal(String(await h.select('Stone.usdz','A crystal')),'0,0,0')
  for(const [i,v] of [22,34,16].entries()){
    const axis='XYZ'[i]
    await assert.rejects(h.input(axis,60,v))
    assert((await h.input(axis,0,v)).ready)
    await assert.rejects(h.commit(axis,33))
    assert((await h.commit(axis,v)).confirmed)
    await assert.rejects(h.commit(axis,v))
  }
  assert.equal(String(await h.status()),'22,34,16')
  foreign=true
  await assert.rejects(h.input('X',22,9))
  console.log('3D model identity, axis, selection and commit guards passed')
}
test().catch(e=>{console.error(e);process.exitCode=1})

