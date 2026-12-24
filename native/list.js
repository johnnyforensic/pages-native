// SPDX-License-Identifier: MPL-2.0
// Guarded operations on the Pages 16 list inspector. Use with pagesWork.
// Return the live controls for review. Never infer a selection by row number.
function pagesList(app,work) {
  const need=(x,msg)=>{if(!x)throw Error(msg)}
  const value=x=>x.replace(/^\d+ /,'')
  const rows=a=>a.split('\n').map(s=>s.trim()).filter(x=>/^\d+ /.test(x)&&!x.includes('(disabled'))
  function exact(a,pred) {
    const hits=rows(a).filter(x=>pred(value(x)))
    need(hits.length===1,'Missing or ambiguous list control')
    return Number(hits[0].split(' ')[0])
  }
  const style=x=>x.startsWith('pop up button ')&&x.includes('Help: Choose a list style.')
  const number=x=>x.startsWith('pop up button Description: Bullet type, Help: Choose a number format for the list., Value: ')
  const glyph=x=>x.startsWith('combo box (settable) Description: Bullet type, Help: Choose a bullet,')
  const selected=(a,t)=>t&&typeof t==='string'&&!t.includes('\x60\x60\x60')&&
     a.includes('\nSelected text: \x60\x60\x60\n'+t+'\n\x60\x60\x60')
  const choices=(a,kind)=>rows(a).map(value).filter(x=>kind==='style'?
    x.startsWith('button Help: Press to apply the selected style., Value:  '):
    !x.startsWith('(selected)')&&/,\s*Description: (Numeric|Uppercase|Lowercase) (Roman |English )?character (with |surrounded )/.test(x))
  const controls=a=>rows(a).map(value).filter(x=>style(x)||number(x)||glyph(x)||
      /Tiered Numbers|Increase Indent|Decrease Indent|Starting number|Continue from previous|Start from:|Bullet Indent|Text Indent|Bullet Size|Align with Text/.test(x))
  const state=async text=>{
    const a=await work.live()
    need(selected(a,text)&&!a.includes('menu Secondary Actions: Cancel')&&
         !a.includes('Help: Press to apply the selected style.'),'Recheck the document selection')
    exact(a,style)
    return a
  }
  let pending=null,typed=null
  const status=async text=>controls(await state(text))
  async function open(text,kind,expected) {
    pending=typed=null
    const a=await state(text)
    need(kind==='style'||kind==='number','Select style or number')
    const matches=kind==='style'?style:number
    await app.click(exact(a,x=>matches(x)&&x===expected))
    const b=await work.live()
    const list=choices(b,kind)
    need(list.length&&rows(b).map(value).includes(expected),'Inspect menu and current setting')
    pending={text,kind,expected,list}
    return list
  }
  async function choose(text,entry) {
    const job=pending
    pending=null
    need(job&&text===job.text&&job.list.includes(entry),'Inspect a fresh menu and choose its exact row')
    const a=await work.live()
    need(JSON.stringify(choices(a,job.kind))===JSON.stringify(job.list)&&
         rows(a).map(value).includes(job.expected)&&(!a.includes('Selected text:')||selected(a,text)),
         'List menu or text selection changed')
    await app.click(exact(a,x=>x===entry))
    return await status(text)
  }
  async function change(text,row) {
    pending=typed=null
    const a=await state(text)
    need(/^(checkbox|radio button) /.test(row)&&
      /Tiered Numbers|Increase Indent|Decrease Indent|Continue from previous|Start from:/.test(row),
      'Select an enabled numbering or nesting option')
    await app.click(exact(a,x=>x===row))
    return await status(text)
  }
  async function prepareSymbol(text,row,symbol) {
    pending=typed=null
    const a=await state(text)
    need(glyph(row)&&typeof symbol==='string'&&/^[^\p{C}\s,]{1,8}$/u.test(symbol),
         'Choose a visible short symbol')
    await app.setValue(exact(a,x=>x===row),symbol)
    const b=await work.live()
    const target=x=>glyph(x)&&x.includes('Value: '+symbol+',')
    await app.click(exact(b,target))
    const c=await work.live()
    need(focus(c,symbol),'Inspect value and bullet control focus')
    typed={text,symbol}
    return controls(c)
  }
  const focus=(a,symbol)=>a.split('\n').some(x=>x.startsWith('The focused UI element is ')&&
    x.includes('combo box (settable) Description: Bullet type,')&&x.includes('Value: '+symbol+','))
  async function acceptSymbol(text,symbol) {
    const job=typed
    typed=null
    need(job&&job.text===text&&job.symbol===symbol&&focus(await work.live(),symbol),
         'Inspect the staged bullet character and focus before confirming it')
    await app.pressKey('Return')
    return controls(await work.live())
  }
  return {status,open,choose,change,prepareSymbol,acceptSymbol}
}

