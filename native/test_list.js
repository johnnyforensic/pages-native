// SPDX-License-Identifier: MPL-2.0
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm')
const list=vm.runInNewContext(fs.readFileSync(__dirname+'/list.js','utf8')+'\npagesList',Object.create(null))
async function check(){
 let pop=0,name='Waypoints',symbol='✦',focus=false,amount=0,unexpected=false
 const words='Blue\nViolet'
 const ui=()=>[
   '1 pop up button '+name+', Description: '+name+' selected, Paragraph styles, Help: Choose a list style.',
   '2 combo box (settable) Description: Bullet type, Help: Choose a bullet, or type characters to create your own., Value: '+symbol+', Secondary Actions: Confirm',
   '3 pop up button Description: Bullet type, Help: Choose a number format for the list., Value: Numeric character with decimal',
   ...(pop===1?['4 button Help: Press to apply the selected style., Value: selected  Waypoints ',
      '5 button Help: Press to apply the selected style., Value:  Compass ',
      ...(unexpected?['6 button Help: Press to apply the selected style., Value:  Extra']:[])]:
      pop===3?['7 (selected) 1. 2. 3. 4., Description: Numeric character with decimal',
              '8 (I) (II) (III) (IV), Description: Uppercase Roman character surrounded by parentheses']:
      focus?['The focused UI element is 2 combo box (settable) Description: Bullet type, Value: '+symbol+', Secondary Actions: Confirm']:
      ['Selected text: \x60\x60\x60\n'+words+'\n\x60\x60\x60'])].join('\n')
 const app={async click(id){
    amount++
    if(id===1||id===3)pop=id
    else if(id===5){pop=0;name='Compass'}
    else if(id===8)pop=0
    else if(id===2)focus=true
    else assert.fail('unknown click')
 },async setValue(id,v){assert.equal(id,2);symbol=v},
 async pressKey(k){assert.equal(k,'Return');focus=false}}
 const handle=list(app,{live:async()=>ui()})
 const [menu,glyph,number]=await handle.status(words)
 await assert.rejects(handle.open('Violet','style',menu))
 await assert.rejects(handle.open(words,'style','stale'))
 const first=await handle.open(words,'style',menu)
 assert.equal(first.length,1)
 unexpected=true
 await assert.rejects(handle.choose(words,first[0]))
 pop=0;unexpected=false
 let opts=await handle.open(words,'style',menu)
 const after=await handle.choose(words,opts[0])
 assert.match(after[0],/Compass/)
 await assert.rejects(handle.choose(words,opts[0]))
 opts=await handle.open(words,'number',number)
 assert.equal(opts.length,1)
 await handle.choose(words,opts[0])
 await assert.rejects(handle.change(words,'checkbox Delete'))
 await assert.rejects(handle.prepareSymbol(words,glyph,'\n'))
 await handle.prepareSymbol(words,glyph,'✺')
 assert.equal(focus,true)
 await handle.acceptSymbol(words,'✺')
 assert.equal(focus,false)
 await assert.rejects(handle.acceptSymbol(words,'✺'))
 assert.equal(amount,6)
}
check().then(()=>console.log('List helper checks passed')).catch(e=>{console.error(e);process.exitCode=1})

