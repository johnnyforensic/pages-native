# Working through Apple Pages

Use Apple Pages for its actual layout engine, editing commands, native import and export, and features outside the tested IWA writers. A [feature index](FEATURES.md) row gives the relevant route. A guide link or a visible menu is weaker evidence than a native save, reopen and content check. The app tests here used Pages 16.0, build 7052.0.68 on macOS. Recheck labels and document mode when versions or languages differ.

## Two copies with different jobs

1. Choose the local source and an unused private directory. Close no existing user windows. Run `python3 -m pages_lab stage ORIGINAL.pages FOLDER`. The manifest verifies the capture. A resource catalog rejection leaves a capture only. Do not open it or bypass a failed stage. Review the defect offline and regenerate any faulty synthetic fixture from its plan. `source.pages` is the protected baseline. `Work.pages` is the only copy to open in Pages.
2. Inspect `check`, `summary` and the relevant part of `read` on the baseline. Check comments, review markers, styles, assets, masters, objects and sections before planning an edit. A hidden, protected or unavailable feature needs explicit review. A downloaded or shared document may still refer to an external resource. Do not fetch it implicitly.
3. In Pages use **File → Open**. Verify the full local URL of `FOLDER/Work.pages` and a recognizable marker. Stop on a different window, password, collaboration prompt, repair, conversion, warning, unexpected missing font or asset, or an invitation to use another service. Never click through a repair as proof of compatibility. Do not send or publish anything.
4. Apply one controlled change at a time. Target an object using the native page, object description and size or text. Verify the visible selection and target field immediately before typing. Verify new text in one observation before a separate save or submit action. Count affected items. Confirm selectors again after a sidebar refresh.
5. Save only that copy. Verify the **Edited** indicator clears, close the exact document, refresh the picker and reopen the same URL. Check each edited object, all other required features and any new warnings. Keep the original and baseline closed. Do the export before making temporary editability probes. Probe on a further work copy if the final file must stay unchanged.
6. Review the raw and modeled differences, render every page, verify the original again and retain only the desired result. When a confirmed change was made directly on `Work.pages`, make a final independent byte copy to a fresh destination. Never replace an existing source or use a shared original as a target.

## Guarded computer use

[The JavaScript helper](native/work.js) is a source recipe for the authorized computer-use REPL on macOS. It takes a live Pages app handle and one absolute staged filename. It has no filesystem, clipboard-read or networking capability. Do not run it as a background process or through a shell to control the app. With a computer-use interface that accepts only literal scripts, inspect the local helper and declare its function in that REPL. Use only its documented app calls. Use a separate invocation to get the application first. Keep the state of other documents out of the transcript.

```js
var pages = await cua.getApp('com.apple.Pages')
```

After reading the returned app state, navigate to the new stage folder in the Pages Open panel using verified controls. Declare `pagesWork` from the helper. Replace the path below with the actual staged path. Perform calls in separate steps, inspecting each result and the relevant UI before continuing. The following example uses the synthetic Math document.

```js
var w = pagesWork(pages, '/absolute/stage/Work.pages')
nodeRepl.write(await w.open(['An evening calculation','Quadratic sum']))
```

```js
nodeRepl.write(await w.body('An evening'))
```

Confirm `exact` and `uniqueInBody`. Pages sometimes omits the separate focus line immediately after a successful accessibility selection. Verify the body node, current URL and highlighted phrase. The helper rejects changed body text, competing focus, missing selection and multiline entry. With ambiguous text or multiple body nodes, use the native selection controls or a direct UTF-16 patch with explicit guards.

```js
nodeRepl.write(await w.replace('An evening','A morning'))
```

Check `bodyMatches` and the edited title before saving.

```js
var markers = ['A morning calculation','attachment: x = fraction','attachment: square root of, 49']
nodeRepl.write(await w.save(markers))
```

Call `w.report(markers)` if needed. Require all markers, the intended page count, no warning and a cleared edited state. Call `w.close()` only after that check. Reopen via `w.open(markers)` from the correct folder. A stale picker row can have an unresolvable URL after a native save replaces a file. Navigate up one level, then return to the verified folder and insist on the full URL. Never open another file named Work by basename alone.

For inspector work, `w.live()` returns the current work-window accessibility tree. Read only the relevant lines locally. `w.clickControl(fragment, expected)` selects a unique unambiguous sidebar control or object and reports the expected state. `w.slider(fragment, oldDetails, newValue)` guards one selected drawing and its old transparency, exposure or saturation value. Use current names from the tree, never numeric IDs from an earlier call. Inspect the returned state and confirm the physical target. A stale element error can occur *after* a setting changes. Inspect before repeating.

