// SPDX-License-Identifier: MPL-2.0
const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs')
const equations=vm.runInNewContext(fs.readFileSync(__dirname+'/equations.js','utf8')+'\npagesEquations',Object.create(null))
async function test(){
  const area=String.raw`A=\pi r^2`,edge=String.raw`C=2\pi r`,spoken='A = π r squared'
  const full='<math xmlns="http://www.w3.org/1998/Math/MathML"><mn>2</mn></math>'
  const names={[area]:spoken,[edge]:'C = 2 π r',[full]:'two'}
  let stage='doc',action='Insert',where='body',value='',before='',focus=true,all=false,stale='',calls=0
  const selected=s=>'\nSelected text: \x60\x60\x60\n'+s+'\n\x60\x60\x60'
  function live(){
    assert.equal(stage,'doc')
    const s='Window: "Work.pages", App: Pages.\n0 standard window Work.pages, URL: file:///lab/Work.pages,\n3 Insert\n'
    if(where==='body')return s+'8 text entry area (selectable, settable) Description: Body, Value: Soil\n'+
      (value?'[attachment: '+names[value]+']':'Type math here'+selected('Type math here'))
    return s+'11 layout item (selectable) Description: Geometry, Rectangle\n'+
      (value?'12 layout item (selected) Description: Math Expression, Value: '+names[value]+', Secondary Actions: Show Menu':'')
  }
  function state(){
    if(stage==='doc')return live()
    if(stage==='menu')return 'Window: "Work.pages", App: Pages.\n0 Insert, Secondary Actions: Cancel, Pick\n44 Equation…'+stale
    const field='7 text entry area (settable) Description: Equation Input, Help: Type or paste LaTeX or MathML.'+
        (value?', Value: '+value:'')
    return ['Window: "Unknown", App: Pages.','0 sheet Secondary Actions: Raise',
      '1 button '+(value===before||!names[value]?'(disabled) ':'')+action,'2 button Cancel',
      '4 text Edit Equation',field,names[value]?'9 text Description: Equation Preview, Value: '+names[value]:'9 text Equation Preview',
      'The focused UI element is '+(focus?field:'2 button Cancel')].join('\n')+stale+(all?selected(value):'')
  }
  const app={
    async click(i,opts){
      calls++
      if(i===3){stage='menu';return}
      if(i===44){action='Insert';stage='sheet';before=value='';all=false;return}
      if(i===12||Array.isArray(i)){
        assert.equal(opts.clickCount,2);stage='sheet';before=value;action='Update';all=false;return
      }
      if(i===1||i===2){if(i===2)value=before;stage='doc';all=false;return}
      assert.fail('unexpected click')
    },
    async pressKey(k){assert.equal(k,'super+a');all=true},
    async typeText(s){assert.ok(focus&&(action==='Insert'||all));value=s;all=false},
    async paste(s,opts){assert.equal(opts.format,'text');await app.typeText(s)}
  }
  const ui=equations(app,{state,live})
  const slot={slot:'Type math here'}
  await assert.rejects(()=>ui.prepare({slot:'no'}))
  await assert.rejects(()=>ui.prepare({layoutMarker:'Soil'}))
  await assert.rejects(()=>ui.prepare({...slot,layoutMarker:'Soil'}))
  await assert.rejects(()=>ui.type(area))
  assert.equal(calls,0)
  await ui.prepare(slot)
  stale='\n45 Other'
  await assert.rejects(()=>ui.open())
  stale='';stage='doc'
  await ui.prepare(slot);await ui.open();focus=false
  await assert.rejects(()=>ui.type(area));focus=true;stage='doc'
  await ui.prepare(slot);await ui.open();await assert.rejects(()=>ui.type('a\nb'));stage='doc'
  await ui.prepare(slot);await ui.open()
  assert.equal((await ui.type('broken')).enabled,false)
  await assert.rejects(()=>ui.commit('broken','something'));stage='doc';value=''
  await ui.prepare(slot);await ui.open()
  assert.equal((await ui.type(area)).preview,spoken)
  await assert.rejects(()=>ui.commit(area,'other'));stage='doc';value=''
  await ui.prepare(slot);await ui.open();await ui.type(area)
  assert.equal((await ui.commit(area,spoken)).saveRequired,true)
  await assert.rejects(()=>ui.commit(area,spoken))
  await assert.rejects(()=>ui.inspect('other',area,[20,10]))
  await assert.rejects(()=>ui.inspect(spoken,area,[0,0]))
  assert.ok((await ui.inspect(spoken,area,[20,10])).sourceVerified)
  await ui.type(edge);await ui.commit(edge,names[edge])
  await ui.inspect(names[edge],edge,[20,10]);await ui.cancel()
  where='fixed';value=''
  await ui.prepare({layoutMarker:'Geometry'});await ui.open()
  await ui.type(full);await ui.commit(full,'two')
  await ui.inspect('two',full);await ui.type(area);await ui.commit(area,spoken)
  await ui.inspect(spoken,area);await ui.cancel();assert.equal(value,area)
  await assert.rejects(()=>ui.inspect('wrong',area))
  console.log('Equation staging, stale editor, selection, preview, update, cancellation and guard tests passed')
}
test().catch(e=>{console.error(e);process.exitCode=1})
