// SPDX-License-Identifier: MPL-2.0
// Declare after pagesWork in the same authorized native Pages REPL.
// The operator verifies option values, final names and the local filesystem separately.
function pagesExports(app,work,absoluteWorkPath) {
  const check=(ok,msg)=>{if(!ok)throw Error(msg)}
  check(/^\/(?:[^/\r\n]+\/)+Work\.pages$/.test(absoluteWorkPath) &&
        !absoluteWorkPath.split('/').some(n=>n==='.'||n==='..'), 'Use the exact staged document path')
  const url='file://'+absoluteWorkPath.split('/').map(encodeURIComponent).join('/')
  const dir=url.slice(0,-'Work.pages'.length)
  const folder=absoluteWorkPath.split('/').at(-2)
  const choices={
    docx:['Word'],epub:['EPUB'],txt:['Plain Text'],rtf:['Rich Text Format','RTF'],
    images:['Images'],legacy_xml:['Pages ’09',"Pages '09"],template:['Save as Template'],reduce:['Reduce File Size']
  }
  const saveOnly=k=>['template','reduce'].includes(k)
  const lines=s=>s.split('\n').map(x=>x.trim())
  const entries=s=>lines(s).filter(x=>/^\d+ /.test(x))
  function one(s,test) {
    const hits=entries(s).filter(test)
    check(hits.length===1,'Inspect the expected unique enabled control')
    return Number(hits[0].split(' ')[0])
  }
  const norm=t=>t.normalize('NFD').toLowerCase()
  const safe=a=>!/(?:dialog Description: alert|button Replace|button Publish|button Send|button Purchase|checkbox [^\n]*(?:password|encrypt)[^\n]*Value: 1|secure text field|missing fonts|repair warning)/i.test(
    lines(a).filter(x=>!/^\d+ menu button Send a Copy$/.test(x)).join('\n'))
  const templateAlert='Create a custom Pages template? You can add this document to the Template Chooser, or save it to your computer.'
  const heading=a=>/^0 sheet Secondary Actions: Raise$/m.test(a)
  const ordinary=(a,k)=>heading(a)&&safe(a)&&!a.includes('ID: save-panel')&&a.includes('text Export Your Document')&&
    entries(a).filter(x=>/radio button Description: .+, Value: 1$/.test(x)).length===1&&
    choices[k].some(c=>entries(a).some(x=>x.endsWith('radio button Description: '+c+', Value: 1')))&&
    a.includes('button Save…')&&a.includes('button Cancel')
  function panel(a,k) {
    if(k==='template')return safe(a)&&a.includes('0 sheet Description: alert')&&a.includes('text '+templateAlert)&&
      a.includes('button Add to Template Chooser, ID: action-button-1')&&a.includes('button Save…, ID: action-button-2')
    if(k==='reduce')return safe(a)&&heading(a)&&a.includes('text Reduce File Size Current Size:')&&
      a.includes('button Reduce a Copy')&&a.includes('button Reduce This File')&&a.includes('button Cancel')
    return ordinary(a,k)
  }
  let pending=null
  async function begin(kind) {
    pending=null
    check(Object.hasOwn(choices,kind),'Use a supported local export')
    const a=await work.live()
    check((a.includes('URL: '+url+',')||a.includes('URL: '+url+'/,')) && safe(a) && !a.includes('Work.pages Edited'), 'Recheck saved stage URL')
    await app.click(one(a,x=>/^\d+ File$/.test(x)))
    const menu=await work.state()
    check(menu.includes('Work.pages')&&menu.includes('0 File, Secondary Actions: Cancel')&&safe(menu),'Verify File menu')
    await app.click(one(menu,x=>choices[kind].some(c=>x.replace(/^\d+ /,'')===c+'…')))
    const a2=await work.state()
    check(panel(a2,kind),'Check the options and selected format')
    pending={kind}
    return {kind,reviewOptions:true,checkedBoxes:entries(a2).filter(x=>/checkbox .*Value: 1/.test(x)).length}
  }
  const plain=s=>typeof s==='string'&&s.trim()===s&&s.length>0&&s.length<=120&&!/[\u0000-\u001f\u007f/:\\]/.test(s)&&!s.startsWith('.')&&!s.endsWith('.')
  const metaRE={title:/text field \(settable\) Help: Type the book’s title\./,author:/text field \(settable\) Help: Type the name of the book’s author\./}
  const setBookValue=(a,field,value)=>entries(a).filter(x=>metaRE[field].test(x)&&x.endsWith('., Value: '+value)).length===1
  async function book(field,value) {
    check(Object.hasOwn(metaRE,field)&&plain(value),'Set a safe single-line title or author')
    const a=await work.state()
    check(pending?.kind==='epub'&&!pending.name&&panel(a,'epub'),'Recheck EPUB controls')
    await app.setValue(one(a,x=>metaRE[field].test(x)),value)
    const b=await work.state()
    check(panel(b,'epub')&&setBookValue(b,field,value),'Confirm book metadata')
    pending[field]=value
    return {field,verified:true}
  }
  function checkName(kind,name) {
    const fixed={docx:['Work.docx'],txt:['Work.txt'],rtf:['Work.rtf','Work.rtfd'],images:['Work'],template:['Work.template']}
    check(plain(name),'Select a fresh local output name')
    if(kind==='epub')check(name===pending.title+'.epub','Book title must correspond to its filename')
    else if(kind==='legacy_xml'||kind==='reduce')check(/\.pages$/.test(name)&&!['work.pages','source.pages'].includes(norm(name)),'Choose a distinct Pages filename')
    else check(fixed[kind].includes(name),'Unexpected output name')
  }
  function verify(a,kind,renaming=false) {
    check(pending&&pending.kind===kind&&pending.name,'No reviewed export is staged')
    const name=pending.name
    checkName(kind,name)
    const label=renaming?'Work.pages':name
    check(safe(a)&&a.includes('ID: save-panel')&&a.includes('Where:, Value: '+folder+', ID: where popup')&&
          a.includes('Value: '+label+', ID: saveAsNameTextField')&&a.includes('URL: '+dir),'Confirm the full target URL and filename')
    const target=norm(decodeURIComponent(dir)+name)
    for(const row of entries(a)) {
      const found=row.match(/URL: (file:\/\/.*?)(?:, Value:|, Secondary Actions:|,?$)/)
      if(found)check(norm(decodeURIComponent(found[1])).replace(/\/$/,'')!==target,'Destination already visible')
    }
    return {folder,name,kind}
  }
  async function stage(kind,expectedOptions,name) {
    const a=await work.state()
    check(pending&&pending.kind===kind&&!pending.name&&panel(a,kind),'Verify the same export panel')
    check(Array.isArray(expectedOptions)&&expectedOptions.length>0&&expectedOptions.every(x=>
          typeof x==='string'&&x.length>=5&&!/[\r\n]/.test(x)&&entries(a).filter(t=>t.includes(x)).length===1),
          'Recheck every expected visible option')
    if(kind==='epub')check(['title','author'].every(k=>pending[k]&&setBookValue(a,k,pending[k])),'Set and verify title and author before saving')
    checkName(kind,name)
    const action=kind==='template'?/button Save…, ID: action-button-2$/:kind==='reduce'?/button Reduce a Copy$/:/button Save…$/
    const id=one(a,x=>action.test(x))
    pending.name=name
    await app.click(id)
    let b=await work.state()
    if(kind==='legacy_xml'||kind==='reduce'){
      verify(b,kind,true)
      await app.setValue(one(b,x=>x.endsWith('Value: Work.pages, ID: saveAsNameTextField')),name)
      b=await work.state()
    }
    return verify(b,kind)
  }
  async function finish(kind) {
    const a=await work.state()
    const attested=verify(a,kind)
    const id=one(a,x=>x.endsWith('button '+(saveOnly(kind)?'Save':'Export')+', ID: OKButton'))
    pending=null
    await app.click(id)
    const b=await work.state()
    check(safe(b)&&!b.includes('ID: save-panel'),'Inspect pending conversion or collision')
    const warning=b.includes('Some changes were made to your exported document.')
    return {...attested,checkLocalFile:true,warning,checkAgain:heading(b)||!b.includes('URL: '+url)}
  }
  return {begin,book,stage,finish}
}
