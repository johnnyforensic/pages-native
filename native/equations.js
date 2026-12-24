// SPDX-License-Identifier: MPL-2.0
// Pages 16. Use only on a verified Work.pages through the authorized CUA interface.
// Every irreversible-in-the-editor action is separate from input or selection.
// No file access, network, implicit save, focus changes to other apps or script execution.
function pagesEquations(app,work) {
  const need=(v,s)=>{if(!v)throw Error(s)}
  const rows=a=>a.split('\n').map(x=>x.trim()).filter(x=>/^\d+ /.test(x))
  const id=x=>Number(x.split(' ')[0])
  const label=x=>x.replace(/^\d+ /,'')
  function one(a,rx) {
    const v=rows(a).filter(x=>rx.test(label(x)))
    need(v.length===1,'Expected one equation control')
    return v[0]
  }
  const clean=s=>typeof s==='string'&&s.length&&s.length<=16384&&!/[\r\n\u0000-\u001f\u2028\u2029\ufffc]/.test(s)
  const selected=(a,s)=>{
    const target='\nSelected text: \x60\x60\x60\n'+s+'\n\x60\x60\x60'
    return a.endsWith(target)||a.includes(target+'\n\nNote:')
  }
  const input=/^text entry area \(settable\) Description: Equation Input, Help: Type or paste LaTeX or MathML\./
  const item=/^layout item \(selected\) Description: Math Expression,/
  const suffix=(x,s)=>x.endsWith('Value: '+s)||x.includes('Value: '+s+', Secondary Actions:')
  const bodyFocus=a=>!a.includes('The focused UI element is ')||
            /The focused UI element is \d+ text entry area .*Description: Body,/.test(a)
  function sheet(a,action,source) {
    need(/^0 sheet Secondary Actions: Raise/m.test(a)&&!a.includes('Description: alert'),
         'Expected Pages equation sheet')
    one(a,/^text Edit Equation$/)
    one(a,/^button Cancel$/)
    const field=one(a,input)
    need(a.includes('The focused UI element is '+field),'Equation Input lost focus')
    need(source?field.endsWith('Value: '+source):!field.includes('Value: '),'Check the complete equation input')
    const button=one(a,new RegExp('^button (?:\\(disabled\\) )?'+action+'$'))
    const spoken=rows(a).filter(x=>label(x).startsWith('text Description: Equation Preview, Value: '))
    need(spoken.length<=1,'More than one equation preview')
    const preview=spoken.length?label(spoken[0]).slice('text Description: Equation Preview, Value: '.length):''
    return {action,source,preview,enabled:!button.includes('(disabled)'),button:id(button)}
  }
  let job=null
  function menu(a) {
    need(/^Window: "Work\.pages(?: — Edited)?", App: Pages\./m.test(a)&&
         /^0 Insert, Secondary Actions: Cancel/m.test(a),'Check Work.pages and its Insert menu')
    return id(one(a,/^Equation…$/))
  }
  async function prepare(options) {
    job=null
    const a=await work.live()
    need(options&&(clean(options.slot)!==clean(options.layoutMarker)),'Choose a body slot or a layout marker')
    if(options.slot) {
      need(selected(a,options.slot)&&bodyFocus(a),'Select just the placeholder in the body')
      one(a,/^text entry area \(selectable, settable\) Description: Body,/)
      need(a.split('Selected text:')[0].split(options.slot).length===2,'Choose a unique body placeholder')
    } else {
      need(a.includes(options.layoutMarker)&&!/(?:Description: Body,|Is Editing|Selected text:|layout item \(selected\))/.test(a),
           'Finish text editing and deselect page objects first')
    }
    await app.click(id(one(a,/^Insert$/)))
    const b=await work.state()
    menu(b)
    job={phase:'menu',state:b,slot:options.slot,marker:options.layoutMarker}
    return {command:'Equation…',placement:options.slot?'body':'page'}
  }
  async function open() {
    const old=job
    job=null
    const b=await work.state()
    need(old?.phase==='menu'&&old.state===b,'Recheck the Insert menu')
    await app.click(menu(b))
    const a=await work.state()
    const x=sheet(a,'Insert','')
    need(!x.enabled,'Check the empty editor')
    job={...old,phase:'editor',state:a,action:'Insert',source:''}
    return {editor:true,empty:true}
  }
  async function inspect(preview,source,point) {
    job=null
    const a=await work.live()
    need(clean(preview)&&clean(source),'Supply expected source and accessible wording')
    let target
    if(point===undefined) {
      const row=one(a,item)
      need(suffix(row,preview)&&!a.includes('Is Editing'),'Check the selected equation')
      target=id(row)
    } else {
      // Inline equations can lack a separate AX control. Use a fresh app screenshot only.
      need(Array.isArray(point)&&point.length===2&&point.every(x=>Number.isFinite(x)&&x>0)&&
           a.split('[attachment: '+preview+']').length===2&&!a.includes('Is Editing'),
           'Locate a unique visible inline expression before double-clicking')
      target=point
    }
    await app.click(target,{clickCount:2})
    const b=await work.state()
    const x=sheet(b,'Update',source)
    need(!x.enabled&&x.preview===preview,'Review the reopened equation')
    job={phase:'editor',state:b,action:'Update',source,inline:Array.isArray(point)}
    return {sourceVerified:true,previewVerified:true}
  }
  async function type(source) {
    const old=job
    job=null
    let a=await work.state()
    need(old?.phase==='editor'&&old.state===a&&clean(source)&&source!==old.source,
         'Review the equation editor and use new single-line markup')
    const before=sheet(a,old.action,old.source)
    need(!before.enabled,'Editor changed since inspection')
    if(old.action==='Update') {
      await app.pressKey('super+a')
      a=await work.state()
      sheet(a,old.action,old.source)
      need(selected(a,old.source),'All original markup must be selected')
    }
    if(source.length>60||source.includes('<'))await app.paste(source,{format:'text'})
    else await app.typeText(source)
    const b=await work.state()
    const result=sheet(b,old.action,source)
    job={...old,phase:'review',state:b,source}
    return {action:result.action,sourceMatches:true,enabled:result.enabled,preview:result.preview}
  }
  async function commit(source,preview) {
    const old=job
    job=null
    const a=await work.state()
    need(old?.phase==='review'&&old.state===a&&clean(preview)&&source===old.source,
         'Review actual source and preview before committing')
    const x=sheet(a,old.action,source)
    need(x.enabled&&preview===x.preview,'Missing or different equation preview')
    await app.click(x.button)
    const b=await work.live()
    if(old.slot||old.inline) {
      need(b.includes('[attachment: '+preview+']')&&(!old.slot||!b.includes(old.slot)),
           'Inspect the new body attachment before saving')
    } else {
      need(suffix(one(b,item),preview)&&(!old.marker||b.includes(old.marker)),'Inspect the new floating equation')
    }
    return {documentVerified:true,previewVerified:true,saveRequired:true}
  }
  async function cancel() {
    const old=job
    job=null
    const a=await work.state()
    need(old&&['editor','review'].includes(old.phase)&&old.state===a,'Check the equation sheet manually')
    sheet(a,old.action,old.source)
    await app.click(id(one(a,/^button Cancel$/)))
    await work.live()
    return {closed:true}
  }
  return {prepare,open,inspect,type,commit,cancel}
}
