// SPDX-License-Identifier: MPL-2.0
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm')
const get=(name,fn)=>vm.runInNewContext(fs.readFileSync(__dirname+'/'+name+'.js','utf8')+'\n'+fn,Object.create(null))
async function check(){
 let position=1,pop=false,clicks=0,empty=false,solo=false
 function view(){
   const title='Linked, textbox '+position+' of '+(solo?1:3)+', in thread ID 0, thread color green'
   return ['1 layout item (selected) Description: '+(empty?'Type to enter text':'Owl')+', Textbox, Help: Position: left',
     '2 handle Description: '+(empty?'Unlinked textbox':title)+', Help: Press to change',
     ...(pop?['3 menu Secondary Actions: Cancel','4 Remove from Thread, ID: unlinkTextBox:',
      '5 2, ID: reorderTextBox:','6 First words…, ID: moveLinkedTextBox:']:[])].join('\n')
 }
 const app={async click(id){
    clicks++
    if(id===2)pop=true
    else if(id===5){position=2;pop=false}
    else if(id===4){empty=true;pop=false}
    else assert.fail('unapproved click')
 }}
 const thread=get('thread','pagesThread')(app,{live:async()=>view()})
 const first=await thread.selected()
 await assert.rejects(thread.choose(first,'2, ID: reorderTextBox:'))
 let opts=await thread.open(first)
 assert.equal(opts.length,3)
 await assert.rejects(thread.choose(first,'4, ID: reorderTextBox:'))
 let second=await thread.choose(first,opts[1])
 assert.match(second.title,/2 of 3/)
 await assert.rejects(thread.open(first))
 await assert.rejects(thread.connect(second))
 await thread.open(second)
 let detached=await thread.choose(second,opts[0])
 assert.match(detached.title,/Unlinked/)
 empty=false;solo=true;position=1
 const last=await thread.selected()
 await thread.open(last)
 await assert.rejects(thread.choose(last,opts[2]))
 assert.equal(clicks,5)

 let pt=9,override=true
 const sty=()=>['1 pop up button Description: Serif'+(override?'*':'')+'  selected, Paragraph styles,',
   '2 stepper Description: Before, Value: '+pt+', Secondary Actions: Increment, Decrement',
   '3 button Update, Help: Update all paragraphs that use this style',
   'Selected text: '+'\x60\x60\x60\nOwl\n\x60\x60\x60'].join('\n')
 const style=get('style','pagesStyle')({
   async performSecondaryAction(id,act){assert.equal(id,2);assert.equal(act,'Increment');pt++},
   async click(id){assert.equal(id,3);override=false}
 },{live:async()=>sty()})
 const list=await style.status('Owl')
 await assert.rejects(style.status('Bear'))
 const now=await style.step('Owl',list[1],'Increment')
 assert.equal(pt,10)
 await assert.rejects(style.step('Owl',list[1],'Decrement'))
 await assert.rejects(style.update('Owl','Serif',now[1],'local'))
 await assert.rejects(style.update('Owl','Serif',list[1],'document'))
 await style.update('Owl','Serif',now[1],'document')
 assert.equal(override,false)
 console.log('Thread and paragraph inspector safeguards passed')
}
check().catch(e=>{console.error(e);process.exitCode=1})

