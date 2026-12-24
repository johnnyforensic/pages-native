// SPDX-License-Identifier: MPL-2.0
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm')
const plots=vm.runInNewContext(fs.readFileSync(__dirname+'/plots.js','utf8')+'\npagesPlots',Object.create(null))

async function check(){
 let selected=false,other=false,lighting='Soft Light',rotation='18.5°',level=11.02046838,
     popup=false,focus=false,diff=false,legend=1,current='Chart',moved=false
 let calls=0
 const label='checkbox Legend, Help: Select to show the chart legend., Value: '
 const lamp='pop up button Help: Choose the lighting effect., Value: '
 const angle='text field (settable) Description: Rotation:, Help: Rotate the 3D scene about the x-axis. , Value: '
 const app={
  async click(n){
   ++calls
   if(n===2)selected=true
   else if(n===13)popup=true
   else if(n===16){lighting='Glossy';popup=false}
   else if(n===19)legend=1-legend
   else if(n===12)current='Axis'
   else throw Error('Unexpected click '+n)
  },
  async setValue(n,v){
   ++calls
   if(n===17){rotation=v+'°';focus=true}
   else if(n===18)level=Number(v)+.0000015
   else throw Error('Unexpected numeric field')
  },
  async pressKey(k){assert.equal(k,'Return');++calls;focus=false}
 }
 const live=async()=>{
  if(moved)throw Error('verify exact Work.pages')
  let obj='layout item ('+(selected?'selected':'selectable')+') Description: 3D Column Chart, Help: Interacting with the chart allows you to resize it or edit its data., Size: 8.4 inches wide'
  let chart='2 '+obj+'\n3 container 3D Column Chart body, Help: inspect\n4 unknown Morning, X, Mint, Y, 18\n5 container Description: Footer, Help: footer'
  return [chart,...(other?[chart]:[]),'9 container Formatter',
    '10 radio button Description: Chart, Value: '+Number(current==='Chart'),
    '12 radio button Description: Axis, Value: '+Number(current==='Axis'),'13 '+lamp+lighting,
    ...(popup?['14 menu Secondary Actions: Cancel','15 (selected) '+lighting,'16 Glossy',...(diff?['35 Soft Fill']:[])]:[]),
    '17 '+angle+rotation,'18 slider (settable, float) Help: Adjust the depth of the selected chart., Value: '+level,
    '19 '+label+legend,'20 pop up button Help: Choose the bar shape., Value: Rectangle',
    '21 toolbar','22 radio button Description: Format, Help: Show or hide format and style options., Value: 1, Secondary Actions: Move previous',
    ...(focus?['The focused UI element is 17 '+angle+rotation]:[])].join('\n')
 }
 const target={type:'3D Column Chart',markers:['Morning, X, Mint, Y, 18']}
 const p=plots(app,{live},target)
 await assert.rejects(()=>p.depth(level,25))
 await assert.rejects(()=>plots(app,{live},{...target,markers:['Footer']}).select())
 other=true
 await assert.rejects(()=>p.select())
 assert.equal(calls,0)
 other=false
 assert.ok((await p.select()).selected)
 assert.equal(await p.toggle('Chart',label+1),label+0)
 await assert.rejects(()=>p.toggle('Chart',label+1))
 assert.equal((await p.open('Chart',lamp+lighting))[1],'Glossy')
 diff=true
 await assert.rejects(()=>p.choose('Glossy'))
 assert.equal(lighting,'Soft Light')
 popup=diff=false
 await p.open('Chart',lamp+lighting)
 assert.equal(await p.choose('Glossy'),lamp+'Glossy')
 await assert.rejects(()=>p.choose('Glossy'))
 await assert.rejects(()=>p.depth(0,25))
 await assert.rejects(()=>p.depth(level,150))
 assert.ok(Math.abs((await p.depth(level,25)).depth-25)<.0001)
 assert.equal(await p.number('Chart',angle+rotation,25),'25°')
 focus=false
 await assert.rejects(()=>p.commit('25°'))
 assert.equal(await p.number('Chart',angle+rotation,32),'32°')
 assert.equal(await p.commit('32°'),angle+'32°')
 await assert.rejects(()=>p.commit('32°'))
 await p.tab('Chart','Axis')
 await assert.rejects(()=>p.status('Chart'))
 moved=true
 await assert.rejects(()=>p.status('Axis'))
 console.log('Plot identity, roles, menus, slider and commit guards passed')
}
check().catch(e=>{console.error(e);process.exitCode=1})

