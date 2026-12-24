// SPDX-License-Identifier: MPL-2.0
// Declare after pagesWork in the authorized Mac app REPL.
// Use unique descriptions on a visible page of the verified offline Work.pages.
// This helper never starts playback or recording, and never opens a file picker.
function pagesMedia(app,work){
  const guard=(ok,msg)=>{if(!ok)throw Error(msg)}
  const rows=a=>a.split('\n').map(s=>s.trim()).filter(s=>/^\d+ /.test(s))
  const one=(a,match)=>{
    const hit=rows(a).filter(x=>match(x)&&!x.includes('(disabled'))
    guard(hit.length===1,'Missing or ambiguous control')
    return hit[0]
  }
  const id=s=>Number(s.split(' ')[0])
  const label=(line,k,d)=>line.includes(' layout item (') &&
    (k==='Gallery'?line.includes('Description: '+(d?d+', ':'')+'Image gallery,'):
     line.includes('Description: '+d+', '+k+','))
  const radio=(a,k)=>one(a,l=>l.includes(' radio button Description: '+k+', Value: '))
  let selection, pending
  function selected(a,inspector=true){
    guard(selection,'Confirm a single item first')
    const {kind,description}=selection
    const target=one(a,l=>label(l,kind,description))
    guard(target.includes('layout item (selected)') &&
          rows(a).filter(l=>l.includes('layout item (selected)')&&!l.includes(', Textbox,')).length===1 &&
          (!inspector||radio(a,kind).endsWith('Value: 1')) &&
          !rows(a).some(l=>l.includes(' Cut, ID: cut:')),'Selection, menu or inspector changed')
    return target
  }
  const get=(a,rx)=>rx.exec(a)?.[1]
  const time=(a,k)=>one(a,l=>l.includes(' text field (settable) Description: '+k+', Value: '))
  function slideRows(a){
    const list=rows(a), start=list.findIndex(l=>l.includes('scroll area Drag images to reorder.'))
    const stop=list.findIndex(l=>l.includes('Help: Add images to the gallery.'))
    guard(start>=0&&stop>start,'Gallery formatter not found')
    const entries=[]
    for(let i=start+1;i<stop;i++)if(/^\d+ row \((selected|selectable)\)$/.test(list[i])){
      guard(/^\d+ cell/.test(list[i+1])&&/^\d+ image/.test(list[i+2])&&/^\d+ text /.test(list[i+3]),
            'Unknown thumbnail row')
      entries.push({row:id(list[i]),cell:list[i+1],selected:list[i].endsWith('(selected)'),
                    name:list[i+3].replace(/^\d+ text /,'')})
    }
    guard(entries.length>0&&entries.filter(x=>x.selected).length===1,'Select one gallery thumbnail')
    return entries
  }
  function read(a){
    const obj=selected(a),k=selection.kind
    if(k==='Gallery'){
      const slides=slideRows(a)
      const n=slides.findIndex(x=>x.selected)+1
      guard(obj.includes('Value: item '+n+' of '+slides.length+','),'Item counter mismatch')
      return {kind:k,item:n,count:slides.length,
              individual:a.includes('Individual caption per image, Help: Select to use a different caption for each image., Value: 1'),
              shared:a.includes('Same caption for all images, Help: Select to use the same caption for all images., Value: 1')}
    }
    const result={kind:k,volume:Number(get(a,/slider \(settable, float\) Description: Volume, [^\n]*Value: ([0-9.]+)/)),
                  start:get(a,/text field \(settable\) Description: Start time, Value: ([\d:.]+)/),
                  end:get(a,/text field \(settable\) Description: End time, Value: ([\d:.]+)/),
                  poster:get(a,/text field \(settable\) Description: Poster frame, Value: ([\d:.]+)/)}
    guard(Number.isFinite(result.volume),'Open the media inspector first')
    return result
  }
  async function select(kind,description){
    selection=null
    pending=null
    guard(['Movie','Audio','Gallery'].includes(kind)&&typeof description==='string'&&
          (kind==='Gallery'||description.length>0)&&!/[\r\n]/.test(description),'Check the exact label and type')
    let a=await work.live()
    const item=one(a,l=>label(l,kind,description))
    if(!item.includes('layout item (selected)')){
      if(kind==='Gallery')await app.click(id(item))
      else await app.click(id(item),{mouseButton:'right'})
      a=await work.live()
      if(kind!=='Gallery'){
        guard(rows(a).some(l=>l.includes(' Cut, ID: cut:'))&&
              one(a,l=>label(l,kind,description)).includes('layout item (selected)'),'Review the open menu')
        await app.pressKey('Escape')
        a=await work.live()
      }
    }
    selection={kind,description}
    selected(a,false)
    if(radio(a,kind).endsWith('Value: 0')){
      await app.click(id(radio(a,kind)))
      a=await work.live()
    }
    return read(a)
  }
  async function status(){return read(await work.live())}
  async function setLevel(key,before,after){
    const a=await work.live()
    selected(a)
    guard(!pending&&['volume','poster'].includes(key)&&selection.kind!=='Gallery'&&
          (selection.kind==='Movie'||key==='volume')&&Number.isFinite(after)&&after>=0&&
          (key==='volume'?after<=1:after<1)&&after!==before,'Check media slider and fractional value')
    const field=l=>l.includes('slider (settable, float) '+(key==='volume'?'Description: Volume,':
                          'Help: Adjusts the frame that is shown when the movie is not playing.'))
    const value=l=>Number(get(l,/Value: ([0-9.]+)/))
    const current=one(a,field)
    guard(before===value(current),'Slider value changed')
    await app.setValue(id(current),String(after))
    const b=await work.live()
    return {confirmed:Math.abs(value(one(b,field))-after)<0.0001,...read(b)}
  }
  async function inputTime(key,old,value){
    const a=await work.live()
    selected(a)
    guard(!pending&&selection.kind!=='Gallery'&&['Start time','End time','Poster frame'].includes(key)
          &&typeof value==='string'&&/^\d\d:[0-5]\d:[0-5]\d\.\d{3}$/.test(value)&&value!==old,
          'Use an exact media time, including milliseconds')
    const entry=time(a,key)
    guard(entry.includes('Value: '+old+','),'Time changed')
    await app.click(id(entry))
    const b=await work.live()
    selected(b)
    guard(b.includes('The focused UI element is '+time(b,key))&&time(b,key).includes('Value: '+old+','),
          'Incorrect time field focus')
    await app.pressKey('super+a')
    const c=await work.live()
    selected(c)
    guard(c.includes('The focused UI element is '+time(c,key)),'Focus moved')
    await app.typeText(value)
    const d=await work.live()
    selected(d)
    const ready=d.includes('The focused UI element is '+time(d,key))&&time(d,key).includes('Value: '+value+',')
    if(ready)pending={key,value}
    return {ready,key,...read(d)}
  }
  async function commitTime(key,value){
    const a=await work.live()
    selected(a)
    guard(pending&&pending.key===key&&pending.value===value&&a.includes('The focused UI element is '+time(a,key))
        &&time(a,key).includes('Value: '+value+','),'Verify the exact focused media setting')
    pending=null
    await app.pressKey('Return')
    const b=await work.live()
    return {confirmed:time(b,key).includes('Value: '+value+','),...read(b)}
  }
  async function slide(n,filename){
    const a=await work.live()
    guard(read(a).kind==='Gallery'&&Number.isInteger(n),'Select the gallery first')
    const rows=slideRows(a)
    guard(rows[n-1]?.name===filename&&rows.filter(x=>x.name===filename).length===1,'Choose a unique filename and index')
    if(!rows[n-1].selected)await app.click(rows[n-1].row)
    const b=await work.live()
    return {confirmed:slideRows(b)[n-1]?.selected&&slideRows(b)[n-1]?.name===filename,...read(b)}
  }
  async function moveSlide(n,filename,method){
    const a=await work.live()
    guard(read(a).item===n && ['Move to front','Move to back','Re-order backward','Re-order forward'].includes(method),
          'Inspect and confirm the selected thumbnail before reordering')
    const slides=slideRows(a), names=slides.map(x=>x.name)
    const row=slides[n-1]
    guard(new Set(names).size===names.length&&row.name===filename&&row.selected&&row.cell.includes(method),
          'Unsupported reorder or unexpected selection')
    const to=method==='Move to front'?1:method==='Move to back'?slides.length:method==='Re-order backward'?n-1:n+1
    guard(to>0&&to<=names.length&&to!==n,'Invalid destination')
    names.splice(n-1,1)
    names.splice(to-1,0,filename)
    await app.performSecondaryAction(id(row.cell),method)
    const b=await work.live(),current=slideRows(b)
    return {confirmed:current.length===names.length&&current.every((s,i)=>s.name===names[i])&&
                      current[to-1].selected,...read(b)}
  }
  return {select,status,setLevel,inputTime,commitTime,slide,moveSlide}
}
