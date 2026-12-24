// SPDX-License-Identifier: MPL-2.0
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm')
const factory=vm.runInNewContext(fs.readFileSync(__dirname+'/cells.js','utf8')+'\npagesCells',Object.create(null))
const file='file:///test/stage/Work.pages'
let active=file,phase=0,edit='',calls=0
function view(){
 const suffix=phase===2?'15, Formula result, Help: Fill':'32'
 return ['0 standard window Work.pages, URL: '+file+', Secondary Actions: Raise',
 '12 table (selected) Table 1, 2 rows, 3 columns, Help: Size: 2 inches',
 '13 row 1, Description: Crop','14 cell Crop, Row header cell','15 cell First, Column header cell',
 '16 cell Count, Column header cell','17 row 2, Description: Radio','18 cell 7','19 cell 8',
 '20 cell (selected) '+suffix,'21 column A, Description: Crop','20 cell (selected) '+suffix].join('\n')
}
function window(){
 const text='3 text entry area (selectable, settable) '+(edit?'Description: Formula editor, Value: '+edit:'Formula editor')
 return ['Window: "Work.pages", App: Pages.','0 window Work.pages, URL: '+active+', ID: Formula Cell Editor Bezel, Secondary Actions: Raise',
 text,'4 button Description: OK, Help: Accept changes and close.',
 '5 button Description: Cancel, Help: Cancel changes and close.','The focused UI element is '+text].join('\n')
}
const app={
 async typeText(v){
  calls++
  if(phase===0){assert.equal(v,'=');phase=1}
  else{assert.equal(v,'A2+B2');edit='[cell]+[attachment]'}
 },
 async click(id){assert.equal(id,4);phase=2;calls++}
}
const work={live:async()=>view(),state:async()=>window()}
async function main(){
 const grid=factory(app,work,{name:'Table 1',rows:2,columns:3})
 for(const v of ['=A2+B2','A2\n+1','Table::A2','WEBSERVICE("URL")','EXTERNAL()','A2;1'])
  await assert.rejects(grid.formula('C2','32',v))
 await assert.rejects(grid.formula('B2','8','A2+B2'))
 assert.equal(calls,0)
 let check=await grid.formula('C2','32','A2+B2')
 assert.equal(calls,2)
 active='file:///other/stage/Work.pages'
 await assert.rejects(grid.confirmFormula('C2','A2+B2',check.display,'15'))
 assert.equal(calls,2)
 active=file;phase=0;edit=''
 check=await grid.formula('C2','32','A2+B2')
 edit='[cell]−[attachment]'
 await assert.rejects(grid.confirmFormula('C2','A2+B2',check.display,'15'))
 assert.equal(calls,4)
 phase=0;edit=''
 check=await grid.formula('C2','32','A2+B2')
 const result=await grid.confirmFormula('C2','A2+B2',check.display,'15')
 assert.ok(result.selected.C2.startsWith('15, Formula result'))
 await assert.rejects(grid.confirmFormula('C2','A2+B2',check.display,'15'))
 assert.equal(calls,7)
}
main().then(()=>console.log('Formula editor guards passed')).catch(e=>{console.error(e);process.exitCode=1})
