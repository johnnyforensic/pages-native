// SPDX-License-Identifier: MPL-2.0
// Pages 16. Use pagesWork.live() on a staged Work.pages. Never derive cell
// identity from value alone. A grid may contain any number of equal values.
function pagesCells(app,work,expected){
  const need=(value,msg)=>{if(!value)throw Error(msg)}
  const head=s=>s.trim().replace(/^\d+ /,'')
  const id=s=>Number(s.trim().split(' ')[0])
  const lines=a=>a.split('\n').map(x=>x.trim()).filter(x=>/^\d+ /.test(x))
  const only=(a,f)=>{
    const found=lines(a).filter(x=>!x.includes('(disabled')&&f(head(x)))
    need(found.length===1,'Guarded inspector control not unique')
    return id(found[0])
  }
  const option=x=>x.startsWith('pop up button Help: Choose how to display values in the selected cells.')
  const visible=a=>lines(a).filter(x=>/display values in the selected cells|display fractions|display dates|display time|display durations|Negative number style|Thousands Separator|number of decimal places|Accounting Style|Currency style|Conditional Highlighting|numeral system to use|number of digits/.test(x)).map(head)
  const token={...expected}
  need(token.name&&Number.isInteger(token.rows)&&token.rows>0&&Number.isInteger(token.columns)&&
       token.columns>0&&token.columns<=26,'Give table name, row count and column count')
  function cells(a){
    const raw=lines(a)
    const prefix=token.name+', '+(token.caption?'Caption: '+token.caption+', ':'')+token.rows+' rows, '+token.columns+' columns,'
    const matches=raw.filter(l=>/^table \(select(?:ed|able)\) /.test(head(l))&&head(l).split(') ')[1]?.startsWith(prefix))
    need(matches.length===1,'Missing or ambiguous grid')
    const table=matches[0]
    const keys=new Map(),seen=new Set()
    let row=0,col=0
    for(const s of raw.slice(raw.indexOf(table)+1)){
      const t=head(s)
      if(/^(column |table |scroll bar |splitter )/.test(t))break
      let m=t.match(/^row (\d+)(?:$|,)/)
      if(m){
        need(+m[1]===row+1&&(!row||col===token.columns),'Some cells are hidden, merged or reordered')
        row++;col=0
      }
      if(!t.startsWith('cell '))continue
      need(row&&col<token.columns&&!seen.has(id(s)),'Unknown data in grid')
      seen.add(id(s))
      const label=String.fromCharCode(65+col++)+row
      const selected=t.startsWith('cell (selected) ')
      const value=t.replace(/^cell (\(selected\) )?/,'')
      keys.set(label,{label,id:id(s),selected,value})
    }
    need(row===token.rows&&col===token.columns,'Missing table rows')
    return keys
  }
  function current(a,selection){
    const wanted=Object.entries(selection)
    need(wanted.length&&!a.includes(', Is Editing')&&!a.includes('sheet Description:'),'Inspect the selection first')
    const all=cells(a)
    const selected=[...all.values()].filter(x=>x.selected)
    const selectedIDs=new Set(lines(a).filter(x=>head(x).startsWith('cell (selected) ')).map(id))
    need(selected.length===wanted.length&&selectedIDs.size===wanted.length&&
      wanted.every(([k,v])=>all.get(k)?.selected&&all.get(k).value===v),'Selected range or displayed cells changed')
    return all
  }
  async function status(){
    const a=await work.live()
    const selected=[...cells(a).values()].filter(x=>x.selected).map(x=>[x.label,x.value])
    return {selected:Object.fromEntries(selected),inspector:visible(a)}
  }
  async function begin(label,old){
    const a=await work.live()
    const target=cells(a).get(label)
    need(target&&old&&target.value===old&&!/Formula result|header cell|Is Editing/.test(old)&&
         !a.includes(', Is Editing')&&!a.includes('menu Secondary Actions: Cancel'),'Use one visible, exact body value')
    await app.click(target.id,{clickCount:2})
    return inspectEdit(await work.live(),label,old)
  }
  function inspectEdit(a,label,old) {
    const now=cells(a).get(label)
    need(now?.selected&&now.value===old+', Is Editing','Check the exact cell editor and old display')
    const editor=x=>x.startsWith('text entry area (selected, settable) Value: ')
    const input=only(a,editor)
    const line=lines(a).find(x=>id(x)===input)
    need(a.includes('The focused UI element is '+line),'Inspect editor focus')
    const value=head(line).split('Value: ')[1].split(', Secondary Actions:')[0]
    need(value&&!/[\r\n]/.test(value),'Missing cell editor string')
    return {label,old,input,value}
  }
  let staged=null,menu=null
  async function type(label,old,editorValue,replacement){
    staged=menu=null
    need(typeof replacement==='string'&&replacement.length&&replacement.length<=512&&
         !/^\s*[=+@]|[\x00-\x1f\x7f]/.test(replacement)&&!replacement.includes('\x60\x60\x60'),
         'Enter one supported literal')
    const first=inspectEdit(await work.live(),label,old)
    need(editorValue===first.value,'Old literal differs')
    const bold=/^\*\*([^*]+)\*\*$/.exec(editorValue)
    const literal=bold?bold[1]:editorValue
    need(!bold||literal===old,'Verify the bold literal and display')
    await app.selectText(first.input,literal)
    const a=await work.live()
    const here=cells(a).get(label)
    need(here?.selected&&here.value===old+', Is Editing'&&
      a.includes('\nSelected text: \x60\x60\x60\n'+literal+'\n\x60\x60\x60')&&
      only(a,x=>x.startsWith('text entry area (selected, settable) Value: '+editorValue+',')),
      'Selection changed before typing')
    await app.typeText(replacement)
    const check=inspectEdit(await work.live(),label,old)
    const display=bold?'**'+replacement+'**':replacement
    need(check.value===display,'Review the actual field text')
    staged={label,old,replacement,display}
    return check
  }
  async function commit(label,replacement,neighbor,neighborValue){
    const job=staged
    staged=null
    need(job&&job.label===label&&job.replacement===replacement&&label!==neighbor,
         'Review the staged literal and an unchanged neighboring cell')
    const a=await work.live()
    const now=inspectEdit(a,label,job.old)
    const other=cells(a).get(neighbor)
    need(now.value===job.display&&other&&neighborValue&&other.value===neighborValue&&
      !/Formula result|header cell|Is Editing/.test(neighborValue),'Check the neighbor and staged value')
    await app.click(other.id,{clickCount:2})
    const b=await work.live()
    const untouched=inspectEdit(b,neighbor,neighborValue)
    const committed=cells(b).get(label).value
    return {committed,unchangedEditor:untouched}
  }
  async function leave(label,old,editorValue){
    const state=inspectEdit(await work.live(),label,old)
    need(state.value===editorValue,'Confirm that the neighbor is still untouched')
    await app.pressKey('Escape')
    return status()
  }
  async function open(selection,old){
    staged=menu=null
    const a=await work.live()
    current(a,selection)
    await app.click(only(a,x=>option(x)&&x.endsWith('Value: '+old)))
    const b=await work.live()
    current(b,selection)
    const list=dataMenu(b,old)
    menu={list,old,selection:{...selection}}
    return list.slice()
  }
  function dataMenu(a,old){
    const all=lines(a).map(head)
    const here=all.findIndex(option)
    const end=all.indexOf('Create Custom Format…',here)
    need(here>=0&&end>here&&all[here].endsWith('Value: '+old)&&all[here+1]==='menu Secondary Actions: Cancel',
         'Verify the data format menu')
    const options=all.slice(here+2,end)
    need(options.includes('(selected) '+old),'Current data format changed')
    const eligible=options.filter(x=>/^[A-Za-z][A-Za-z0-9 &._-]{0,47}$/.test(x))
    need(eligible.length===new Set(eligible).size,'Duplicate data format names')
    return eligible
  }
  async function choose(entry) {
    const job=menu
    menu=null
    need(job&&job.list.includes(entry),'Choose an exact entry from the observed data format menu')
    const a=await work.live()
    current(a,job.selection)
    need(dataMenu(a,job.old).join('|')===job.list.join('|'),'Inspect current menu')
    await app.click(only(a,x=>x===entry))
    return status()
  }
  let customJob=null
  const tokenInput='text field (settable) Help: Drag tokens or type here to customize the format., Value: '
  const formatName='text field (settable) Help: Type a name for the custom format., Value: '
  const typeSelector='pop up button Help: Choose a type for the custom format., Value: '
  function customSheet(a) {
    const data=lines(a).map(head)
    need(a.includes('0 sheet Secondary Actions: Raise')&&data.includes('button OK')&&data.includes('button Cancel')&&
          !a.includes('button Delete Format')&&!a.includes('sheet Description: alert')&&
          !a.includes('menu Secondary Actions: Cancel'),'Inspect the new format sheet')
    const read=prefix=>{
      only(a,x=>x.startsWith(prefix))
      return data.find(x=>x.startsWith(prefix)).slice(prefix.length)
    }
    const kind=read(typeSelector)
    const name=read(formatName)
    const pattern=read(tokenInput)
    const labels=data.filter(x=>x.startsWith('attached text (settable) ')).map(x=>x.slice('attached text (settable) '.length))
    const choices={'Text':['text'],'Number':['#,###'],'Date & Time':['Jan','5','2014']}
    need(JSON.stringify(choices[kind])===JSON.stringify(labels),'Tokens changed or unsupported locale')
    let preview=kind==='Number'?read('text Custom Format: '):read('text Description: Sample Format Result, Value: ').split(' Custom Format: Drag tokens')[0]
    need(preview.trim()&&!/[\n\r]/.test(preview),'Review the preview')
    return {kind,name,pattern,labels,preview}
  }
  async function startCustom(kind){
    customJob=null
    const job=menu
    menu=null
    need(job&&['Text','Number','Date & Time'].includes(kind)&&Object.keys(job.selection).length===1,
         'Open the data format popup for one exact cell')
    const a=await work.live()
    current(a,job.selection)
    need(dataMenu(a,job.old).join('|')===job.list.join('|'),'Inspect current menu')
    await app.click(only(a,x=>x==='Create Custom Format…'))
    const sheet=customSheet(await work.state())
    need(sheet.kind===kind&&sheet.name==='Custom Format'&&
         sheet.pattern===(kind==='Date & Time'?'\ufffc \ufffc, \ufffc':'\ufffc'),'Check the default format')
    customJob={job,sheet}
    return {...sheet,labels:[...sheet.labels]}
  }
  async function draftCustom(name,suffix){
    const ticket=customJob
    customJob=null
    need(ticket&&!ticket.ready&&/^[A-Za-z][A-Za-z0-9 ._-]{0,47}$/.test(name)&&name.trim()===name&&
         typeof suffix==='string'&&/^ [A-Za-z]+(?: [A-Za-z]+)*$/.test(suffix)&&suffix.length<=24&&
         ![ticket.job.old,...ticket.job.list,'Custom Format'].some(k=>k.toLowerCase()===name.toLowerCase()),
         'Supply a fresh simple name and a short suffix')
    const check=async expected=>{
      const a=await work.state()
      const sheet=customSheet(a)
      need(JSON.stringify(sheet)===JSON.stringify(expected),'The custom format sheet changed')
      return a
    }
    const original=ticket.sheet
    let a=await check(original)
    await app.setValue(only(a,x=>x===formatName+original.name),name)
    const named={...original,name}
    a=await check(named)
    await app.click(only(a,x=>x===tokenInput+named.pattern))
    const focused=a=>need(a.includes('The focused UI element is '+only(a,x=>x===tokenInput+named.pattern)+' '+tokenInput+named.pattern),'Check the token field focus')
    focused(await check(named))
    await app.pressKey('super+Right')
    a=await check(named)
    focused(a)
    need(!a.includes('Selected text: '),'Use a caret after the last token')
    await app.typeText(suffix)
    const b=await work.state()
    const edited=customSheet(b)
    need(edited.name===name&&edited.kind===original.kind&&edited.pattern===original.pattern+suffix&&
         edited.preview===original.preview+suffix,'Review preview and token placement')
    customJob={job:ticket.job,sheet:edited,ready:true}
    return {...edited,labels:[...edited.labels]}
  }
  async function applyCustom(name,preview){
    const t=customJob
    customJob=null
    need(t?.ready&&t.sheet.name===name&&t.sheet.preview===preview,'Review the exact name and sample first')
    const a=await work.state()
    need(JSON.stringify(customSheet(a))===JSON.stringify(t.sheet),'Stale custom format sheet')
    await app.click(only(a,x=>x==='button OK'))
    const b=await work.live()
    const selected=Object.keys(t.job.selection)[0]
    const currentCell=cells(b).get(selected)
    need(currentCell?.selected&&(currentCell.value===preview||currentCell.value===preview+', Row header cell')&&
         only(b,x=>option(x)&&x.endsWith('Value: '+name)),'Inspect recomputed cells and menu name before saving')
    return {name,address:selected,display:currentCell.value}
  }
  async function step(selection,row,action){
    const a=await work.live()
    current(a,selection)
    need(row.startsWith('stepper Help: Set the ')&&/number of decimal places|number of digits|numeral system/.test(row)&&
         ['Increment','Decrement'].includes(action)&&row.includes(action),'Choose a current numeric stepper')
    await app.performSecondaryAction(only(a,x=>x===row),action)
    return status()
  }
  function oneRule(a,index) {
    need(Number.isInteger(index)&&index>0&&!a.includes('popover Secondary Actions: Cancel'),'Check the rule editor')
    const start=lines(a).findIndex(x=>head(x)==='text Rule '+index)
    need(start>=0,'Missing rule number')
    const group=lines(a).slice(start+1)
    const next=group.findIndex(x=>/^text Rule \d+$/.test(head(x)))
    const own=group.slice(0,next<0?group.length:next)
    const predicate=own.find(x=>x.includes(', Description: Predicate type,'))
    const value=own.filter(x=>/text field \(settable\) Description: Value, Help: Type a value for this rule\., Value: /.test(head(x)))
    need(predicate&&value.length===1,'Choose a single literal rule')
    const field=value[0]
    return {index,predicate:head(predicate).split(', Description:')[0].replace(/^pop up button /,''),
            field,old:head(field).split('., Value: ')[1],rows:own.join('\n')}
  }
  async function inspectRules(selection){
    let a=await work.live()
    current(a,selection)
    if(!lines(a).some(x=>head(x)==='text Rule 1')){
      await app.click(only(a,x=>x.startsWith('button Show Highlighting Rules…,')))
      a=await work.live()
      current(a,selection)
    }
    const report=lines(a).filter(x=>/^text Rule \d+$|, Description: Predicate type,|Type a value for this rule|, Description: Cell style,|checkbox Description: (bold|italic|underline|strikethrough),/.test(head(x)))
    need(report.some(x=>head(x)==='text Rule 1'),'No editable rule list')
    return report.map(head)
  }
  let ruleJob=null
  async function prepareRule(selection,index,predicate,old,value){
    staged=menu=ruleJob=null
    need(/^(Equal to|Not equal to|Greater than|Less than)( or equal to)?$/.test(predicate)&&
        typeof value==='string'&&/^-?\d{1,12}(\.\d{1,12})?$/.test(value)&&value!==old,'Use a plain, changed numeric threshold')
    async function check(){
      const a=await work.live()
      current(a,selection)
      const rule=oneRule(a,index)
      need(rule.predicate===predicate&&rule.old===old,'Wrong predicate or current threshold')
      return {a,rule}
    }
    const first=await check()
    await app.click(id(first.rule.field))
    const {a,rule}=await check()
    need(a.includes('The focused UI element is '+rule.field),'Check threshold field focus')
    await app.setValue(id(rule.field),value)
    const b=await work.live()
    current(b,selection)
    const live=oneRule(b,index)
    need(live.predicate===predicate&&live.old===value&&b.includes('The focused UI element is '+live.field),
         'Check the staged rule and value')
    ruleJob={selection:{...selection},predicate,index,value}
    return {index,predicate,old,value,field:live.field}
  }
  async function commitRule(index,value) {
    const job=ruleJob
    ruleJob=null
    need(job&&index===job.index&&value===job.value,'Review the staged rule first')
    const a=await work.live()
    current(a,job.selection)
    const r=oneRule(a,index)
    need(r.predicate===job.predicate&&r.old===value&&a.includes('The focused UI element is '+r.field),
         'Threshold or focus changed')
    await app.pressKey('Return')
    const b=await work.live()
    const checked=oneRule(b,index)
    need(checked.predicate===job.predicate&&checked.old===value,'Verify saved threshold')
    const selected=Object.entries(job.selection)
    const all=cells(b)
    need([...all.values()].filter(x=>x.selected).length===selected.length&&selected.every(([k,v])=>{
      const now=all.get(k)
      return now?.selected&&now.value.replace(/, Custom Style$/,'')===v.replace(/, Custom Style$/,'')
    }),'Review resulting range')
    return status()
  }
  async function ruleTrait(selection,index,predicate,threshold,which,on){
    const a=await work.live()
    current(a,selection)
    const r=oneRule(a,index)
    need(r.predicate===predicate&&r.old===threshold&&typeof on==='boolean'&&
      ['bold','italic','underline','strikethrough'].includes(which),'Review the exact rule and trait')
    const hit=x=>x.startsWith('checkbox Description: '+which+', Help:')
    await app.click(only(r.rows,x=>hit(x)&&x.endsWith('Value: '+Number(!on))))
    const b=await work.live()
    current(b,selection)
    const result=oneRule(b,index)
    need(result.predicate===predicate&&result.old===threshold&&
        only(result.rows,x=>hit(x)&&x.endsWith('Value: '+Number(on))),'Check rule trait after change')
    return inspectRules(selection)
  }
  const textControl=x=>/^checkbox (Description: (bold|italic|underline|strikethrough)|Wrap text in cell), Help: /.test(x)
  const sizeControl=x=>/^stepper .*([Ff]ont size|size of the (selected )?text|text inset|paragraph spacing|[Ss]pace (before|after)|spacing (before|after))/.test(x)
  const fillButton=x=>/^button Description: Fill preset picker, .*Value: /.test(x)
  async function look(selection){
    const a=await work.live()
    current(a,selection)
    return lines(a).map(head).filter(x=>textControl(x)||sizeControl(x)||fillButton(x))
  }
  async function textChange(selection,row,action){
    const a=await work.live()
    current(a,selection)
    need(!a.includes('text Rule 1')&&!a.includes('popover Secondary Actions: Cancel'),'Leave the rule editor and any picker')
    const control=only(a,x=>x===row)
    if(action==='toggle'){
      need(textControl(row)&&/, Value: [01]$/.test(row),'Select one visible text trait')
      await app.click(control)
    }else{
      need(sizeControl(row)&&['Increment','Decrement'].includes(action)&&row.includes(action),'Choose a text stepper')
      await app.performSecondaryAction(control,action)
    }
    const result=await look(selection)
    need(!result.includes(row),'Control did not change as expected')
    return result
  }
  let presets=null
  async function palette(selection,row){
    presets=null
    const a=await work.live()
    current(a,selection)
    need(fillButton(row)&&!a.includes('text Rule 1'),'Use the cell fill picker')
    await app.click(only(a,x=>x===row))
    const b=await work.live()
    current(b,selection)
    const list=lines(b).map(head).filter(x=>/^button [a-zA-Z ]+ [0-9]+$/.test(x))
    need(b.includes('popover Secondary Actions: Cancel')&&list.length,'Check the fill popover')
    presets={row,selection:{...selection},list}
    return list.slice()
  }
  async function fill(choice){
    const job=presets
    presets=null
    need(job&&job.list.includes(choice),'Inspect the actual preset names')
    const a=await work.live()
    current(a,job.selection)
    need(a.includes('popover Secondary Actions: Cancel')&&lines(a).map(head).includes(job.row),'Fill picker changed')
    await app.click(only(a,x=>x===choice))
    const result=await look(job.selection)
    need(result.some(x=>fillButton(x)&&x.endsWith('Value: '+choice.slice(7))),'Verify the new cell fill')
    return result
  }
  let formulaJob=null
  async function editorWindow(url){
    const a=await work.state()
    need(a.split('\n').slice(0,3).some(x=>x.includes('URL: '+url+', ID: Formula Cell Editor Bezel,'))&&
      a.includes('button Description: OK, Help: Accept changes and close.')&&
      a.includes('button Description: Cancel, Help: Cancel changes and close.'),'Check formula sheet URL')
    const focus=a.split('The focused UI element is ').at(-1).trim()
    need(a.includes('The focused UI element is ')&&/^\d+ text entry area \(selectable, settable\) (Description: )?Formula editor/.test(focus),'Inspect formula editor focus')
    return {a,focus}
  }
  async function formula(label,old,expression){
    formulaJob=menu=staged=null
    const a=await work.live()
    const entry=current(a,{[label]:old}).get(label)
    const tail=entry.id+' cell (selected) '+old
    need((a.trim().endsWith('\n'+tail)||a.trim().endsWith('The focused UI element is '+tail))&&
      !old.includes('header cell')&&!a.includes('menu Secondary Actions: Cancel'),'Check the selected body cell and focus')
    const url=a.match(/^0 standard window [^\n]+URL: (file:\/\/[^\n,]+\/Work\.pages),/m)?.[1]
    need(url&&typeof expression==='string'&&expression.length<=384&&expression[0]!=='='&&
       !expression.includes('::')&&/^(?:\$?[A-Z]{1,3}\$?[1-9][0-9]{0,5}|[0-9+*/%().,^:<>:=-]|"[-+.0-9A-Za-z <>=]{1,96}"|(?:ABS|INT|ROUND|ROUNDUP|ROUNDDOWN|IF|NOT|AND|OR|AVERAGE|SUM|PRODUCT|SUMIF|AVERAGEIF|COUNTIF|MIN|MAX|MOD|MEDIAN|POWER|SQRT|COUNT|SIGN|TRUNC|CEILING|FLOOR)(?=\())+$/.test(expression),
       'Use an explicit local calculation without a leading equals sign')
    await app.typeText('=')
    const blank=await editorWindow(url)
    need(blank.focus.endsWith('settable) Formula editor'),'Check for nonempty expression')
    await app.typeText(expression)
    const pending=await editorWindow(url)
    need(pending.focus.includes('Description: Formula editor, Value: '),'Check expression input')
    formulaJob={url,label,expression,focus:pending.focus}
    return {label,expression,display:pending.focus,inspect:'Check every actual token in the editor before confirming.'}
  }
  async function confirmFormula(label,expression,display,expected){
    const job=formulaJob
    formulaJob=null
    need(job&&job.label===label&&job.expression===expression&&job.focus===display&&typeof expected==='string'&&expected.length,
         'Review the exact pending formula, visible tokens and expected result')
    const {a,focus}=await editorWindow(job.url)
    need(focus===display,'Formula changed')
    await app.click(only(a,x=>x==='button Description: OK, Help: Accept changes and close.'))
    const b=await work.live()
    const value=cells(b).get(label)
    need(value.selected&&value.value.startsWith(expected+', Formula result'),'Review result before saving')
    return status()
  }
  return {status,begin,type,commit,leave,open,choose,startCustom,draftCustom,applyCustom,step,inspectRules,prepareRule,commitRule,ruleTrait,
          look,textChange,palette,fill,formula,confirmFormula}
}

