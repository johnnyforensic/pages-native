// SPDX-License-Identifier: MPL-2.0
const vm=require('node:vm')
const fs=require('node:fs')
const assert=require('node:assert/strict')
const helper=vm.runInNewContext(fs.readFileSync(__dirname+'/review.js','utf8')+'\npagesReview',Object.create(null))
const prefix='0 standard window Work.pages\n42 switch Description: Tracking, Help: Pause or resume tracking changes., Value: 1\n'
const body='21 text entry area (selectable, settable) Description: Body, Value: SevenEight moths\n'
const accept='32 button  Accept , Description: Accept, Help: Accept all changes to the selected text.\n'
const reject='33 button  Reject, Description: Reject, Help: Reject all changes to the selected text.\n'
const menu='31 menu button Description: Change tracking options, Value: Markup\n'
const panel='11 button Help: Choose, Value: Comments & Changes\n13 button Reply\n14 button Delete\n15 text entry area Check the date.\n'
const editor='11 button Help: Choose, Value: Comments & Changes\n13 button Done\n15 text entry area Check the date.\n17 text entry area (settable)\nThe focused UI element is 17 text entry area (settable)'
const start=prefix+body+accept+reject+menu
let a=start,writes=0,actions=0
const selection='\nSelected text: \x60\x60\x60\nSevenEight\n\x60\x60\x60'
const app={
  async selectText(i,x){assert.equal(i,21);assert.equal(x,'SevenEight');a+=selection},
  async click(i){
    actions++
    if(i===42)a=a.replace('Value: 1','Value: 0')
    else if(i===32)a=start.replace('SevenEight','Eight')
    else if(i===31)a+='\n44 menu Secondary Actions: Cancel\n45 Final, ID: changeTrackingShowFinal:'
    else if(i===45)a=start.replace('Value: Markup','Value: Final')
    else if(i===13&&a.includes('button Reply'))a=start+editor
    else if(i===13&&a.includes('button Done'))a=start+panel+'18 text entry area It was Monday.\n'
    else assert.fail('unexpected command')
  },
  async typeText(v){writes++;a=a.replace('17 text entry area (settable)\n','17 text entry area (settable) '+v+'\n')}
}
async function main(){
  const work={async live(){if(a.startsWith('other'))throw Error('changed window');return a}}
  const r=helper(app,work), original='SevenEight moths'
  assert.equal((await r.pause(true)).tracking,'paused')
  await assert.rejects(()=>r.pause(true))
  assert.equal((await r.display('final')).display,'Final')
  await assert.rejects(()=>r.display('reject-all'))
  a=start
  await assert.rejects(()=>r.selectChange('SevenEight','unrelated'))
  assert((await r.selectChange('SevenEight',original)).ready)
  a=a.replace('SevenEight moths','SevenEight colors')
  await assert.rejects(()=>r.decide('Accept','SevenEight',original,'Moths'))
  a=start
  await r.selectChange('SevenEight',original)
  await assert.rejects(()=>r.decide('Accept All','SevenEight',original,'Moths'))
  const decision=await r.decide('Accept','SevenEight',original,'Eight moths')
  assert(decision.expected && decision.originalGone)
  a=start+panel
  const parent='Check the date.', message='It was Monday.'
  await assert.rejects(()=>r.reply('Other'))
  assert((await r.reply(parent)).emptyReplyFocused)
  await assert.rejects(()=>r.enterReply(parent,'bad\nempty'))
  assert((await r.enterReply(parent,message)).ready)
  await assert.rejects(()=>r.finishReply(parent,'other'))
  assert((await r.finishReply(parent,message)).replyVisible)
  await assert.rejects(()=>r.finishReply(parent,message))
  a='other'
  await assert.rejects(()=>r.reply(parent))
  assert.equal(writes,1);assert.equal(actions,6)
  console.log('Review selection, pause, display, decision and reply guards passed')
}
main().catch(e=>{console.error(e);process.exitCode=1})

