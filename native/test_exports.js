// SPDX-License-Identifier: MPL-2.0
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm')
const make=vm.runInNewContext(fs.readFileSync(__dirname+'/exports.js','utf8')+'\npagesExports',Object.create(null))
const url='file:///private/Test%20Run/'
const start='0 standard window Work.pages, URL: '+url+'Work.pages,\n1 File'
const menu='Window: Work.pages\n0 File, Secondary Actions: Cancel, Pick\n2 Export To\n3 Word…\n4 EPUB…\n5 Images…\n6 Plain Text…\n7 Rich Text Format…\n8 Pages ’09…\n9 Save as Template…\n10 Reduce File Size…'
const heading='Window: "Unknown", App: Pages.\n0 sheet Secondary Actions: Raise\n'
const sheet=label=>heading+'1 text Export Your Document\n7 radio button Description: '+label+', Value: 1\n8 button Save…\n9 button Cancel\n13 menu button Send a Copy'
const opts=sheet('Word')
const save=(name,btn='Export')=>'0 sheet Description: save, ID: save-panel\n9 Where:, Value: Test Run, ID: where popup\n10 text field (settable) Value: '+name+', ID: saveAsNameTextField\n11 URL: '+url+'Work.pages, Value: Work.pages, Secondary Actions: Open Finder item\n12 button '+btn+', ID: OKButton'
const book=sheet('EPUB')+'\n10 text field (settable) Help: Type the book’s title., Value: Work\n12 text field (settable) Help: Type the name of the book’s author., Value: Example'
const template='0 sheet Description: alert, Secondary Actions: Raise\n1 text Create a custom Pages template? You can add this document to the Template Chooser, or save it to your computer.\n2 button Add to Template Chooser, ID: action-button-1\n3 button Save…, ID: action-button-2'
const reduce=heading+'1 text Reduce File Size Current Size: 523 KB\n2 checkbox Scale down and convert images, Value: 1\n11 button Reduce This File\n12 button Cancel\n13 button Reduce a Copy'
let s=start,clicks=[],target=save('Work.docx'),panel=opts,index=3,action=8
const app={click:async id=>{
  clicks.push(id)
  if(s===start){assert.equal(id,1);s=menu}
  else if(s===menu){assert.equal(id,index);s=panel}
  else if(s.includes('ID: save-panel')){assert.equal(id,12);s=start}
  else{assert.equal(id,action);s=target}
},setValue:async(id,val)=>{
  if(s.includes('ID: save-panel'))assert.equal(id,10)
  else assert([10,12].includes(id))
  s=s.split('\n').map(row=>row.startsWith(id+' ')?row.replace(/Value: [^,\n]+/,'Value: '+val):row).join('\n')
}}
const w={live:async()=>s,state:async()=>s}
const exp=make(app,w,'/private/Test Run/Work.pages')
async function tests(){
  await assert.rejects(()=>exp.begin('email'))
  await assert.rejects(()=>exp.finish('docx'))
  s=start+' Work.pages Edited'
  await assert.rejects(()=>exp.begin('docx'))
  s=start.replace('/Test%20Run/','/Other/')
  await assert.rejects(()=>exp.begin('docx'))
  assert.equal(clicks.length,0)
  s=start
  assert((await exp.begin('docx')).reviewOptions)
  for(const bad of [opts+'\n19 checkbox Require password to open, Value: 1',opts+'\n18 button Send',sheet('EPUB'),opts+'\n20 radio button Description: EPUB, Value: 1',opts.replace('text Export Your Document','text Unknown')]){
    s=bad;await assert.rejects(()=>exp.stage('docx',['Description: Word'],'Work.docx'))
  }
  s=opts
  await assert.rejects(()=>exp.stage('docx',[],'Work.docx'))
  await assert.rejects(()=>exp.stage('docx',['Missing option'],'Work.docx'))
  assert.equal((await exp.stage('docx',['Description: Word'],'Work.docx')).name,'Work.docx')
  for(const m of [target+'\nbutton Replace',target.replace('Work.docx','Other.docx'),
                  target.replace('/Test%20Run/','/Other/'),target+'\n14 URL: '+url+'Work.docx,',
                  target+'\n14 URL: '+url+'%57ORK.docx/, Value: Work.docx']){
    s=m;await assert.rejects(()=>exp.finish('docx'))
  }
  s=target
  await assert.rejects(()=>exp.finish('epub'))
  assert.equal(clicks.length,3)
  assert((await exp.finish('docx')).checkLocalFile)
  assert.equal(clicks.length,4)
  await assert.rejects(()=>exp.finish('docx'))
  for(const [kind,idx,tab,name,guard,id] of [
    ['txt',6,'Plain Text','Work.txt'],['rtf',7,'RTF','Work.rtf'],['rtf',7,'RTF','Work.rtfd'],['images',5,'Images','Work'],
    ['legacy_xml',8,'Pages ’09','Legacy.pages'],['epub',4,'EPUB','New Book.epub'],
    ['template',9,null,'Work.template','Create a custom Pages template?',3],['reduce',10,null,'Reduced.pages','Scale down and convert images',13]]){
    index=idx;action=id||8
    panel=({epub:book,template,reduce})[kind]||sheet(tab)
    const rename=idx===8||idx===10
    target=save(rename?'Work.pages':name,idx>=9?'Save':'Export')
    assert((await exp.begin(kind)).reviewOptions)
    const checks=[guard||'Description: '+tab+', Value: 1']
    if(kind==='epub'){
      await assert.rejects(()=>exp.stage(kind,checks,name))
      await exp.book('title','New Book')
      await assert.rejects(()=>exp.book('author','../path'))
      await exp.book('author','Field Study Lab')
      await assert.rejects(()=>exp.stage(kind,checks,'Other.epub'))
    }
    for(const bad of ['Work.pages','SOURCE.pages','../Work.pages','source.pages','./Work.docx','Work.pages\n']){
      await assert.rejects(()=>exp.stage(kind,checks,bad))
    }
    assert.equal((await exp.stage(kind,checks,name)).name,name)
    assert.equal((await exp.finish(kind)).warning,false)
  }
  console.log('Local export and copy controls passed')
}
tests().catch(e=>{console.error(e);process.exitCode=1})
