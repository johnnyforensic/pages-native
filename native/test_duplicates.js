// SPDX-License-Identifier: MPL-2.0
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm')
const factory=vm.runInNewContext(fs.readFileSync(__dirname+'/duplicates.js','utf8')+'\npagesDuplicates',Object.create(null))
async function trial(kind){
  const table=kind==='table',dim='Size: 6.5 inches wide, 1.7 inches tall, Position: 11.5% from left, '
  let selected=1,count=1,title=!table,invoked=0,scope='Work.pages',foreign='',caption=false,changed=false
  function object(seq){
    const base=seq*10
    const sel=selected===seq?'(selected)':'(selectable)'
    const placement=dim+(seq===2&&table?'25.9':'10.5')+'% from top'
    const on=seq===1?!table:title
    if(table)return [base+' table '+sel+' Table 1'+(seq===2?'-1':'')+', 5 rows, 4 columns, '+(on?'Secondary Actions: Edit table title, ':'')+'Help: '+placement,
      (base+1)+' row 1',(base+2)+' cell Plot, Column header cell',(base+3)+' cell '+(seq===1&&count===1?'(selected) ':'')+(changed?'8':'3.75'),
      (base+4)+' column A, Description: Plot']
    return [base+' layout item '+sel+' Description: 2D Line Chart, Help: Interacting with the chart allows you to resize it or edit its data., '+placement,
       (base+1)+' container 2D Line Chart body, Help: data',(base+2)+' unknown Plot, Y, '+(changed?'8':'3.75'),
       ...(on?[(base+3)+' container Chart legend, Help: Interact']:[])]
  }
  const live=async()=>[...object(1),...(count===2?object(2):[]),'60 container Description: Footer, Help: Footer',
    '61 container Formatter','62 radio button Description: '+(table?'Table':'Chart')+', Value: 1',
    '63 checkbox '+(table?'Title, Help: Select to show the table title.':'Legend, Help: Select to show the chart legend.')+', Value: '+Number(title),
    '65 Edit',foreign].join('\n')
  const state=async()=>'Window: "'+scope+'", App: Pages.\n0 Edit, Secondary Actions: Cancel, Pick\n10 Delete\n12 Duplicate Selection'
  const app={async click(i){
    if(i===65)return
    invoked++
    if(i===12){count=2;selected=2}
    else if(i===63)title=!title
    else if(i===10){assert.equal(count,2);count=1;selected=0}
    else assert.fail('unexpected control')
  }}
  const ui=factory(app,{state,live},kind,['Plot','3.75'])
  const before=await ui.status()
  await assert.rejects(()=>ui.prepare('Delete',before))
  foreign='70 image (selected) Description: Foreign'
  await assert.rejects(ui.status)
  foreign='71 cell Formula result'
  await assert.rejects(ui.status)
  foreign=''
  await ui.prepare('Duplicate Selection',before)
  changed=true
  await assert.rejects(()=>ui.invoke('Duplicate Selection'))
  changed=false
  await ui.prepare('Duplicate Selection',before)
  scope='source.pages'
  await assert.rejects(()=>ui.invoke('Duplicate Selection'))
  scope='Work.pages'
  assert.equal(invoked,0)
  await ui.prepare('Duplicate Selection',before)
  const pair=await ui.invoke('Duplicate Selection')
  assert.equal(pair.length,2)
  assert.equal(pair[1].selected,true)
  await assert.rejects(()=>ui.prepare('Delete',pair))
  const now=await (table?ui.title(false):ui.legend(true))
  assert.equal(now[1].title,table)
  await assert.rejects(()=>ui.prepare('Delete',pair))
  await ui.prepare('Delete',now)
  selected=1
  await assert.rejects(()=>ui.invoke('Delete'))
  assert.equal(count,2)
  selected=2
  await ui.prepare('Delete',now)
  assert.equal((await ui.invoke('Delete')).remaining,1)
  await assert.rejects(()=>ui.invoke('Delete'))
  assert.equal(invoked,3)
}
Promise.all(['table','chart'].map(trial)).then(()=>console.log('Duplicate, distinguish and remove guards passed')).catch(e=>{console.error(e);process.exitCode=1})
