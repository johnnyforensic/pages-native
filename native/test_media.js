// SPDX-License-Identifier: MPL-2.0
const assert=require('node:assert/strict')
const fs=require('node:fs')
const vm=require('node:vm')
const helper=vm.runInNewContext(fs.readFileSync(__dirname+'/media.js','utf8')+'\npagesMedia',Object.create(null))
async function test(){
  let volume=.25,poster=.625,end='00:00:04.000',focus=false,selected=true,changed=false
  let gallery=false,at=1,names=['Night.png','Dawn.png','Noon.png']
  function snapshot(){
    if(changed)throw Error('wrong URL')
    const item='10 layout item ('+(selected?'selected':'selectable')+') Description: '
    if(gallery)return [
      item+'Series, Image gallery, Help: Size: 7.2 inches wide, Value: item '+at+' of 3, Current',
      '12 radio button Description: Gallery, Value: 1',
      '20 scroll area Drag images to reorder.', '21 table',
      ...names.flatMap((name,i)=>{
        const id=22+i*4
        const active=i+1===at
        return [id+' row ('+(active?'selected':'selectable')+')',
        (id+1)+' cell '+(active?'(selected) ':'')+'Secondary Actions: Re-order backward, Move to front, Re-order forward, Move to back',
        (id+2)+' image',(id+3)+' text '+name]
      }),
      '35 button Description: add, Help: Add images to the gallery.'].join('\n')
    const field='17 text field (settable) Description: End time, Value: '+end+', Placeholder: --:--:--.---'
    return [item+'Moving disk, Movie, Help: Press to toggle movie playback.',
      '12 radio button Description: Movie, Value: 1',
      '15 slider (settable, float) Description: Volume, Help: Adjust the volume., Value: '+volume,
      '16 slider (settable, float) Help: Adjusts the frame that is shown when the movie is not playing., Value: '+poster,
      field,(focus?'The focused UI element is '+field:'')].join('\n')
  }
  const app={
    async click(i){if(i===17)focus=true
      else if(gallery){assert.equal((i-22)%4,0);at=(i-22)/4+1}
      else assert.fail('unexpected click')},
    async setValue(i,x){if(i===15)volume=Number(x);else if(i===16)poster=Number(x);else assert.fail()},
    async pressKey(k){if(k==='Return')focus=false;else assert.equal(k,'super+a')},
    async typeText(t){assert(focus);end=t},
    async performSecondaryAction(i,m){assert.equal(i,27);assert.equal(m,'Move to front');names.unshift(names.splice(1,1)[0]);at=1}
  }
  const h=helper(app,{live:async()=>snapshot()})
  await assert.rejects(h.select('Movie','Elsewhere'))
  assert.equal((await h.select('Movie','Moving disk')).volume,.25)
  await assert.rejects(h.setLevel('volume',.3,.5))
  assert((await h.setLevel('volume',.25,.5)).confirmed)
  assert((await h.setLevel('poster',.625,.875)).confirmed)
  const t='00:00:02.750'
  await assert.rejects(h.inputTime('End time',end,'00:76:12.500'))
  assert((await h.inputTime('End time',end,t)).ready)
  await assert.rejects(h.commitTime('End time','00:00:01.750'))
  assert((await h.commitTime('End time',t)).confirmed)
  selected=false
  await assert.rejects(h.setLevel('volume',.5,.375))
  assert.equal(volume,.5)
  selected=true
  gallery=true
  assert.equal((await h.select('Gallery','Series')).count,3)
  await assert.rejects(h.slide(2,'Night.png'))
  assert((await h.slide(2,'Dawn.png')).confirmed)
  await assert.rejects(h.moveSlide(2,'Dawn.png','Remove'))
  assert((await h.moveSlide(2,'Dawn.png','Move to front')).confirmed)
  assert.equal((await h.status()).item,1)
  names[2]='Dawn.png'
  await assert.rejects(h.moveSlide(1,'Dawn.png','Move to back'))
  changed=true
  await assert.rejects(h.status())
  console.log('Media setting, selection, time, slide identity and reorder guards passed')
}
test().catch(e=>{console.error(e);process.exitCode=1})

