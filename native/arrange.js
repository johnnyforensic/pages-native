// SPDX-License-Identifier: MPL-2.0
// Include with pagesWork. Exact visible descriptions disambiguate similar objects.
// Selection and menu staging are separate from invoking a command.
function pagesArrange(app,work){
  const ok=(test,msg)=>{if(!test)throw Error(msg)}
  const lines=a=>a.split('\n').map(l=>l.trim()).filter(l=>/^\d+ /.test(l))
  const one=(a,test)=>{
    const match=lines(a).filter(l=>!l.includes('(disabled')&&test(l))
    ok(match.length===1,'Missing or ambiguous item')
    return match[0]
  }
  const id=l=>Number(l.split(' ')[0])
  const item=l=>/^\d+ (layout item|image) \((selectable|selected)\) Description: /.test(l)
  const title=l=>l.split('Description: ').slice(1).join('Description: ').split(', Secondary Actions:')[0]
  const selected=a=>lines(a).filter(l=>item(l)&&l.includes('(selected)')).map(title)
  const exact=(x,y)=>x.length===y.length&&new Set(x).size===x.length&&x.every(t=>y.includes(t))
  const chosen=(a,list)=>ok(exact(selected(a),list),'Selection changed, review visible objects')
  const commands=['Group','Ungroup','Bring Forward','Send Backward','Bring to Front','Send to Back',
     'Left','Center','Right','Top','Middle','Bottom','Horizontally','Vertically','Evenly','Lock','Unlock']
  const wrapNames=['Automatic','None','Around','Above and Below','Inline with Text']
  const popup=l=>l.includes('pop up button Help: Choose how text wraps around the object., Value: ')
  let pending=null
  function report(a){
    return {items:lines(a).filter(item).map(title),selection:selected(a),
      wrap:lines(a).find(popup)?.split('Value: ')[1],
      fixed:a.includes('fixed location., Value: 1'),anchored:a.includes('object moves with it., Value: 1'),
      fit:lines(a).find(l=>/radio button Description: (Rectangular|Contour) text fit, .*Value: 1$/.test(l))?.split('Description: ')[1].split(',')[0]}
  }
  const status=async()=>report(await work.live())
  async function select(list){
    pending=null
    ok(Array.isArray(list)&&list.length&&list.length<=40&&new Set(list).size===list.length,'Check visible labels')
    let a=await work.live()
    if(exact(selected(a),list))return report(a)
    for(let i=0;i<list.length;i++){
      const row=one(a,l=>item(l)&&title(l)===list[i])
      await app.click(id(row),i?{key:'shift'}:{})
      a=await work.live()
      chosen(a,list.slice(0,i+1))
    }
    return report(a)
  }
  async function inspector(target){
    pending=null
    let a=await work.live()
    chosen(a,[target])
    const tab=one(a,l=>l.includes('radio button Description: Arrange, Value: '))
    if(tab.endsWith('Value: 0')){
      await app.click(id(tab))
      a=await work.live()
      chosen(a,[target])
    }
    ok(a.includes('scroll area Arrange formatter'),'Open Arrange first')
    return report(a)
  }
  function menu(a,v){
    ok(/^Window: "Work\.pages(?: — Edited)?", App: Pages\./m.test(a)&&
       lines(a).some(l=>/^0 Arrange, Secondary Actions: Cancel/.test(l)),'Expected Work.pages Arrange menu')
    return one(a,l=>l.replace(/^\d+ /,'')===v)
  }
  const state=()=>app.getAXState({disableDiffing:true,emit:false})
  async function prepare(list,action){
    pending=null
    const a=await work.live()
    chosen(a,list)
    ok(list.length&&commands.includes(action),'Check selection and command')
    await app.click(id(one(a,l=>/^\d+ Arrange$/.test(l))))
    const b=await state()
    menu(b,action)
    pending={action,menu:b}
    return {action,selection:list}
  }
  async function commit(action){
    const b=await state()
    ok(pending?.action===action&&pending?.menu===b,'Menu or command changed')
    const entry=menu(b,action)
    pending=null
    await app.click(id(entry))
    return status()
  }
  async function wrap(target,from){
    pending=null
    const a=await work.live()
    chosen(a,[target])
    const control=one(a,popup)
    ok(wrapNames.includes(from)&&control.endsWith('Value: '+from),'Wrap changed')
    await app.click(id(control))
    const b=await work.live()
    chosen(b,[target])
    ok(lines(b).some(l=>l.endsWith('(selected) '+from)),'Unexpected current wrap')
    pending={target,from}
    return wrapNames.filter(name=>lines(b).some(l=>l.replace(/^\d+ /,'')===name))
  }
  async function applyWrap(target,name){
    const b=await work.live()
    chosen(b,[target])
    ok(pending?.target===target&&wrapNames.includes(name)&&name!==pending.from&&
       lines(b).some(l=>l.endsWith('(selected) '+pending.from))&&
       one(b,popup).endsWith('Value: '+pending.from),'Check the open wrap menu')
    const row=one(b,l=>l.replace(/^\d+ /,'')===name)
    pending=null
    await app.click(id(row))
    const result=await status()
    return {confirmed:result.wrap===name,...result}
  }
  async function option(target,from,to){
    pending=null
    const a=await work.live()
    chosen(a,[target])
    const pairs=[['Move with Text','Stay on Page'],['Rectangular text fit','Contour text fit']]
    ok(from!==to&&pairs.some(p=>p.includes(from)&&p.includes(to)),'Check option')
    const control=(s,label)=>one(s,l=>l.includes('radio button Description: '+label+','))
    ok(control(a,from).endsWith('Value: 1')&&control(a,to).endsWith('Value: 0'),'Selection or option changed')
    await app.click(id(control(a,to)))
    const b=await work.live()
    return {confirmed:control(b,to).endsWith('Value: 1'),...report(b)}
  }
  return {status,select,inspector,prepare,commit,wrap,applyWrap,option}
}

