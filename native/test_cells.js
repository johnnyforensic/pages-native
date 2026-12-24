// SPDX-License-Identifier: MPL-2.0
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm')
const cells=vm.runInNewContext(fs.readFileSync(__dirname+'/cells.js','utf8')+'\npagesCells',Object.create(null))
async function check(){
 const data=['Crop, Column header cell','Count, Column header cell','Dill, Row header cell','32','Pea, Row header cell','32']
 let selection=3,editing=null,pop=false,highlight=false,format='Automatic',editor='',steps=1,actionCount=0
 let strong=false,wrap=0,size=13,tint='yellow 42',colors=false
 const editorText=()=>strong?'**'+editor+'**':editor
 const display=()=>{
   let lines=['1 table (selected) Table 1, 3 rows, 2 columns, Help: Size: 3 in']
   for(let i=0;i<6;i++){
      if(i%2===0)lines.push((10+i)+' row '+(1+i/2)+', Description: Header')
      lines.push((20+i)+' cell '+(i===selection?'(selected) ':'')+data[i]+(editing===i?', Is Editing':''))
      if(editing===i)lines.push('50 text entry area (selected, settable) Value: '+editorText()+', Secondary Actions: Deselect all, Jump to page format')
   }
   lines.push('34 column A, Description: Crop','35 column B, Description: Count',
              '70 pop up button Help: Choose how to display values in the selected cells. , Value: '+format)
   if(pop)lines.push('71 menu Secondary Actions: Cancel','72 (selected) '+format,'73 Number','74 Text','75 Create Custom Format…')
   lines.push('77 stepper Help: Set the number of decimal places to display., Value: '+steps+', Secondary Actions: Increment, Decrement')
   lines.push('78 checkbox Wrap text in cell, Help: Wrap text that does not fit., Value: '+wrap,
       '79 stepper Help: Set the font size., Value: '+size+', Secondary Actions: Increment, Decrement',
       '80 button Description: Fill preset picker, Help: Choose a fill., Value: '+tint)
   if(colors)lines.push('81 popover Secondary Actions: Cancel','82 button cyan blue 38','83 button light cyan 87')
   if(editing!==null&&!highlight)lines.push('The focused UI element is '+lines.find(x=>x.startsWith('50 ')))
   if(editing!==null&&highlight)lines.push('Selected text: \x60\x60\x60\n'+editor+'\n\x60\x60\x60')
   else lines.push((20+selection)+' cell (selected) '+data[selection])
   return lines.join('\n')
 }
 const app={
   async click(id,options){
     actionCount++
     if(id===70)pop=true
     else if(id===78)wrap=1-wrap
     else if(id===80)colors=true
     else if(id===83&&colors){tint='light cyan 87';colors=false}
     else if(id===73&&pop){format='Number';pop=false}
     else if(id===23||id===25){
       assert.equal(options.clickCount,2)
       if(editing!==null)data[editing]=editor
       editing=selection=id-20;editor=data[editing]
     }else assert.fail('unexpected click')
   },
   async selectText(id,v){assert.equal(id,50);assert.equal(editor,v);highlight=true},
   async typeText(v){assert.equal(highlight,true);editor=v;highlight=false},
   async pressKey(key){assert.equal(key,'Escape');editing=null},
   async performSecondaryAction(id,key){assert.equal(key,'Increment');if(id===79)size++;else{assert.equal(id,77);steps++}}
 }
 const w={live:async()=>display()}
 const ui=cells(app,w,{name:'Table 1',rows:3,columns:2})
 const wrong=cells(app,w,{name:'Table 2',rows:3,columns:2})
 await assert.rejects(wrong.status())
 await assert.rejects(ui.open({B3:'32'},'Automatic'))
 await assert.rejects(ui.begin('A2','Dill, Row header cell'))
 await assert.rejects(ui.begin('B2','34'))
 assert.equal(actionCount,0)
 const opts=await ui.open({B2:'32'},'Automatic')
 assert.equal(opts.length,2)
 selection=5
 await assert.rejects(ui.choose('Number'))
 selection=3;pop=false
 await ui.open({B2:'32'},'Automatic')
 const result=await ui.choose('Number')
 const value=result.inspector[1]
 await ui.step({B2:'32'},value,'Increment')
 await assert.rejects(ui.step({B2:'32'},value,'Increment'))
 const started=await ui.begin('B2','32')
 assert.equal(started.value,'32')
 await assert.rejects(ui.type('B2','32','32','=SUM(A1:B1)'))
 await assert.rejects(ui.type('B2','32','32','12\n'))
 await assert.rejects(ui.commit('B2','33','B3','32'))
 const written=await ui.type('B2','32','32','41')
 assert.equal(written.value,'41')
 const checked=await ui.commit('B2','41','B3','32')
 assert.equal(checked.committed,'41')
 assert.equal(checked.unchangedEditor.value,'32')
 await ui.leave('B3','32','32')
 assert.equal(data[3],'41')
 assert.equal(data[5],'32')
 strong=true
 const again=await ui.begin('B2','41')
 assert.equal(again.value,'**41**')
 await assert.rejects(ui.type('B2','41','41','18'))
 assert.equal((await ui.type('B2','41','**41**','18')).value,'**18**')
 assert.equal((await ui.commit('B2','18','B3','32')).committed,'18')
 await ui.leave('B3','32','**32**')
 const selectionNow={B3:'32'}
 const [cb,inc,preset]=await ui.look(selectionNow)
 await ui.textChange(selectionNow,cb,'toggle')
 assert.equal(wrap,1)
 await assert.rejects(ui.textChange(selectionNow,cb,'toggle'))
 await ui.textChange(selectionNow,inc,'Increment')
 assert.equal(size,14)
 await assert.rejects(ui.textChange(selectionNow,inc,'Increment'))
 const names=await ui.palette(selectionNow,preset)
 assert.equal(names.length,2)
 await ui.fill(names[1])
 assert.equal(tint,'light cyan 87')
 await assert.rejects(ui.fill(names[0]))
}
check().then(()=>console.log('Cells helper checks passed')).catch(e=>{console.error(e);process.exitCode=1})

