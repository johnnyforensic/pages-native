// SPDX-License-Identifier: MPL-2.0
const assert=require('node:assert/strict')
const fs=require('node:fs'),vm=require('node:vm')
const helper=vm.runInNewContext(fs.readFileSync(__dirname+'/arrange.js','utf8')+'\npagesArrange',Object.create(null))
async function test(){
  let sel=[],menu=false,alt=false,fixed=true,wrap='Automatic',popup=false,actions=0
  const labels=['Circle, Help: Size: 2 in','Note, Textbox, Help: Size: 1 in']
  function state(){
    if(menu)return 'Window: "Work.pages", App: Pages.\n0 Arrange, Secondary Actions: Cancel, Pick\n20 Group\n21 (disabled) Ungroup'+(alt?'\n22 Lock':'')
    return ['1 Arrange','2 radio button Description: Arrange, Value: 1','3 scroll area Arrange formatter',
      ...labels.map((s,i)=>(i+4)+' layout item ('+(sel.includes(i)?'selected':'selectable')+') Description: '+s+', Secondary Actions: Add title'),
      '10 radio button Description: Stay on Page, Help: fixed location., Value: '+Number(fixed),
      '11 radio button Description: Move with Text, Help: object moves with it., Value: '+Number(!fixed),
      '12 pop up button Help: Choose how text wraps around the object., Value: '+wrap,
      popup?'13 (selected) '+wrap+'\n14 Around':''].join('\n')
  }
  const app={async getAXState(){return state()},async click(i,opts){
    if([4,5].includes(i))sel=opts.key==='shift'?[...sel,i-4]:[i-4]
    else if(i===1)menu=true
    else if(i===20){menu=false;actions++}
    else if(i===11)fixed=false
    else if(i===12)popup=true
    else if(i===14){wrap='Around';popup=false}
    else assert.fail('unexpected action')
  }}
  const h=helper(app,{live:async()=>state()})
  await assert.rejects(h.select(['bad']))
  await h.select(labels)
  await h.prepare(labels,'Group')
  alt=true
  await assert.rejects(h.commit('Group'))
  menu=false
  await h.prepare(labels,'Group')
  await assert.rejects(h.commit('Ungroup'))
  await h.commit('Group')
  assert.equal(actions,1)
  const target=labels[0]
  await h.select([target])
  assert((await h.inspector(target)).fixed)
  assert((await h.option(target,'Stay on Page','Move with Text')).confirmed)
  await assert.rejects(h.option(target,'Stay on Page','Move with Text'))
  await h.wrap(target,'Automatic')
  await assert.rejects(h.applyWrap(labels[1],'Around'))
  assert((await h.applyWrap(target,'Around')).confirmed)
  assert.equal(wrap,'Around')
  console.log('Object selection, exact Arrange menu, placement and wrap guards passed')
}
test().catch(e=>{console.error(e);process.exitCode=1})

