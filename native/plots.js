// SPDX-License-Identifier: MPL-2.0
// Apple Pages 16 chart inspector. Declare in the authorized native REPL.
// work.live() verifies the exact staged URL before and after every action.
function pagesPlots(app,work,target) {
  const need=(v,msg)=>{if(!v)throw Error(msg)}
  const rows=a=>a.split('\n').map(x=>x.trim()).filter(x=>/^\d+ /.test(x))
  const value=s=>s.replace(/^\d+ /,'')
  const id=s=>Number(s.split(' ')[0])
  const one=(a,f)=>{
    const v=rows(a).filter(x=>!x.includes('(disabled')&&f(value(x)))
    need(v.length===1,'Missing or ambiguous inspector control')
    return v[0]
  }
  const {type}=target
  need(typeof type==='string'&&/^[a-zA-Z0-9 -]{1,60} Chart$/.test(type)&&Array.isArray(target.markers)&&
       target.markers.length&&target.markers.every(s=>typeof s==='string'&&s.trim()&&!s.includes('\n')),
       'Specify the exact chart type and at least one marker from its own body')
  const markers=target.markers.slice()
  const tabs=['Chart','Axis','Series','Segments','Wedges','Style','Arrange']
  const slider='Adjust the depth of the selected chart.'
  let pending=null
  function plot(a,selected=true) {
    const part=rows(a)
    const objects=part.filter(x=>/^layout item \(select(?:ed|able)\) Description: /.test(value(x)))
    const matches=objects.filter(x=>{
      const s=value(x)
      if(!s.includes('Description: '+type+',')||!s.includes('Interacting with the chart'))return false
      const i=part.indexOf(x)
      const rest=part.slice(i+1)
      const next=rest.findIndex(y=>/^(layout item |page \(|container (?:Formatter|Description: Footer)|toolbar$)/.test(value(y)))
      const sub=rest.slice(0,next===-1?rest.length:next).map(value)
      return sub.some(y=>y.startsWith('container '+type+' body,'))&&
             markers.every(k=>sub.some(y=>y.includes(k)))
    })
    need(matches.length===1,'Identify one chart from its own body and data')
    const obj=matches[0]
    const chosen=part.filter(x=>/^(?:layout item|table|image|group) \(selected\) /.test(value(x)))
    if(selected)need(chosen.length===1&&chosen[0]===obj,'Select that chart alone')
    return obj
  }
  function inspect(a,tab,menu=false) {
    plot(a)
    need(tabs.includes(tab)&&!a.includes('popover Secondary Actions:')&&
         a.includes('menu Secondary Actions: Cancel')===menu,'Check tab or popup state')
    one(a,x=>x==='radio button Description: '+tab+', Value: 1')
    one(a,x=>x.startsWith('radio button Description: Format,')&&x.includes('Value: 1'))
    const start=a.indexOf('container Formatter')
    const end=a.indexOf(' toolbar\n',start)
    need(start>0&&end>start,'Inspect the Format sidebar first')
    return a.slice(start,end)
  }
  async function select(){
    pending=null
    const a=await work.live(),obj=plot(a,false)
    need(!a.includes('menu Secondary Actions: Cancel')&&!a.includes('Is Editing'),'Finish the active edit first')
    if(!value(obj).startsWith('layout item (selected) '))await app.click(id(obj))
    const b=await work.live()
    return {selected:true,geometry:value(plot(b)).split('Size: ')[1]||null}
  }
  const controls=s=>rows(s).map(value).filter(x=>/^(?:text |checkbox |text field \(settable\)|pop up button |slider \(settable|radio button Help: |disclosure triangle |stepper )/.test(x))
  async function status(tab){return controls(inspect(await work.live(),tab))}
  async function tab(from,to){
    pending=null
    const a=await work.live()
    inspect(a,from)
    need(tabs.includes(to)&&from!==to,'Choose another chart inspector')
    await app.click(id(one(a,x=>x==='radio button Description: '+to+', Value: 0')))
    return status(to)
  }
  async function toggle(tab,old){
    pending=null
    const s=inspect(await work.live(),tab)
    const control=one(s,x=>x===old&&/^checkbox .+, Value: [01]$/.test(x))
    need(!old.startsWith('checkbox Caption,'),'Use the object caption workflow')
    await app.click(id(control))
    const b=inspect(await work.live(),tab)
    const after=old.slice(0,-1)+(old.endsWith('1')?'0':'1')
    one(b,x=>x===after)
    return after
  }
  function menuItems(s){
    const r=rows(s)
    const menu=one(s,x=>x==='menu Secondary Actions: Cancel')
    const list=[]
    for(const row of r.slice(r.indexOf(menu)+1)){
      const v=value(row)
      if(/^(?:button |radio button |text |disclosure triangle |checkbox |slider |stepper |text field |pop up button |scroll area |toolbar)/.test(v))break
      if(v.includes('(disabled')||v.includes('…')||v.includes('Secondary Actions:'))continue
      if(/(?:^|\s)p_symbolMenuItemSelected:/.test(v))continue
      if(/^(?:\(selected\) )?[A-Za-z0-9 %&+./-]+(?:, ID: p_[a-zA-Z]+:)?$/.test(v))list.push(row)
    }
    need(list.length>1&&list.filter(x=>value(x).startsWith('(selected) ')).length===1,
         'Use a labeled native popup with one current choice')
    return list
  }
  async function open(tab,old) {
    pending=null
    const s=inspect(await work.live(),tab)
    const c=one(s,x=>x===old&&x.startsWith('pop up button ')&&x.includes('Value: '))
    need(!/Change the chart type|Font family|Font typeface/.test(old),'Type or font changes need a separate review')
    await app.click(id(c))
    const b=inspect(await work.live(),tab,true)
    one(b,x=>x===old)
    const list=menuItems(b).map(value)
    pending={tab,old,list}
    return list
  }
  async function choose(item) {
    const job=pending
    pending=null
    need(job&&job.list?.includes(item)&&!item.startsWith('(selected) '),'Choose one inspected alternative')
    const s=inspect(await work.live(),job.tab,true)
    one(s,x=>x===job.old)
    const items=menuItems(s)
    need(JSON.stringify(items.map(value))===JSON.stringify(job.list),'Popup changed')
    const matches=items.filter(x=>value(x)===item)
    need(matches.length===1,'The option is ambiguous')
    await app.click(id(matches[0]))
    const a=inspect(await work.live(),job.tab)
    const label=item.split(', ID:')[0]
    const suffix=job.old.split('Value: ')[0].split('Help: ').pop()
    return value(one(a,x=>x.startsWith('pop up button ')&&x.includes(suffix+'Value: '+label)&&x.endsWith('Value: '+label)))
  }
  async function number(tab,old,input) {
    pending=null
    const s=inspect(await work.live(),tab)
    need(Number.isFinite(input)&&/^-?\d+(\.\d+)?$/.test(String(input))&&String(input).length<=16,
         'Supply a finite numeric value')
    const row=one(s,x=>x===old&&x.startsWith('text field (settable)')&&x.includes('Help: ')&&
                    /(?: Value: -?\d|Placeholder: Auto)/.test(x))
    const help=old.split('Help: ')[1].split(/, (?:Value|Placeholder):/)[0]
    need(!/prefix|suffix|name|title/i.test(help),'Choose a numeric chart field')
    await app.setValue(id(row),String(input))
    const b=await work.live()
    const r=one(inspect(b,tab),x=>x.startsWith('text field (settable)')&&x.includes('Help: '+help+', Value: '))
    const displayed=value(r).split(', Value: ')[1].split(', Placeholder:')[0]
    need(b.includes('The focused UI element is '+r)&&
         /^-?\d+(?:\.\d+)?(?:°|%| pt)?$/.test(displayed)&&parseFloat(displayed)===input,'Check focused numeric field')
    pending={tab,row:value(r),displayed}
    return displayed
  }
  async function commit(displayed) {
    const job=pending
    pending=null
    need(job&&displayed&&job.displayed===displayed,'Review number and units first')
    const a=await work.live(),row=one(inspect(a,job.tab),x=>x===job.row)
    need(a.includes('The focused UI element is '+row),'Field lost focus')
    await app.pressKey('Return')
    return value(one(inspect(await work.live(),job.tab),x=>x===job.row))
  }
  async function depth(old,target){
    pending=null
    const s=inspect(await work.live(),'Chart')
    const read=s=>one(s,x=>x.startsWith('slider (settable, float)')&&x.includes('Help: '+slider+', Value: '))
    const points=x=>Number(value(x).split('Value: ')[1])
    const c=read(s)
    need(type==='3D Column Chart'&&s.includes('Choose the bar shape., Value: Rectangle')&&
         Number.isFinite(old)&&Math.abs(points(c)-old)<.0001&&
         Number.isFinite(target)&&target>=0&&target<=100,'Check scene and previous depth')
    await app.setValue(id(c),String(target))
    const b=await work.live(),current=points(read(inspect(b,'Chart')))
    need(Math.abs(current-target)<.0001,'Inspect the actual slider value')
    return {depth:current,geometry:value(plot(b)).split('Size: ')[1]||null}
  }
  return {select,status,tab,toggle,open,choose,number,commit,depth}
}

