// SPDX-License-Identifier: MPL-2.0
// Whole-object operations on a single staged Work.pages. One chart or one
// small literal table. Remove only the just-created duplicate, never the original.
function pagesDuplicates(app,work,kind,markers) {
  const need=(v,why)=>{if(!v)throw Error(why)}
  const lines=a=>a.split('\n').map(x=>x.trim()).filter(x=>/^\d+ /.test(x))
  const text=x=>x.replace(/^\d+ /,'')
  const id=x=>Number(x.split(' ')[0])
  const one=(a,check)=>{
    const found=lines(a).filter(x=>!x.includes('(disabled')&&check(text(x)))
    need(found.length===1,'Missing or ambiguous control')
    return found[0]
  }
  need(['table','chart'].includes(kind)&&Array.isArray(markers)&&markers.length>=2&&
    markers.every(s=>typeof s==='string'&&s.trim()&&!/[\r\n]/.test(s))&&
    markers.length===new Set(markers).size,'Choose a type and two distinct markers inside it')
  const tags=markers.slice()
  const boundary=x=>/^(layout item|image|table|group|page) \(select(?:ed|able)\)/.test(text(x))||
    /^(container Formatter|container Description: Footer|toolbar$)/.test(text(x))
  const table=kind==='table'
  const isTarget=x=>table?/^table \(select(?:ed|able)\) .+?, \d+ rows, \d+ columns,/.test(text(x)):
    /^layout item \(select(?:ed|able)\) Description: [A-Za-z0-9 -]+ Chart,/.test(text(x))&&x.includes('Interacting with the chart')
  function items(a) {
    need(!/Is Editing|Selected text: |popover Secondary Actions:|menu Secondary Actions:|Formula result|sheet Description:/.test(a),
         'Finish editing or inspect formulas, popovers and selection')
    const r=lines(a), objects=r.filter(isTarget)
    need(objects.length>0&&objects.length<=2,'Use this helper on an isolated object')
    const selected=r.filter(x=>/^(?:layout item|image|table|group) \(selected\)/.test(text(x)))
    need(selected.length===1&&objects.includes(selected[0]),'Select the intended object alone')
    const cells=new Set(r.filter(x=>text(x).startsWith('cell (selected) ')).map(id))
    need(cells.size===0||(table&&objects.length===1&&cells.size===1),'Finish a cell edit or select the duplicate as a whole')
    return objects.map(x=>{
      const below=r.slice(r.indexOf(x)+1)
      const end=below.findIndex(boundary)
      const body=below.slice(0,end<0?undefined:end).map(text)
      const firstColumn=body.findIndex(x=>x.startsWith('column '))
      const own=table?body.slice(0,firstColumn<0?undefined:firstColumn).filter(x=>x.startsWith('cell ')):body
      need(tags.every(s=>own.some(z=>z.includes(s))),'Visible markers do not belong to this object')
      const row=text(x)
      const label=table?row.split(') ')[1].split(',')[0]:row.split('Description: ')[1].split(',')[0]
      const size=row.match(/Size: ([^,]+, [^,]+), Position: ([^,]+, [^,]+)/)
      need(size&&label,'Confirm size and placement')
      const signatures=table?own.map(x=>x.replace('cell (selected) ','cell ')):tags
      return {label,selected:selected[0]===x,size:size[1],position:size[2],count:signatures.length,
        signature:JSON.stringify(signatures),title:table?row.includes('Edit table title'):body.some(z=>z.startsWith('container Chart legend,'))}
    })
  }
  let original=null,copy=null,job=null
  const summary=rows=>rows.map(({signature,...v})=>v)
  const same=(a,b)=>['label','position','size','signature'].every(k=>a[k]===b[k])
  const status=async()=>summary(items(await work.live()))
  function pair(v) {
    need(v.length===2&&original&&copy&&same(v[0],original)&&v[0].title===original.title&&
         !v[0].selected&&v[1].selected&&same(v[1],copy),'Verify the original and its selected copy again')
  }
  async function title(old) {
    job=null
    const a=await work.live(),v=items(a)
    pair(v)
    need(typeof old==='boolean'&&v[1].title===old,'Check the title or legend on the second object')
    one(a,x=>x==='radio button Description: '+(table?'Table':'Chart')+', Value: 1')
    const prefix=table?'checkbox Title, Help: Select to show the table title., Value: ':
        'checkbox Legend, Help: Select to show the chart legend., Value: '
    const ctl=one(a,x=>x===prefix+Number(old))
    await app.click(id(ctl))
    const after=items(await work.live())
    pair(after)
    need(after[1].title!==old,'Title or legend did not change')
    return summary(after)
  }
  async function prepare(action,expected){
    job=null
    const v=items(await work.live())
    need(JSON.stringify(summary(v))===JSON.stringify(expected),'Review the exact current selection')
    if(action==='Duplicate Selection'){
      need(v.length===1&&!original&&v[0].selected,'Begin with one original')
    }else{
      need(action==='Delete','Choose Duplicate Selection or Delete')
      pair(v)
      need(copy.title!==v[1].title,'First distinguish the duplicate with its own legend or table title')
    }
    job={action,signature:JSON.stringify(v)}
    return {action,target:summary(v).at(-1)}
  }
  async function invoke(action){
    const task=job
    job=null
    need(task&&task.action===action,'Confirm a prepared action')
    const a=await work.live(),v=items(a)
    need(JSON.stringify(v)===task.signature,'Selection changed')
    await app.click(id(one(a,x=>x==='Edit')))
    const b=await work.state()
    need(/^Window: "Work\.pages(?: — Edited)?", App: Pages\./m.test(b)&&
         /^0 Edit, Secondary Actions: Cancel/m.test(b),'Check the work menu and document')
    const command=one(b,x=>x===action)
    await app.click(id(command))
    const result=itemsAfter(await work.live(),action)
    if(action==='Duplicate Selection'){
      need(result.length===2&&same(result[0],v[0])&&result[0].title===v[0].title&&
           result[1].signature===v[0].signature&&result[1].size===v[0].size&&
           (!table||result[1].label!==v[0].label),'Check both copies, placement and data')
      original=v[0]
      copy=result[1]
      pair(result)
      return summary(result)
    }
    need(result.remaining===1,'Review surviving object')
    original=copy=null
    return result
  }
  function itemsAfter(a,action) {
    if(action==='Duplicate Selection')return items(a)
    const r=lines(a).filter(isTarget)
    need(r.length===1&&text(r[0]).includes(original.label+',')&&
         r[0].includes('Size: '+original.size+', Position: '+original.position)&&
         tags.every(k=>a.includes(k))&&!a.includes('Is Editing'),'Inspect survivor before any save')
    return {remaining:1,verifyArchive:true}
  }
  return {status,prepare,invoke,...(table?{title}:{legend:title})}
}
