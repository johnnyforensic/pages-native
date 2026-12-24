// SPDX-License-Identifier: MPL-2.0
// Declare after pagesWork. Use only on an authorized offline Work.pages.
// Read actual selection and revision state before a separate decision call.
// Deliberately no mass accept, mass reject, deletion or sharing command.
function pagesReview(app, work) {
  const guard=(ok,msg)=>{if(!ok)throw Error(msg)}
  const rows=a=>a.split('\n').map(s=>s.trim()).filter(s=>/^\d+ /.test(s))
  const find=(a,rx)=>{
    const matches=rows(a).filter(s=>rx.test(s)&&!/\(disabled[),]/.test(s))
    guard(matches.length===1,'Choose a unique active review control')
    return Number(matches[0].split(' ')[0])
  }
  const value=a=>rows(a).find(s=>/switch Description: Tracking, Help: Pause or resume tracking changes\., Value: [01]$/.test(s))?.slice(-1)
  const summary=a=>({
    tracking: value(a)===undefined?'unknown':value(a)==='1'?'on':'paused',
    display:rows(a).find(s=>s.includes('menu button Description: Change tracking options,'))?.split('Value: ')[1]||'unspecified',
    canAccept:rows(a).some(s=>/button +Accept *, Description: Accept, Help: Accept all changes to the selected text\.$/.test(s)),
    canReject:rows(a).some(s=>/button +Reject *, Description: Reject, Help: Reject all changes to the selected text\.$/.test(s)),
    commentsVisible:rows(a).some(s=>s.includes('Value: Comments & Changes'))
  })
  const selected=(a,v)=>a.includes('\nSelected text: ' + '\x60\x60\x60\n' + v + '\n\x60\x60\x60')
  const status=async()=>summary(await work.live())
  let change=null, pending=null
  const plain=v=>typeof v==='string' && v.trim().length>0 && !/[\u0000-\u001f\u007f]/.test(v)
  async function pause(want) {
    const a=await work.live()
    guard(typeof want==='boolean' && value(a)===(want?'1':'0'),'Confirm the live tracking switch')
    await app.click(find(a,/switch Description: Tracking, Help: Pause or resume tracking changes\./))
    const b=await work.live()
    guard(value(b)===(want?'0':'1'),'Tracking switch did not change as expected')
    return summary(b)
  }
  async function display(mode) {
    const id={markup:'Markup',final:'Final','markup-without-deletions':'MarkupWithoutDeletions'}
    guard(Object.hasOwn(id,mode),'Choose a view')
    let a=await work.live()
    await app.click(find(a,/menu button Description: Change tracking options,/))
    a=await work.live()
    guard(a.includes('menu Secondary Actions: Cancel'),'Tracking menu missing')
    await app.click(find(a,new RegExp('ID: changeTrackingShow'+id[mode]+':$')))
    return status()
  }
  async function selectChange(raw,context,bodyNode=1) {
    change=null
    guard(plain(raw)&&plain(context)&&context.split(raw).length===2 && context!==raw,
          'Use the exact raw revision and one unique surrounding phrase')
    const a=await work.live()
    const candidates=rows(a).filter(l=>/text entry area \(selectable, settable\) Description: Body,/.test(l))
    guard(Number.isInteger(bodyNode)&&bodyNode>=1&&bodyNode<=candidates.length&&a.includes(context),
          'Check current visible body entries and context')
    guard(value(a)!==undefined,'Tracking toolbar not found')
    const id=Number(candidates[bodyNode-1].split(' ')[0])
    const snippet=a.split(candidates[bodyNode-1].split('Value:')[0]).at(-1)
                    .split(/\n\s*\d+ (?:text entry area|container|scroll bar|group|button|page |image )/)[0]
    guard(snippet.includes(context)&&snippet.split(raw).length===2,'Use a unique revision in this body entry')
    await app.selectText(id,raw)
    const b=await work.live()
    const s=summary(b)
    const exact=selected(b,raw)&&b.includes(context)
    if(exact&&s.canAccept&&s.canReject)change={raw,context,id,view:s.display}
    return {exact,bodyNode,ready:!!change,...s}
  }
  async function decide(action,raw,context,expected) {
    const a=await work.live()
    guard(plain(expected) && expected!==context && !a.split(context).join('').includes(expected) &&
          (action==='Accept'||action==='Reject') &&
          change && raw===change.raw && context===change.context &&
          selected(a,raw) && a.includes(context) && change.view===summary(a).display &&
          rows(a).some(l=>l.startsWith(change.id+' text entry area (selectable, settable) Description: Body,')),
          'Reselect the exact verified revision and confirm the expected result')
    change=null
    await app.click(find(a,new RegExp('button +'+action+' *, Description: '+action+
                                       ', Help: '+action+' all changes to the selected text\\.$')))
    const b=await work.live()
    return {expected:b.includes(expected),originalGone:!b.includes(context),...summary(b)}
  }
  const contains=(a,t)=>rows(a).filter(s=>s.endsWith(' text entry area '+t)).length===1
  async function reply(parent) {
    const a=await work.live()
    guard(plain(parent)&&contains(a,parent)&&summary(a).commentsVisible,
          'Show the one verified thread in Comments & Changes')
    const id=find(a,/^\d+ button Reply$/)
    const l=rows(a), at=l.findIndex(s=>s===id+' button Reply')
    guard(l.slice(at+1,at+4).some(s=>s.endsWith(' text entry area '+parent)),
          'The reply button is not beside the intended message')
    await app.click(id)
    const b=await work.live()
    guard(/^The focused UI element is \d+ text entry area \(settable\)$/m.test(b)&&contains(b,parent),
          'Check the focused reply box')
    pending={parent}
    return {emptyReplyFocused:true}
  }
  async function enterReply(parent,v) {
    const a=await work.live()
    guard(pending?.parent===parent && contains(a,parent)&&plain(v)&&
          /^The focused UI element is \d+ text entry area \(settable\)$/m.test(a),
          'Verify the focused empty editor and parent')
    await app.typeText(v)
    const b=await work.live()
    const id=find(b,/^\d+ text entry area \(settable\) /)
    const ready=rows(b).includes(id+' text entry area (settable) '+v)&&contains(b,parent)
    pending=ready?{parent,v,id}:null
    return {ready}
  }
  async function finishReply(parent,v) {
    const a=await work.live()
    guard(pending?.parent===parent && pending.v===v && contains(a,parent) &&
          rows(a).includes(pending.id+' text entry area (settable) '+v),
          'Check the exact reply again before committing')
    pending=null
    await app.click(find(a,/^\d+ button Done$/))
    const b=await work.live()
    return {parentVisible:contains(b,parent),replyVisible:contains(b,v)}
  }
  return {status,pause,display,selectChange,decide,reply,enterReply,finishReply}
}

