// SPDX-License-Identifier: MPL-2.0
// Pages 16. Use with pagesWork in an authorized computer-use REPL.
// Selection is manual. No automatic save, document change or external calls.
function pagesLines(app,work) {
  const need=(v,s)=>{if(!v)throw Error(s)}
  const rows=a=>a.split('\n').map(s=>s.trim()).filter(s=>/^\d+ /.test(s))
  const label=x=>x.replace(/^\d+ /,'')
  const id=x=>Number(x.split(' ')[0])
  function one(a,rx) {
    const matches=rows(a).filter(x=>rx.test(label(x))&&!x.includes('(disabled'))
    need(matches.length===1,'Missing, disabled or ambiguous control')
    return matches[0]
  }
  const targets=a=>{
    need(!/Is Editing|Selected text:|popover Secondary Actions:|^\s*\d+ (?:sheet|alert|dialog)\b/m.test(a),'Finish the active edit first')
    const picked=rows(a).map(label).filter(x=>/^(layout item|image|group|table|cell) \(selected\)/.test(x))
    need(picked.length&&picked.every(x=>x.startsWith('layout item (selected) Description: ')&&x.includes('Position: ')),
      'Select the intended drawing or two isolated shapes')
    return picked.map(x=>x.split(', Secondary Actions:')[0])
  }
  const routes={Straight:'Straight Connection Line',Curve:'Curved Connection Line',Corner:'Right Angle Connection Line'}
  const tips=['None, Description: none','simple arrow','filled circle','filled diamond','open arrow',
              'filled arrow','filled square','open square','open circle','inverted arrow','line']
  const patterns=['Solid stroke','Short dash stroke','Medium dash stroke','Long dash stroke',
                  'Rounded dash stroke','Chalk','Feathered brush','Calligraphy','Dry brush','Pen']
  const selectors={
    Left:/^pop up button Description: Left line endpoint style, Help: Choose a type of endpoint\., Value: /,
    Right:/^pop up button Description: Right line endpoint style, Help: Choose a type of endpoint\., Value: /,
    stroke:/^pop up button (?:Description: Line type, )?Help: Choose a line style\., Value: /
  }
  const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b)
  const single=a=>{
    const items=targets(a)
    need(items.length===1,'Choose only one line')
    return items[0]
  }
  const offset=side=>new RegExp('^stepper Help: Set the distance between the '+side+' of the line and the edge of the object it’s connected to\\., Value: ')
  const val=x=>x.split('Value: ').at(-1).split(', Secondary Actions:')[0]
  function style(a){
    const target=single(a)
    one(a,/^radio button Description: Style, Value: 1$/)
    const data={target}
    for(const side of ['Left','Right','stroke'])data[side]=val(one(a,selectors[side]))
    const width=one(a,/^text field \(settable\) (?:Description: Stroke width, )?Help: Set the line width\., Value: /)
    data.width=val(width).split(', Placeholder:')[0]
    return data
  }
  function arrange(a){
    const target=single(a)
    one(a,/^radio button Description: Arrange, Value: 1$/)
    one(a,/^text Offset Connection Start End$/)
    const r=one(a,/^radio button Description: (?:Straight|Curve|Corner), Help: .+, Value: 1$/)
    const result={target,route:r.split('Description: ')[1].split(',')[0]}
    for(const k of ['start','end']){
      const step=one(a,offset(k))
      need(step.endsWith('Secondary Actions: Increment, Decrement'),'Unavailable gap control')
      const v=Number(val(step))
      need(Number.isFinite(v)&&v>=0,'Unrecognized offset')
      result[k]=v
    }
    return result
  }
  function pair(a){
    const items=targets(a)
    need(items.length===2&&items[0]!==items[1]&&items.every(x=>/(?:Rounded rectangle|Oval|Rectangle), Help: Size: /.test(x)),
         'Choose two distinct supported shapes')
    return items
  }
  let job=null
  async function prepare(expected,route){
    job=null
    const a=await work.live()
    need(Object.hasOwn(routes,route)&&same(pair(a),expected),'Review selection and route')
    await app.click(id(one(a,/^Insert$/)))
    const b=await work.state()
    menu(b,route)
    job={route,menu:b,targets:pair(a)}
    return {command:routes[route],targets:job.targets.slice()}
  }
  function menu(b,route){
    need(/^Window: "Work\.pages(?: — Edited)?", App: Pages\./m.test(b)&&
         /^0 Insert, Secondary Actions: Cancel/m.test(b),'Check work document and Insert menu')
    return one(b,new RegExp('^'+routes[route]+'$'))
  }
  async function insert(route){
    const task=job
    job=null
    const b=await work.state()
    need(task&&route===task.route&&b===task.menu,'Recheck the Insert menu')
    await app.click(id(menu(b,route)))
    const a=await work.live(),target=single(a)
    need(/Description: (?:Shape|.*connection line),/i.test(target),'Confirm new connection in Arrange')
    need(task.targets.every(x=>rows(a).filter(t=>label(t).startsWith(x.replace('(selected)','(selectable)'))).length===1),
         'Recheck both shapes after insertion')
    return {target,verifyInArrange:route}
  }
  async function reroute(old,to){
    const a=await work.live(),before=arrange(a)
    need(same(before,old)&&Object.hasOwn(routes,to)&&to!==old.route,'Review connector and new route')
    await app.click(id(one(a,new RegExp('^radio button Description: '+to+', Help: .+, Value: 0$'))))
    const result=arrange(await work.live())
    need(result.route===to&&result.start===old.start&&result.end===old.end,'Verify new offsets and route')
    return result
  }
  async function gap(old,side,command){
    const a=await work.live()
    need(['start','end'].includes(side)&&['Increment','Decrement'].includes(command)&&same(arrange(a),old),'Review side and current offset')
    await app.performSecondaryAction(id(one(a,offset(side))),command)
    const result=arrange(await work.live()),other=side==='start'?'end':'start'
    need(result[other]===old[other]&&result.route===old.route&&
         (result[side]-old[side])*(command==='Increment'?1:-1)>0,'Verify the actual change')
    return result
  }
  async function choose(old,side,to){
    const a=await work.live()
    need(Object.hasOwn(selectors,side)&&same(style(a),old)&&!a.includes('menu Secondary Actions: Cancel'),'Review line style')
    const options=side==='stroke'?patterns:tips
    const target=to==='none'&&side!=='stroke'?tips[0]:to
    need(options.includes(target)&&old[side]!==to,'Unknown or unchanged choice')
    await app.click(id(one(a,selectors[side])))
    const b=await work.live(),all=rows(b),i=all.indexOf(one(b,selectors[side]))
    need(single(b)===old.target&&all[i+1]?.includes('menu Secondary Actions: Cancel'),'Confirm the line menu')
    options.forEach((x,j)=>{
      const name=x===tips[0]?'none':x
      need(label(all[i+2+j]||'')===(old[side]===name?'(selected) ':'')+x,'Line choices or selection changed')
    })
    await app.click(id(all[i+2+options.indexOf(target)]))
    const result=style(await work.live())
    need(result[side]===to&&Object.keys(selectors).every(k=>k===side||result[k]===old[k]),'Check both endpoints and stroke')
    return result
  }
  return {pair:async()=>pair(await work.live()),prepare,insert,arrange:async()=>arrange(await work.live()),reroute,gap,
          style:async()=>style(await work.live()),choose}
}
