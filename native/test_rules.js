// SPDX-License-Identifier: MPL-2.0
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm')
const cells=vm.runInNewContext(fs.readFileSync(__dirname+'/cells.js','utf8')+'\npagesCells',Object.create(null))
async function check(){
 let value='0.25',marked=true,bold=false,focus=false,hits=0
 const data={'B2':'0.325, Custom Style'}
 const field=()=> '79 text field (settable) Description: Value, Help: Type a value for this rule., Value: '+value
 const state=()=>[
   '1 table (selected) Table 1, 2 rows, 2 columns, Help: Size: 2 in',
   '2 row 1','3 cell Visit, Column header cell','4 cell Share, Column header cell',
   '5 row 2','6 cell Spring, Row header cell','7 cell (selected) 0.325'+(marked?', Custom Style':''),
   '8 column A, Description: Visit','9 column B, Description: Share','75 text Rule 1',
   '78 pop up button Greater than, Description: Predicate type, Help: Change the highlighting rule.',
   field(),'81 checkbox Description: bold, Help: Make text bold., Value: '+Number(bold),
   '91 text Rule 2','94 pop up button Less than, Description: Predicate type, Help: Change the highlighting rule.',
   '95 text field (settable) Description: Value, Help: Type a value for this rule., Value: 0.25',
   '97 checkbox Description: bold, Help: Make text bold., Value: 0',
   focus?'The focused UI element is '+field():''
 ].join('\n')
 const app={async click(i){hits++;if(i===79)focus=true;else if(i===81)bold=!bold;else assert.fail('unexpected control')},
   async pressKey(k){hits++;assert.equal(k,'Return');focus=false;marked=0.325>Number(value)},
   async setValue(i,v){hits++;assert.equal(i,79);assert.ok(focus);value=v}}
 const ui=cells(app,{live:async()=>state()},{name:'Table 1',rows:2,columns:2})
 assert.equal((await ui.inspectRules(data)).length,8)
 await assert.rejects(ui.prepareRule(data,2,'Greater than','0.25','1'))
 await assert.rejects(ui.prepareRule(data,1,'Greater than','0.25','=SUM(1)'))
 await assert.rejects(ui.ruleTrait(data,2,'Less than','0.25','bold',false))
 assert.equal(hits,0)
 await ui.ruleTrait(data,1,'Greater than','0.25','bold',true)
 assert.ok(bold)
 await ui.prepareRule(data,1,'Greater than','0.25','0.35')
 focus=false
 await assert.rejects(ui.commitRule(1,'0.35'))
 assert.equal(marked,true)
 value='0.25'
 await ui.prepareRule(data,1,'Greater than','0.25','0.35')
 const result=await ui.commitRule(1,'0.35')
 assert.equal(result.selected.B2,'0.325')
 assert.equal(marked,false)
 await assert.rejects(ui.commitRule(1,'0.35'))
}
check().then(()=>console.log('Guarded rule helper checks passed')).catch(e=>{console.error(e);process.exitCode=1})
