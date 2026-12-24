// SPDX-License-Identifier: MPL-2.0
// Use with pagesWork and an authorized, local Work.pages stage.
// Match a single selected box by its native handle. Never merge stories here.
function pagesThread(app,work){
  const need=(v,msg)=>{if(!v)throw Error(msg)}
  const lines=a=>a.split('\n').map(x=>x.trim()).filter(l=>/^\d+ /.test(l))
  const id=l=>Number(l.split(' ')[0])
  const only=(a,f)=>{
    const rows=lines(a).filter(l=>!l.includes('(disabled')&&f(l))
    need(rows.length===1,'Select exactly one visible box or menu item')
    return rows[0]
  }
  const handle=l=>/ handle Description: (Linked, textbox |Unlinked textbox, )/.test(l)
  const item=l=>/ layout item \(selected\) /.test(l)
  const strip=l=>l.replace(/^\d+ /,'')
  const box=a=>{
    const description=strip(only(a,item))
    const title=strip(only(a,handle)).split(', Help:')[0]
    return {title,description}
  }
  function guard(a,from){
    const cur=box(a)
    need(cur.title===from.title&&cur.description===from.description,'Current box differs')
  }
  const menu=l=>/, ID: (unlinkTextBox|createNewFlow|reorderTextBox|moveLinkedTextBox):$/.test(l)
  const choices=a=>lines(a).filter(l=>menu(l)&&!l.includes('(disabled')).map(strip)
  const selected=async()=>box(await work.live())
  async function selectUnique(position,marker){
    need(position&&marker,'Inspect both position and the frame description first')
    const a=await work.live()
    const row=only(a,l=>l.includes(' layout item (selectable) ')&&l.includes(position)&&l.includes(marker))
    await app.click(id(row),{mouseButton:'right'})
    const b=await work.live()
    need(b.includes('menu Secondary Actions: Cancel'),'Inspect the shortcut menu')
    await app.pressKey('Escape')
    const c=box(await work.live())
    need(c.description.includes(position)&&c.description.includes(marker),'Check selected frame')
    return c
  }
  async function open(from){
    const a=await work.live()
    guard(a,from)
    need(from.title.includes('Linked, textbox ')&&!choices(a).length,'Choose a linked frame')
    await app.click(id(only(a,handle)))
    const b=await work.live()
    guard(b,from)
    const rows=choices(b)
    need(rows.some(l=>l.endsWith(' ID: unlinkTextBox:')),'Inspect thread menu')
    return rows
  }
  async function choose(from,label){
    const a=await work.live()
    guard(a,from)
    need(choices(a).includes(label)&&choices(a).some(l=>l.endsWith(' ID: unlinkTextBox:')),
         'Inspect the exact current thread menu command')
    if(label.endsWith(' ID: moveLinkedTextBox:')){
      need(!from.title.includes('1 of 1,')||from.description.includes('Type to enter text, Textbox'),
           'A populated single box may automatically merge text. Review in Pages')
    }
    const row=only(a,l=>menu(l)&&strip(l)===label)
    await app.click(id(row))
    return await selected()
  }
  async function connect(from){
    const a=await work.live()
    guard(a,from)
    need(from.title==='handle Description: Unlinked textbox'&&
      from.description.includes('Type to enter text, Textbox')&&
      !from.description.includes('Locked'),'Use this helper only on confirmed empty, unlocked boxes')
    await app.click(id(only(a,handle)))
    return await selected()
  }
  return {selected,selectUnique,open,choose,connect}
}

