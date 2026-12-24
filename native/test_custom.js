// SPDX-License-Identifier: MPL-2.0
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm')
const factory=vm.runInNewContext(fs.readFileSync(__dirname+'/cells.js','utf8')+'\npagesCells',Object.create(null))
async function trial(kind,tokens,initial,preview){
 const caption='For research.'
 let pop=false,sheet=false,focus=false,suffix='',name='Custom Format',format='Automatic',value=initial,commits=0,unexpected=false
 const pattern=kind==='Date & Time'?'\ufffc \ufffc, \ufffc':'\ufffc'
 const initialState=()=>[
  '1 table (selected) Table 1, Caption: '+caption+', 2 rows, 2 columns, Help: Size: sample',
  '2 row 1','3 cell Site','4 cell Datum','5 row 2','6 cell East','7 cell (selected) '+value,'8 column A',
  '9 pop up button Help: Choose how to display values in the selected cells. , Value: '+format,
  ...(pop?['10 menu Secondary Actions: Cancel','11 (selected) '+format,'12 Number','13 Example','14 Create Custom Format…']:[])
 ].join('\n')
 const input=()=> '4 text field (settable) Help: Drag tokens or type here to customize the format., Value: '+pattern+suffix
 const modal=()=>['0 sheet Secondary Actions: Raise','1 button OK','2 button Cancel',input(),
  ...tokens.map((v,i)=>(15+i)+' attached text (settable) '+(unexpected?'other':v)),
  '20 text field (settable) Help: Type a name for the custom format., Value: '+name,
  '21 pop up button Help: Choose a type for the custom format., Value: '+kind,
  (kind==='Number'?'22 text Custom Format: ':'22 text Description: Sample Format Result, Value: ')+preview+suffix+
      (kind==='Date & Time'?' Custom Format: Drag tokens or type text here':''),
  ...(focus?['The focused UI element is '+input()]:[])].join('\n')
 const app={
  async click(i){
   if(i===9)pop=true
   else if(i===14&&pop){pop=false;sheet=true}
   else if(i===4&&sheet)focus=true
   else if(i===1&&sheet){commits++;format=name;value=preview+suffix;sheet=false}
   else assert.fail('unexpected control')
  },
  async setValue(i,v){assert.equal(i,20);assert.ok(sheet);name=v},
  async pressKey(k){assert.equal(k,'super+Right');assert.ok(sheet&&focus)},
  async typeText(v){assert.ok(sheet&&focus);suffix=v}
 }
 const work={live:async()=>{assert.ok(!sheet);return initialState()},state:async()=>sheet?modal():initialState()}
 const ui=factory(app,work,{name:'Table 1',rows:2,columns:2,caption})
 await assert.rejects(()=>ui.applyCustom('Length',preview))
 await assert.rejects(()=>ui.startCustom(kind))
 const opts=await ui.open({B2:value},format)
 assert.ok(opts.includes('Example'))
 assert.equal((await ui.startCustom(kind)).preview,preview)
 await assert.rejects(()=>ui.draftCustom('Example',' cm'))
 assert.equal(commits,0)
 sheet=false
 await ui.open({B2:value},format)
 await ui.startCustom(kind)
 const draft=await ui.draftCustom('Length',' cm')
 assert.equal(draft.preview,preview+' cm')
 unexpected=true
 await assert.rejects(()=>ui.applyCustom(name,draft.preview))
 assert.equal(commits,0)
 sheet=focus=unexpected=false;name='Custom Format';suffix=''
 await ui.open({B2:value},format)
 await ui.startCustom(kind)
 await ui.draftCustom('Length',' cm')
 assert.equal((await ui.applyCustom('Length',preview+' cm')).address,'B2')
 assert.equal(commits,1)
 await assert.rejects(()=>ui.applyCustom('Length',preview+' cm'))
}
Promise.all([trial('Number',['#,###'],'3.75','4'),trial('Text',['text'],'AA','AA'),
             trial('Date & Time',['Jan','5','2014'],'2024-05-14','May 14, 2024')])
 .then(()=>console.log('Custom format type, selection, focus, stale preview and commit guards passed'))
 .catch(e=>{console.error(e);process.exitCode=1})
