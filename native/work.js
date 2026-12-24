// SPDX-License-Identifier: MPL-2.0
// For an authorized native computer-use REPL with a Pages app handle.
// No file access, process launching, clipboard reading or network access.
// Review each return value before the next action. Never call on source.pages.
function pagesWork(app, absolutePath) {
  function check(ok, why) { if (!ok) throw Error(why) }
  check(/^\/(?:[^/\n]+\/)+Work\.pages$/.test(absolutePath) &&
        !absolutePath.split('/').some(x => x === '.' || x === '..' || x.endsWith('.pages') && x !== 'Work.pages'),
        'Expected an absolute, fresh stage path ending in /Work.pages')
  const file = 'file://' + absolutePath.split('/').map(encodeURIComponent).join('/')
  const dir = file.slice(0, -'Work.pages'.length)
  const folder = absolutePath.split('/').at(-2)
  const workURL = line => line.includes('URL: '+file+',') || line.includes('URL: '+file+'/,')
  const state = () => app.getAXState({disableDiffing: true, emit: false})
  const lines = s => s.split('\n').map(x => x.trim())
  const index = (s, pred, many=false) => {
    const hit = lines(s).filter(x => /^\d+ /.test(x) && pred(x))
    check(hit.length === 1 || (many && hit.length), 'Missing or ambiguous control')
    return Number(hit[0].split(' ')[0])
  }
  async function live() {
    const a = await state()
    const win = lines(a).find(x => /^0 standard window /.test(x))
    check(win && workURL(win) && !/dialog Description: alert|^\s*\d+ sheet |\bmissing fonts\b|\brepair warning\b/im.test(a),
          'Inspect actual work URL, warnings and modal state')
    return a
  }
  const dirty = a => lines(a).some(x => /^\d+ text Work\.pages Edited$/.test(x))
  async function report(markers=[]) {
    const a = await live()
    return {work:true, edited:dirty(a), pages:lines(a).filter(x => /^\d+ page \(select/.test(x)).length,
            markers:markers.map(v => a.includes(v)), selection:a.includes('Selected text: ')}
  }
  async function open(markers=[]) {
    const a = await state()
    check(a.includes('ID: open-panel'), 'Open the Pages file picker at the stage directory first')
    const hit = index(a, x => workURL(x) && x.includes('Secondary Actions: Open Finder item'))
    await app.performSecondaryAction(hit,'Open Finder item')
    return report(markers)
  }
  // Pages sometimes omits its focus line immediately after selectText. Use
  // the current document's single body node AND a fresh unique selection.
  let selection = null
  const focused = a => /The focused UI element is \d+ text entry area .*Description: Body,/.test(a)
  const selected = (a, text) => {
    const block = '\nSelected text: ' + '\x60\x60\x60\n' + text + '\n\x60\x60\x60'
    return a.endsWith(block) || a.includes(block + '\n\nNote:')
  }
  function bodySnippet(a) {
    const match = a.match(/\d+ text entry area \(selectable, settable\) Description: Body,[^\n]*Value: ([\s\S]*?)(?=\n\s*\d+ (?:container|scroll bar|page |group |text entry area|layout area|button |image ))/)
    return match?.[1] || ''
  }
  async function body(text, opts={}) {
    selection = null
    const a = await live()
    const id = index(a, x => x.includes('text entry area (selectable, settable) Description: Body,'))
    await app.selectText(id, text, opts)
    const b = await live()
    const cursor = ['cursor_before','cursor_after'].includes(opts.selectionType)
    const exact = !cursor && selected(b,text)
    const unique = bodySnippet(b).split(text).length === 2
    if (exact && unique) selection = {text, snippet:bodySnippet(b)}
    return {exact, bodyFocus:focused(b), uniqueInBody:unique, cursorRequested:cursor}
  }
  async function replace(oldText, newText) {
    const a = await live()
    check(selection && oldText === selection.text && selection.snippet === bodySnippet(a) &&
          oldText.length && selected(a,oldText) && !/[\n\r]/.test(newText) && newText.length,
          'Verify the selected string and use single-line input')
    check(!/The focused UI element is/.test(a) || focused(a), 'Focus moved outside the body')
    selection = null
    await app.typeText(newText)
    const b = await live()
    return {bodyMatches:bodySnippet(b) === bodySnippet(a).replace(oldText,()=>newText), ...await report([newText])}
  }
  async function save(markers) {
    const a = await live()
    check(markers.length && markers.every(v => a.includes(v)), 'Expected content not visible')
    await app.pressKey('super+s')
    return report(markers)
  }
  async function close() {
    const a = await live()
    check(!dirty(a), 'Work copy still shows Edited. Verify save and key window first')
    await app.pressKey('super+w')
    let b
    try { b = await state() } catch(e) {
      if (String(e).includes('noWindowsAvailable')) return {closed:true}
      throw e
    }
    check(!lines(b).slice(0,3).some(workURL) &&
          !b.includes('dialog Description: alert') && !b.includes('ID: save-panel'),
          'Inspect the close result manually')
    return {closed:true, picker:b.includes('ID: open-panel')}
  }
  async function pdfPanel() {
    const a = await live()
    await app.click(index(a,x => /^\d+ File$/.test(x)))
    let b = await state()
    check(b.includes('Work.pages') && b.includes('0 File, Secondary Actions: Cancel'), 'File menu missing')
    await app.click(index(b,x => /^\d+ PDF…$/.test(x)))
    b = await state()
    check(b.includes('Description: PDF, Value: 1') && b.includes('Value: Best') &&
          !/checkbox .*Value: 1/.test(b), 'Inspect PDF options before proceeding')
    await app.click(index(b,x => /button Save…$/.test(x)))
    b = await state()
    return verifyPanel(b)
  }
  function verifyPanel(a) {
    const ok = a.includes('ID: save-panel') &&
        a.includes('Where:, Value: '+folder+', ID: where popup') &&
        a.includes('Value: Work.pdf, ID: saveAsNameTextField') &&
        a.includes('URL: '+dir) && !a.includes('URL: '+dir+'Work.pdf,') &&
        !a.includes('button Replace')
    return {expectedFreshPDF:ok, expectedFolder:folder, expectedName:'Work.pdf'}
  }
  async function exportPDF() {
    const a = await state()
    check(verifyPanel(a).expectedFreshPDF, 'Unverified PDF destination')
    await app.click(index(a,x => x.includes('button Export, ID: OKButton')))
    let b = await state()
    if (b.includes('progress indicator')) b = await state()
    check(!/button Replace|ID: save-panel|dialog Description: alert/.test(b), 'Stop and inspect the export dialog')
    return report()
  }
  // Never return the full document from a convenience action. Menu labels
  // and inspector text may include content, so use these results locally.
  function exactControl(a, fragment) {
    check(typeof fragment === 'string' && fragment.length >= 4 && !fragment.includes('\n'),
          'Choose a specific control in the current tree')
    return index(a, x => x.includes(fragment) && !/\(disabled[),]/.test(x))
  }
  async function clickControl(fragment, expected) {
    const a = await live()
    const id = exactControl(a, fragment)
    const row = lines(a).find(x => x.startsWith(id+' '))
    check(/^\d+ (radio button|disclosure triangle|layout item|image |table |checkbox |pop up button|slider )/.test(row),
          'Use a document object or inspector control')
    check(!/sharing|collaborat|publish|purchase|unlock|password|subscription|generate/i.test(row),
          'Use a dedicated authorized route')
    await app.click(id)
    const b = await state()
    return {sameWindow:lines(b).some(x=>x.startsWith('0 standard window ') && workURL(x)),
            expected:!!expected && b.includes(expected), dialog:/dialog Description: alert|^\s*\d+ sheet /m.test(b)}
  }
  async function slider(fragment, oldDetails, newValue) {
    const a=await live()
    const id=exactControl(a,fragment)
    const row=lines(a).find(x => x.startsWith(id+' '))
    check(/^\d+ slider \(settable, float\) Help: Adjust (the transparency of|color intensity|shadows and highlights)/.test(row)
          && oldDetails && row.includes(oldDetails), 'Verify the exact editable slider and old value')
    const selected=lines(a).filter(s => /^\d+ (image|layout item) \(selected\)/.test(s))
    check(selected.length===1, 'Choose one drawing')
    const floor=row.includes('transparency')?0:-1
    check(Number.isFinite(newValue) && newValue>=floor && newValue<=1, 'Out of range')
    await app.setValue(id,String(newValue))
    const b=await live()
    const next=exactControl(b,fragment)
    const fresh=lines(b).find(x=>x.startsWith(next+' '))
    const v=fresh.match(/Value: (-?\d+(?:\.\d+)?)/)
    return {value:v?Number(v[1]):null, confirmed:!!v && Math.abs(Number(v[1])-newValue)<.0001}
  }
  return {state,live,report,open,body,replace,save,close,pdfPanel,exportPDF,clickControl,slider}
}
