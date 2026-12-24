// SPDX-License-Identifier: MPL-2.0
const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs')
const lines=vm.runInNewContext(fs.readFileSync(__dirname+'/lines.js','utf8')+'\npagesLines',Object.create(null))
async function test(){
 let phase='pair',cmd='Insert',mode='Straight',start=0,end=0,left='none',right='none',menu=false,foreign=false
 const size='Help: Size: 2.1 inches wide, 1 inch tall, Position: 12.5% from left, 44% from top'
 const opts=['None, Description: none','simple arrow','filled circle','filled diamond','open arrow',
             'filled arrow','filled square','open square','open circle','inverted arrow','line']
 function live(){
   const sel=phase==='pair'?'selected':'selectable'
   const ui=['1 layout item ('+sel+') Description: Seed, Rounded rectangle, '+size,
             '2 layout item ('+sel+') Description: Flower, Oval, '+size,'3 Insert']
   if(phase!=='pair')ui.push('4 layout item (selected) Description: Shape, '+size)
   if(foreign)ui.push('5 group (selected) Other item')
   if(phase==='arrange'){
      ui.push('10 radio button Description: Arrange, Value: 1','11 text Offset Connection Start End')
      for(let [i,side] of ['start','end'].entries())ui.push((12+i)+' stepper Help: Set the distance between the '+side+' of the line and the edge of the object it’s connected to., Value: '+(i?end:start)+', Secondary Actions: Increment, Decrement')
      for(let [i,name] of ['Straight','Curve','Corner'].entries())ui.push((14+i)+' radio button Description: '+name+', Help: Switch route., Value: '+Number(mode===name))
   }
   if(phase==='style'){
      ui.push('20 radio button Description: Style, Value: 1','21 pop up button Description: Left line endpoint style, Help: Choose a type of endpoint., Value: '+left,
              '22 pop up button Description: Right line endpoint style, Help: Choose a type of endpoint., Value: '+right)
      if(menu){
        ui.push('29 menu Secondary Actions: Cancel')
        opts.forEach((x,i)=>ui.push((30+i)+' '+((i?x:'none')===right?'(selected) ':'')+x))
      }
      ui.push('23 pop up button Help: Choose a line style., Value: Solid stroke','24 text field (settable) Help: Set the line width., Value: 2 pt')
   }
   return ui.join('\n')
 }
 const state=()=>'Window: "Work.pages", App: Pages.\n0 '+cmd+', Secondary Actions: Cancel, Pick\n63 Straight Connection Line'
 const app={
   async click(i){
     if(i===3)return
     if(i===63){phase='arrange';return}
     if(i===15){mode='Curve';return}
     if(i===22){menu=true;return}
     if(menu&&i===35){right='filled arrow';menu=false;return}
     if(menu&&i===30){right='none';menu=false;return}
     assert.fail('unexpected click')
   },
   async performSecondaryAction(i,c){assert.equal(i,12);assert.equal(c,'Increment');start+=18}
 }
 const ui=lines(app,{live,state}),pair=await ui.pair()
 await assert.rejects(()=>ui.prepare(pair,'Other'))
 await ui.prepare(pair,'Straight')
 cmd='Edit'
 await assert.rejects(()=>ui.insert('Straight'))
 cmd='Insert'
 await ui.prepare(pair,'Straight')
 await ui.insert('Straight')
 const a=await ui.arrange()
 foreign=true
 await assert.rejects(()=>ui.reroute(a,'Curve'))
 foreign=false
 const b=await ui.reroute(a,'Curve')
 await assert.rejects(()=>ui.gap(a,'start','Increment'))
 assert.equal((await ui.gap(b,'start','Increment')).start,18)
 phase='style'
 const s=await ui.style()
 assert.equal((await ui.choose(s,'Right','filled arrow')).Right,'filled arrow')
 await assert.rejects(()=>ui.choose(s,'Right','none'))
 assert.equal((await ui.choose(await ui.style(),'Right','none')).Right,'none')
 console.log('Connection, offset and endpoint guards passed')
}
test().catch(e=>{console.error(e);process.exitCode=1})