After confirming the reopened document, use `w.pdfPanel()` to stage a Best-quality PDF with unchecked extra options. Confirm the exact folder and unused filename on screen. In a subsequent invocation, `w.exportPDF()` verifies the save panel and exports `Work.pdf`. It stops on a collision or an unexpected dialog. Inspect the result and the local file separately. Run `node native/test_work.js` to check the helper against isolated mock controls. The mock checks have no access to Pages.

## Additional local exports

Use File → Export To on a saved work copy. Check the format, destination, name, quality, accessibility and review options every time. Check authored metadata for EPUB and confirm whether the cover, contents and fonts should be included. Page layout uses fixed layout. Only flow offers plain or rich text. Images need a page range, format, quality and any review layers. Stop at an unexpected password or protected file. Never use an external publishing command as a local export.

Declare [pagesExports](native/exports.js) after `pagesWork` in the same authorized REPL. Set `var ex = pagesExports(pages, w, '/absolute/stage/Work.pages')` using the exact work path. Use the steps below in separate calls. The helper has offline selector tests based on live controls. It cannot check the local filesystem.

1. Confirm that the document is saved, then use `await ex.begin('docx')` or select `epub`, `txt`, `rtf`, `images`, `legacy_xml`, `template` or `reduce`. The open document may disappear from the accessibility tree while the option sheet is present. Inspect the entire sheet. Confirm the active format, metadata, options, and destination in the same uninterrupted interaction.
2. For EPUB, explicitly set both `await ex.book('title','Night Garden Flow')` and `await ex.book('author','Field Study Lab')` with the intended values. Verify both before proceeding. Check the language, category, layout, cover, table of contents, spread and font choices. Choosing the first page as a cover can remove its searchable text from a reflowable book. Prefer No book cover when its text must remain in the reading order.
3. For images, inspect Pages → From, verify each endpoint, format and review settings. For a small page range, the filenames may start at 1 even if the first exported page was page 2. For RTF, the app chooses `.rtfd` when it needs an attachment package.
4. With the selected options verified and a fresh, collision-free stage, use `await ex.stage('docx',['Description: Word, Value: 1'],'Work.docx')`. Supply the actual unambiguous option snippets. For example `await ex.stage('images',['Value: PNG','images from a range of pages., Value: 1'],'Work')`. The usual targets are `Work.txt`, `Work.rtf`, `Work.rtfd`, `Work.docx`, `Work` for an image folder, the title plus `.epub` and `Work.template`. For `legacy_xml` and `reduce` supply a separate unused name such as `Legacy.pages` or `Reduced.pages`. Pages initially proposes the active document name in both cases. The helper replaces the proposed name before the final check.
5. Verify the exact folder URL, filename and extension in the save panel. Recheck local nonexistence independently, including case-insensitive clashes. Only then call `await ex.finish('docx')` with the chosen operation. Stop on a collision. If the helper rejects the sheet, inspect the actual result before any retry. Never click Replace.
6. Inspect progress and all conversion warnings. Keep an account of every change. The helper leaves alerts for review. Run [the export checks](VERIFY.md#supplementary-exports). Closing a sheet does not establish that the output is valid.

### Local template and file-size controls

For a private template, File → Save as Template → Save… creates a local `.template`. Do not use Add to Template Chooser, which may sync. Inspect the custom template, then open a separate copy in Pages. Select New Document at the explicit custom-template prompt. Confirm the new untitled document, numbering, object types and page count. Save it in a fresh local stage. Check independent document identity, native content and a PDF export. Never generate a template by changing a filename extension.

File → Reduce File Size → Reduce a Copy can alter image resolution, poster frames, audio or movie segments. Review options first. Give the copy an unused filename, preserve the full-resolution source, compare media and verify that rendering changes are limited to the intended objects. Pages may reuse the stable document identifier. The native file-size estimate and the disk size can differ. For byte-preserving recompression, see `package --compact --smaller`.

### Converting document modes

Start with an inspected, disposable copy. Verify all body text, section count, inline objects, links, page-template assignments and hidden stories. File → Convert to Word Processing adds body frames. Save, close, reopen and check them along with every page layer. Convert to Page Layout can delete the entire body including inline drawings. Cancel if anything would be lost without authorization. The empty-body test still presented that warning. Keep the previous version and inspect the resulting body and all fixed objects independently.

## Native editing recipes

Use a clean stage per experiment. Empty defaults, inherited style values and automatic sizing can look alike. Check the underlying structure before and after a save.

| Goal | Native action | Independent check |
|---|---|---|
| Body text | Select a unique word in Body. Keep paragraph and character styles visible during replacement. | Reopen and compare full text, range boundaries, style IDs and following anchors. |
| Paragraph or list | Select complete paragraphs and use Format → Text → Style, Layout or More. Apply a named style or update a selection. | Check list nesting, start or restart, first and hanging indents, tracking and leading. Confirm whether any other paragraph changed. |
| Page and section setup | Use Document → Document or Section. Check the Document Body setting first. | Verify page size, margins, column breaks, real sections, first-page and left/right variants. Changing mode can remove body text. Use a fresh file or an expressly intended copy. |
| Layout templates | Select the page thumbnail and verify Page Template. Edit Page Template opens the master navigator. Select its thumbnail, then use its own context menu for Duplicate or Rename. Verify the selected name in the editing bar and finish with Done. | Reopen, select each page, inspect the Page Template button and check tags and layer order. A context menu with only New Page and Paste is the wrong target. |
| Text prompt | Select the complete prompt in Body or the intended page instance and enter the value. | Check the consumed marker, adjacent UTF-16 runs and all other prompts. Inspect an unfilled duplicate separately. |
| Table | Click the table and then the intended cell. For a formula, use Insert → Formula or the cell editor. Confirm the expression and range before committing. | Verify the formula bar, stored program, numeric cache and dependent values after a real input change. Check every cell against the PDF. |
| Chart | Select the chart and choose Edit Chart Data. Use the Chart, Axis and Series inspectors for settings. | Reopen the data editor. Compare labels and numbers, selected dataset, legend, series colors and rendered marks. Exercise the slider on an interactive chart. |
| Picture | Select the intended picture. Use Format → Image → Edit Mask or Format → Image → Mask with Shape. Press Return to finish a preview after inspection. | Verify original image checksum, mask owner, local crop box, thumbnail if present, and visible edges. Reset Mask can leave a full-size rectangular mask. |
| Picture adjustments | Use the Image inspector for exposure and saturation or Advanced adjustments for local color and detail sliders. | Verify values, source and adjusted renditions. If Save becomes disabled after a floating palette closes, reselect the intended window. On this Mac, opening and closing a separate synthetic tab restored the main-window commands. Recheck Edited and disk bytes. |
| Geometry and effects | Select the item. Use Format → Style for fill, stroke, shadow, reflection and opacity. Use Arrange for angle, flip, lock and layer order. | Check all selected objects and the complete visible bounds. A shadow, caption, rotation, callout tail or reflection may extend beyond the nominal frame. |
| Object label | Select the object and choose Add title or Add caption. Choose Edit title or Edit caption and verify that the label textbox has focus. | Reopen, confirm distinct storage and parent, and check that the label actually renders. |
| Equations | Use [the equation workflow](EQUATIONS.md#create-a-new-rendering-in-pages) and [staged helper](native/equations.js). Choose Insert → Equation. Enter LaTeX or MathML, confirm the preview and commit separately. An existing inline equation can be selected from the preceding body text with Shift–Right. | Verify selection of exactly one attachment, the mathematical source, embedded PDF, baseline and accessible wording after reopening. Direct reuse binds a native Pages donor. |
| Live contents | Place a TOC through Insert → Table of Contents. Choose scope and heading levels. Change one heading on a proof copy. | Confirm the entry and its destination, then compare page numbers and the heading on each target page. Allow Pages to update pagination. |
| Notes and fields | Use Insert for footnotes, section breaks, page numbers, dates, bookmarks and merge fields. Inspect Document → Footnotes for section or document endnotes. | Verify note location and numbering, page fields on every page, bookmark targets and placeholders. Adding a merge tag does not run a mail merge. |
| Language | Use File → Advanced → Language & Region on the document. Use the installed text controls for vertical text or phonetic guides where available. | Verify document locale, orientation and actual glyphs. Do not change system languages to force an option. |
| Review | Work offline on a fully independent copy. Select the highlighted text, not the entire paragraph. Use the comment or review toolbar. | Compare original, current and raw text, comment threads, counts and anchors. Track other reviewers’ changes. Accept or reject only the intended ranges when authorized. |

## Review in Pages

Use `read` with `outline --ids --review` and compare `--reading current`, `--reading original` and `--reading raw`. Record the exact revision IDs, user-authorized decision or targeted thread and before text. Use the Comments & Changes sidebar. Open the local [review helper](native/review.js) and declare `pagesReview` as for `pagesWork`. Create `var rev = pagesReview(pages,w)`. Inspect each result in its own step.

- `await rev.status()` checks visible controls. `await rev.pause(true)` pauses active tracking. `await rev.pause(false)` resumes. `await rev.display('markup')`, `'markup-without-deletions'` or `'final'` changes display only.
- `await rev.selectChange(raw,context,bodyNode)` requires the exact raw selected text including any insertion and deletion and a longer unique visible phrase. The visible body index starts at one. Verify the range and both decision buttons, then call `await rev.decide('Accept',raw,context,expected)` or `'Reject'` only for the intended revision. A selected range can include more than one change. Bulk actions and turning off tracking need explicit intent.
- For a requested reply to a local, independent thread, call `await rev.reply(parentText)` and verify the empty field. In another step call `await rev.enterReply(parentText,replyText)`. Confirm the exact parent and entry, then `await rev.finishReply(parentText,replyText)`. Do not post to a shared document. Recheck the author label, associated range, chronology and remaining replies after reopening.

After saving and closing, run `python3 -m pages_lab review-check FOLDER/source.pages FOLDER/Work.pages PLAN.json` as well as the regular audit. See [reply](evidence/roundtrips/Review-40-161.json), [edit](evidence/roundtrips/Review-161-162.json), [remove a reply](evidence/roundtrips/Review-163-164.json) and [accept](evidence/roundtrips/Review-34-167.json). Use your actual local IDs. The checker verifies one action at a time. It does not apply decisions or support every object anchor.

## Style overrides and linked frames

Use [style.js](native/style.js) with `var s=pagesStyle(pages,w)` after selecting a single paragraph fragment and opening the relevant inspector pane. Inspect `await s.status(words)`. Pass an exact returned row to `s.step(words,row,'Increment')`, `s.step(words,row,'Decrement')` or `s.toggle(words,row)` for a supported checkbox. Check the new value and the selected paragraph. An asterisk denotes a local override. `s.update(words,name,newRow,'document')` requires the current override and a visible matching control value. Use Update only for an intended change to the whole document. Check another paragraph that shares the name, an unrelated paragraph and local variations on a saved and reopened copy.

Use [thread.js](native/thread.js) with `var th=pagesThread(pages,w)`. Select a frame with a distinct position and marker, or select it directly and call `await th.selected()`. Verify its description and handle. Call `await th.open(frame)` for the currently linked box. Check the exact displayed order or action before a separate `await th.choose(frame,label)`. `th.connect(frame)` expects an empty, unlocked native placeholder. Verify the destination by story ID after saving. When starting a thread on a populated box use its top handle after checking the source and the absence of another target. Pages can merge populated boxes without another dialog. Use the direct operation for explicit empty targets. Inspect a possible merge in Pages without confirming it unless merging is intended.

Layout Order provides choices within a page. Removing a frame reflows text in the others. Removing the last box from the thread keeps the story inside it. Deleting that box can lose its text. Lock and Unlock affect the entire thread. Check every numbered handle and the final overflow indicator. For a native text edit, several frame nodes can expose the same complete story. Select by page, location, thread and phrase, check the real highlighted range, then enter the replacement separately. Close and reopen before checking reading order and exporting. `node native/test_thread.js` runs isolated safeguards for these helpers.

## Table cells

Use `const grid=pagesCells(pages,w,{name:"Table 1",rows:7,columns:7})` from [native/cells.js](native/cells.js) with the staged filename and exact native table details. Check `await grid.status()`. The helper enumerates rows and columns by position, so repeated values cannot silently select a different cell. It stops for ambiguous tables and incomplete, hidden or merged grids. If Pages exposes only part of the table, inspect the actual cell and formula editor manually.

1. In separate steps, call `begin("F4","32")`, inspect the selected editor and call `type("F4","32","32","40")`. The second argument is the previous display. The third is the actual editor text, which can differ for dates or currency.
2. Confirm the staged text and a different simple neighboring cell. Use `commit("F4","40","F5","54")`, then inspect the result. This double-clicks a known neighbor. Return can insert a line break in the cell. Use `leave("F5","54","54")` only on the unchanged neighboring editor. The helper does not save. Verify both neighbors and formulas before saving, and again after reopening.
3. For a format change, select actual cells using the grid and Shift with the arrow keys. Open Format → Cell. Read `status()`. Pass the exact selection map and current display name to `open(selection,"Automatic")`. After reading the choices use `choose("Number")`. For decimal places call `step(selection,exactStepperRow,"Increment")`. Recheck selection and visible data on every operation. A multi-selection date popup can temporarily show None. Read the applied format after closing it. Audit old and new types, raw values, signs, precision, hidden formats, formula results and cell bounds.

If the literal editor reports `**13**` for the displayed number 13, use the complete editor string as the third input to `type`. The helper selects the text between the bold markers, verifies the selection and checks the staged bold value. For selected-cell traits use `look(selection)`, then `textChange(selection,exactRow,"toggle")` or a visible size stepper and `"Increment"` or `"Decrement"`. For a fill use `palette(selection,exactPickerRow)`, inspect the returned list and call `fill(exactPreset)` in a separate step. A row missing from this list requires direct inspection. If Pages presents only row headers and columns in its accessibility tree, do not infer hidden cell IDs. Inspect the active outline in the actual table and confirm the address and prior value first.

### Native formula entry

Use the [cell helper](native/cells.js) on a fully visible unmerged table. Select one body cell. Verify the current selection with `status()`. For example, for D2 displaying 0.325, run `const pending=await grid.formula("D2","0.325","B2+C2")`. The helper types the equals sign separately and checks that the dedicated editor window belongs to Work.pages. Its accessibility text often substitutes generic tokens for actual cell references. Inspect the actual formula window, including header names, addresses, fixed flags and operators. Only then run `await grid.confirmFormula("D2","B2+C2",pending.display,"1316")`. Inspect the result, save and reopen. The measured control uses 1234.875 and 81.125. For a different document, supply that document’s verified operands, expression and expected display. If a token cannot be confirmed, cancel in the editor.

For autofill, verify the source formula, then select it and the intended destination cells. Use Format → Table → Autofill Cells → Autofill Down, or choose the corresponding enabled direction. This can replace literals. Confirm authority and check every destination cell. Re-read `cells`, verify the adjusted relative references, and compare the PDF with a reference. On a separate work copy change a precedent and check recalculation. `node native/test_formula.js` tests the helper guards. The controls use the equivalent live editor steps.

### Existing highlighting rules

With exact cells selected, inspect `await grid.inspectRules(selection)`. A selection map contains addresses and the exact cell label values from `status()`. Some native changes add `, Custom Style` to those strings. Inspect the order, comparison and literal first. For a simple numeric threshold, stage `await grid.prepareRule(selection,1,"Greater than","0.25","0.35")` and inspect the focused field and current value. In a separate call, use `await grid.commitRule(1,"0.35")`. Verify the resulting selection and use the fresh map. For an existing custom style, use `ruleTrait(selection,1,"Greater than","0.35","bold",true)`, with `bold`, `italic`, `underline` or `strikethrough`.

The Add a Rule and predicate category popovers were visible but did not reliably accept synthesized clicks here. Never assume a choice applied. Confirm the new predicate name, values and range in the inspector before proceeding. Use the direct writer for the proven subset or retain the intact duplicate and state the remaining native step. Do not hard-code popover coordinates. Confirm the result by editing an input on a separate duplicate, saving, reopening and checking the native rule, cached result and PDF color.

## List controls

Use [native/list.js](native/list.js) after staging. Select complete item text, excluding an extra paragraph boundary. Keep line breaks exactly as shown. Open Format → Text → Style and disclose Bullets & Lists. Use `const labels=pagesList(app,work)`, then `await labels.status(text)` to inspect the exact controls on that selection. Pass the full displayed row to `await labels.open(text,"style",row)` or `"number"`. Inspect the returned options and in a separate call apply one exact entry with `await labels.choose(text,entry)`. The popup may temporarily hide the selection. The helper rejects a changed popup, control or selection. Reinspect the document and verify the requested list is still selected.

For nesting, tiering or restart use `change(text,row)` on the verified option. For a symbol, inspect `prepareSymbol(text,row,symbol)`, then call `acceptSymbol(text,symbol)` only after confirming the correct focused bullet control and value. Pages did not commit the bullet when only the accessibility Confirm action was used. Verify it after leaving the field. For an image use the local custom image chooser and verify the embedded resource. For a new style, open the picker and press New Style. Inspect the focused, editable name, set its value, verify it, then press Return separately. Check that the new style appears when a different paragraph is selected. After saving and reopening, inspect `lists`, `read --hash-media`, the style menus and the exported PDF. The helper does not save or rename styles.

## Selection, arrangement and wrap

With [pagesArrange](native/arrange.js) and a verified Work.pages file, start with `const arrange=pagesArrange(app,work)` and `await arrange.status()`. Use unique visible entries with their full position and size. Labels returned by the helper may contain text. Keep these local.

1. Select with `await arrange.select([first,second])`. Confirm exactly those items. In an overlap, an accessibility click on the lower item can select the uppermost shape instead. Stop on a mismatch. To select all artwork on a synthetic page, start with a verified multi-object selection, use Select All, inspect the selection, then Shift-click exclusions individually. Never apply that shortcut to an unverified story or production page.
2. Use `await arrange.prepare([first,second],'Group')` to stage an enabled item in the Arrange menu. Inspect the menu and action. Then `await arrange.commit('Group')` in a separate call. Ungroup, layering, alignment, spacing and locking commands use the same pattern. Check group membership, back-to-front order, and actual coordinates after the operation. Arrow keys move a selected object, with Shift giving ten-point movements in the recorded controls.
3. Use `await arrange.inspector(first)` on one selected object. For positioning choose `await arrange.option(first,'Stay on Page','Move with Text')`. Verify the anchor in the text. For wrapping use `await arrange.wrap(first,'Automatic')` and confirm the menu. Separately call `await arrange.applyWrap(first,'Around')`. Recheck fit and clearance, then `await arrange.option(first,'Contour text fit','Rectangular text fit')` if needed. Automatic can reset the fit. Reselect by the new label after a move.
4. Repeat the save and reopen procedure. A diagonal distribution can choose different endpoints from the ones intended. Use explicit ordered centers for a fixed result. Render after a text-length change to test anchor travel and clipping.

## 3D objects

Use Insert → Choose for a trusted self-contained USDZ. Select it in the document and open the 3D Object inspector. Change one axis at a time and confirm each angle. To retain a new description, move focus from the description to an angle field in that inspector. Under Arrange, check Move with Text versus Stay on Page. Confirm position after changing the mode.

For an existing model in a staged file, declare [pagesScene](native/scene.js) after pagesWork. Create `const scene=pagesScene(app,work)`. Use `await scene.select('Specimen.usdz',description)` with the exact text in the Pages inspector. Verify the returned X, Y and Z values. Call `await scene.input('X',0,22)`. Check `ready`, the values and destination. In a separate call use `await scene.commit('X',22)` and confirm the result. Repeat for Y and Z. Save, close, reopen and reselect the model. Compare the final orientation, outline and embedded USDZ digest. Confirm that the rotation handle remains available. The helper covers whole degrees 0–359. Use the native inspector for other values.

## Gallery and media inspectors

Use [the media helper](native/media.js) with `var media = pagesMedia(pages,w)`, an open Format sidebar, a visible object and unique descriptions from the actual file. It follows the tested native controls. Its separate mock tests check guards. Inspect actual accessibility rows and the visible result with each new document. Avoid clicking a playback control to select an object.

- `await media.select('Gallery','A study in light')` targets the title in the Gallery example. For an untitled gallery use an empty string only if unique. Inspect the selected slide, count and caption mode. `await media.slide(2,'Slide26.png')` targets a particular visible filename and one-based row. Check the picture, caption and description. The separate `await media.moveSlide(2,'Slide26.png','Re-order backward')` verifies the row and resulting order. Other observed actions are `Re-order forward`, `Move to front` and `Move to back`. Confirm another slide to commit an image description. Verify every slide after reopening.
- `await media.select('Movie',description)` or `'Audio'` uses the object's exact description, a contextual menu and Escape. Expand Edit Movie or Edit Audio if time fields are hidden. `await media.status()` reads the inspector. `await media.setLevel('volume',0.25,0.375)` changes this object's volume. `'poster'` uses fractional slider position, distinct from the seconds in a direct plan. Verify the displayed time. Do not change system volume.
- For one field, use `await media.inputTime('End time','00:00:04.000','00:00:02.750')`. Confirm the value, focus and target. Then call `await media.commitTime('End time','00:00:02.750')` separately. To save a movie or audio description, enter the description, check its full text and move focus to the start time in the same inspector before saving. Tab or switching inspectors alone lost edits in testing.

## Audit after a native save

```sh
python3 -m pages_lab snapshot ORIGINAL.pages FOLDER --verify
python3 -m pages_lab inventory FOLDER/source.pages --against FOLDER/Work.pages -o FOLDER/records.json
python3 -m pages_lab audit ORIGINAL.pages FOLDER -o FOLDER/review.json
python3 -m pages_lab audit ORIGINAL.pages FOLDER --expect EXPECTED.json -o FOLDER/checked.json
```

A first audit can return 1 when changes require review. Inspect `model_differences`, changed counts, changed or removed records, raw summaries, media checksums and warnings. Use a plan like [the equation title example](evidence/roundtrips/Math.expect.json). Use the current verified file digest in `reviewed_work_sha256` only after reviewing the raw delta. That digest binds the review to this exact candidate. It cannot excuse lost unmanaged members or new structural warnings.

- `allow_paths` lists exact changed modeled paths. Avoid broad allowances. `counts` sets expected final object counts.
- `text` compares the entire named story with the expected `after` value and optional `before`. `storage` is a numeric ID or `"body"`. This plan can contain private text.
- `allow_removed_types` lists individually reviewed record types that Pages regenerated or intentionally removed. `allow_removed_media` is a list of exact removed data digests, including each repeated loss. Check replacement, provenance and authorization separately.
- `require_change` requests a visible model difference. A purely unmodeled change needs explicit native inspection. A clean audit does not establish complete semantic equivalence.

If the same operation has a direct implementation, also run `compare BASE.pages NATIVE.pages --native --patch PATCH.json`. Otherwise compare the inspected native model with the requested outcome. Inspect all warnings and exports. Recover from an unexpected result by starting from the verified baseline in another stage. Do not overwrite a candidate or waive a loss by changing the test to match it.

## Actions that need other infrastructure

A Pages window is necessary for the app recipes. This skill does not silently enable accessibility permissions, subscriptions, external AI tools, cloud processing, document sharing, protected features or integrations. Live collaboration, publishing, sending and payments require separate authorization. For a platform-only operation preserve the relevant original content, identify the exact missing capability and report the blocked step. Do not use the PDF or a flattened rendition as the native deliverable.


## Chart inspector

Use [pagesPlots](native/plots.js) with `pagesWork`. Select one chart by its exact accessibility type and unique markers in its own data. The following isolated sequence assumes the corresponding 3D column chart. Read the current rows first and use their actual content. Keep every call that selects or sets a value separate from a commit.

1. Use `var plot = pagesPlots(pages,w,{type:'3D Column Chart',markers:['Morning, X, Mint, Y, 18']})`. Run `await plot.select()`. Check the geometry and visible data. If the same data appears twice or the type is different, stop and disambiguate using the visible page and controls.
2. Open Format → Chart. Expand the required section, then inspect `await plot.status('Chart')`. Use `await plot.tab('Chart','Axis')` for a new tab. A chart family may expose Series, Segments or Wedges. Use the current tab and the complete observed row for every control below. Return to Chart when needed.
3. Use `await plot.toggle('Chart', row)` for a visible checkbox. For a popup, use `await plot.open('Chart', row)` and inspect the returned alternatives. Then use `await plot.choose('Glossy')` only if that exact option is present in the lighting menu. A changed menu blocks the action.
4. For a numeric field such as scene rotation, use `await plot.number('Chart', row, 25)`. Check focus and the displayed units. Confirm `await plot.commit('25°')` in a separate call for that result. For 3D rectangular columns `await plot.depth(old,25)` moves the slider from the measured old percentage. Check the resulting frame. Native depth changes can refit the chart even when the direct writer maintains a constant frame.
5. Save, close and reopen this exact copy. Check the native data editor and inspector, the plotted grid, marker and reference positions and the complete export. Include clearance rules for close labels. A PDF cannot establish live data, animations, trendline behavior or whether the right object was changed.

## Duplicating and removing objects

The [whole-object helper](native/duplicates.js) covers one isolated literal table or one chart in a staged document. Use a copy without active dependencies, review changes or external references. Inspect formulas and the full table index first. A table cell selection may leave the Delete command acting on a cell. Never use it to infer a whole-table deletion.

On a simple table, use `grid.begin('C2','3.75')` and then `grid.leave('C2','3.75','3.75')` after verifying the exact unchanged editor. This leaves one cell selected. In the measured Pages version Edit → Duplicate Selection duplicates the **table** in this state. Use `var copies=pagesDuplicates(pages,w,'table',['Plot','3.75'])` or substitute `'chart'` and two distinctive data markers. Examine `var before=await copies.status()`. Confirm one original, its name, its bounds and selection. Follow these actions separately.

- Stage with `await copies.prepare('Duplicate Selection',before)`. Ensure the reported object is correct. Invoke `var both=await copies.invoke('Duplicate Selection')`. Check the new name, both data sets and the selected second item. A chart copy can sit exactly on top of the first. An inline table adds a second attachment in the paragraph.
- For a new table without a visible title, open Format → Table and run `var distinct=await copies.title(false)`. For a copied chart with a visible legend, choose Chart and use `var distinct=await copies.legend(true)`. Verify that only the duplicate changed. To keep that copy, arrange it and check flow or overlaps before delivery.
- For a cleanup test, keep the second object selected and use `await copies.prepare('Delete',distinct)`. Check its identity and the untouched original, then use `await copies.invoke('Delete')` separately. The helper permits removal of this just-created, visibly distinguished copy. For removal of other objects use the actual Pages selection with separate checks for dependencies, comments, captions, layout and authority.
- After saving, close and reopen, audit both local files and inspect all pages. Compare against the original when testing cleanup. A table's model identity and a chart's settings identity matter even when the visible results are indistinguishable.

## Custom cell formats in Pages

Use `pagesCells` with the exact table name and dimensions. Include the exact `caption` in its options when a caption is present. The following steps exercise the measured English number editor. Format sheets can hide the parent URL. Stay in the same verified interaction and stop if the active document or sheet changes.

1. Select the old displayed value on one cell. Check Format → Cell. With `var selection={C2:'3.75'}`, use `await grid.open(selection,'Automatic')`. The result can include simple named formats. Use `grid.choose('Field sample')` only when the name occurs once and you intend to reuse it.
2. To create a format, use `await grid.startCustom('Number')` from the open menu. Verify the real token, type, name and example. Standard Text and Date & Time tokens are also recognized.
3. Use `await grid.draftCustom('Field sample',' cm')`. Inspect the preview, native token and complete suffix. Only after a separate observation use `await grid.applyCustom('Field sample','4 cm')` for that exact preview. This returns to the same work window. If the displayed value has yet to refresh, inspect again before repeating any action.
4. To change a shared definition, first inventory every use locally. Select a linked cell and Edit Custom Format. Preserve all applicable tokens. Inspect the preview and check the result on other cells after saving and reopening. Delete Format resets all affected cells and charts. Prefer detaching one cell through Data Format for a local change. Use the native sheet for advanced tokens and rules. Compare actual old and new data, header references, visible cells, clipping and each dependent formula. New selectors have [isolated tests](native/test_custom.js).


### Line editing

Select the intended line by its exact size and position and open Format → Style. Record both endpoint values, stroke type and width. On a simple left-to-right line the Left and Right settings mapped to the first and last points. Check orientation on other paths by inspecting the export. In the Stroke menu a brush choice can change the width. Read it again before saving. On a duplicate, choose the appearance, check that the other end is unchanged and reopen. Use Format → Arrange for a connection line. Move each target on a further work copy to test live attachment. Check Start and End separately in Offset Connection. The accessibility name of a routed connection can change to Shape. Use the offset controls and the two verified targets to distinguish this from an ordinary line.

[The line helper](native/lines.js) uses `var line = pagesLines(pages,w)` and the verified `Work.pages` stage. For a new connection, select one ordinary shape then Shift-click the second, verifying the size and position of both. Call `await line.pair()`, review the two targets, and pass the returned list to `await line.prepare(pair,"Curve")`. Choose `Straight`, `Curve` or `Corner`. Confirm the command in the open Insert menu. In the next action call `await line.insert("Curve")` with that same route. Select Arrange and inspect `await line.arrange()`. Pass that returned object as the first argument to `reroute(current,"Corner")` or `gap(current,"start","Increment")`. Offset steps on the measured Mac were 18 pt. Recheck the actual number before continuing.

For a selected line with its endpoint controls visible, use `await line.style()`, inspect its settings and then `await line.choose(current,"Right","filled arrow")`. The inspector accepts `Left` and `Right`, and `stroke` for the pattern. Values use the printed menu labels. Choose `none` for a reset. The right inspector control in one saved connector mapped to its start ID. Verify which actual target has the arrow. Save the exact copy only after checking it. The helper includes offline guard tests and the actions were measured individually on native synthetic copies.
