// SPDX-License-Identifier: MPL-2.0
// Use pagesWork(app,path) on a disposable staged copy. Review each return before continuing.
function pagesScene(app,work){
  const check=(x,msg)=>{if(!x)throw Error(msg)}
  const rows=a=>a.split('\n').map(s=>s.trim()).filter(s=>/^\d+ /.test(s))
  const one=(a,test)=>{
    const match=rows(a).filter(l=>test(l)&&!l.includes('(disabled'))
    check(match.length===1,'Expected exactly one visible control')
    return match[0]
  }
  const id=l=>Number(l.split(' ')[0])
  let selected=null,pending=null
  function target(a){
    check(selected,'Identify a model by filename and description')
    return one(a,l=>l.includes(' layout item (')&&l.includes('Description: 3D Object, '+selected+','))
  }
  const tab=a=>one(a,l=>l.includes('radio button Description: 3D Object, Value: '))
  const field=(a,axis)=>one(a,l=>l.includes('text field (settable) Help: Set the object’s angle of rotation around the '+axis+'-axis., Value: '))
  const value=l=>Number(/Value: (-?\d+)°,/.exec(l)?.[1])
  const focus=(a,axis)=>a.includes('The focused UI element is '+field(a,axis))
  function read(a){
    check(target(a).includes('layout item (selected)')&&a.includes('handle 3D reorientation')&&
          tab(a).endsWith('Value: 1')&&a.includes('scroll area 3D Object formatter')&&
          !a.includes(' Cut, ID: cut:'),'Check the 3D item, formatter and selection')
    const xyz=['X','Y','Z'].map(k=>value(field(a,k)))
    check(xyz.every(Number.isInteger),'Expected degree fields')
    return xyz
  }
  async function select(file,description){
    pending=null
    selected=null
    check(typeof file==='string'&&/^[^/\r\n,]+\.usdz$/i.test(file)&&typeof description==='string'&&
          !/[\r\n]/.test(description),'Check model name and description')
    selected=file+(description?', '+description:'')
    let a=await work.live()
    if(!target(a).includes('layout item (selected)')){
      await app.click(id(target(a)))
      a=await work.live()
    }
    check(target(a).includes('layout item (selected)')&&a.includes('handle 3D reorientation'),
          'Select the intended model first')
    if(tab(a).endsWith('Value: 0')){
      await app.click(id(tab(a)))
      a=await work.live()
    }
    return read(a)
  }
  async function input(axis,old,degrees){
    let a=await work.live()
    const pos=['X','Y','Z'].indexOf(axis), before=read(a)
    check(!pending&&pos!==-1&&before[pos]===old&&old!==degrees&&Number.isInteger(degrees)&&
          degrees>=0&&degrees<360,'Verify axis and actual integer degrees within 0–359')
    await app.click(id(field(a,axis)))
    a=await work.live()
    check(focus(a,axis)&&read(a)[pos]===old,'Wrong input focus')
    await app.pressKey('super+a')
    a=await work.live()
    check(focus(a,axis)&&read(a)[pos]===old&&a.includes('Selected text: \x60\x60\x60\n'+old+'°\n\x60\x60\x60'),
          'Selection changed')
    await app.typeText(String(degrees))
    a=await work.live()
    before[pos]=degrees
    const xyz=read(a),ready=focus(a,axis)&&String(xyz)===String(before)
    if(ready)pending={axis,degrees,xyz:String(xyz)}
    return {ready,xyz}
  }
  async function commit(axis,degrees){
    const a=await work.live()
    check(pending&&pending.axis===axis&&pending.degrees===degrees&&focus(a,axis)&&
          pending.xyz===String(read(a)),'Check the pending axis, focus and value')
    const expected=pending.xyz
    pending=null
    await app.pressKey('Return')
    const xyz=read(await work.live())
    return {confirmed:expected===String(xyz),xyz}
  }
  return {select,input,commit,status:async()=>read(await work.live())}
}

