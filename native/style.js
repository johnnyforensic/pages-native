// SPDX-License-Identifier: MPL-2.0
// Inspector steps on an exact selection. Never change application preferences.
function pagesStyle(app,work){
  const need=(v,msg)=>{if(!v)throw Error(msg)}
  const lines=a=>a.split('\n').map(l=>l.trim()).filter(l=>/^\d+ /.test(l)&&!l.includes('(disabled'))
  const only=(a,f)=>{
    const found=lines(a).filter(f)
    need(found.length===1,'Missing or ambiguous inspector control')
    return Number(found[0].split(' ')[0])
  }
  const value=l=>l.replace(/^\d+ /,'')
  function verify(a,words){
    need(words&&!words.includes('\n')&&a.includes('\nSelected text: '+'\x60\x60\x60\n'+words+'\n\x60\x60\x60')&&
         !a.includes('menu Secondary Actions: Cancel'),'Inspect the current text selection in the document')
  }
  function inspect(a){
    return lines(a).filter(l=>/Paragraph styles,|Stepper|stepper|incrementor|Update all paragraphs|checkbox /.test(l)).map(value)
  }
  async function status(words){
    const a=await work.live()
    verify(a,words)
    return inspect(a)
  }
  async function step(words,row,action){
    const a=await work.live()
    verify(a,words)
    need(['Increment','Decrement'].includes(action)&&row.includes('Secondary Actions:')&&
         row.includes(action)&&/stepper|incrementor/i.test(row),'Choose an enabled inspector step')
    await app.performSecondaryAction(only(a,l=>value(l)===row),action)
    return await status(words)
  }
  async function toggle(words,row){
    const a=await work.live()
    verify(a,words)
    need(/^checkbox (Description: )?(Prevent widow|Keep |Start paragraph|Hyphen|Line |Border )/.test(row)&&
         /Value: [01]$/.test(row),'Inspect the current paragraph option')
    await app.click(only(a,l=>value(l)===row))
    return await status(words)
  }
  async function update(words,name,marker,scope){
    const a=await work.live()
    verify(a,words)
    need(scope==='document'&&name&&marker&&lines(a).some(l=>value(l)===marker),
         'Confirm the current override and document scope')
    only(a,l=>value(l).includes(' '+name+'*  selected, Paragraph styles,'))
    await app.click(only(a,l=>l.includes('button Update, Help: Update all paragraphs that use this style')))
    return await status(words)
  }
  return {status,step,toggle,update}
}

