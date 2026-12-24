# Native Pages evidence

Read the [v1 release notes](V1.md) for the final focused checks, the tested limits and what remains experimental. The [local discovery report](evidence/checks/skill-validation.json) verifies one enabled skill. See [focused results](evidence/checks/v1-focus.json) for the latest representative replay.

This local report concerns the installed Pages 16.0 (7052.0.68) on macOS 27.3. It describes measured behavior. See the [capability matrix](FEATURES.md) for individual actions and the [verification procedure](VERIFY.md) for replay. Some capabilities require a native Pages window. A guide entry, an observed control and a saved, independently verified result carry different levels of evidence.

## Reproducible checkpoint on December 23

[The offline replay](evidence/checks/replay-20261223.json) completed successfully. It parsed 1,010 control archives containing 612,474 native records. It exercised 214 direct derivatives, 98 comparison pairs and 329 native PDF checks covering 480 pages. Across the paired renders, 129 pages matched pixel for pixel at the tested scale. These are counts of checks. Some fixtures are reused for several assertions.

The run checked 1,728 text markers, 3,594 cells, 95 internal links, 18 contents entries and 1,268 drawing frames. It included 303 chart-format transactions, 24 line-style changes, five connection edits and eleven custom cell-format changes. The negative controls caught eight hidden words, 135 missing characters in linked text boxes and overlapping chart labels. Three examples are deliberately incorrect and remain under diagnostics.

The replay uses local archived exports and does not operate Pages. It predates the newer equation-transfer, recipient-batch and text-gradient changes. Those have separate structural tests. A later live run must confirm their presentation on the current app build.

## What the tests establish

- Multiple native files created through the IWA writer opened in Pages, with actual text, styles, tables, images, charts or shapes. The paired tests apply a matching change independently through Pages, save and reopen, and compare a fresh PDF with the direct edit. Proof checks include font and size, color, alignment, running fields, clipping, cell positions, internal links, page dimensions and pagination. The negative case intentionally retains hidden words in a small textbox.
- Separate controls exercise native chart conversions, merged cells, changing the input of a live formula, editing a live heading, revising LaTeX, changing note placement, toggling object lock, resetting masks and adjusting pictures. The 26 chart controls include interactive and 3D types. A PDF shows one state. The native editor is needed for interactive behavior.
- The sample set includes flowing and fixed documents, Letter and A4, portrait and landscape, multiple columns, lists, a table of contents, phonetic guides, vertical Japanese text and an Arabic document locale. Right alignment alone cannot establish bidirectional behavior.
- All 294 installed nonpremium template variants parsed offline. There were 157 word-processing and 137 layout variants, 178,108 records and 2,396 exactly re-encoded logical streams. 157 templates produced warnings including images that were not present in the individual archive. This tests reading. Template instantiation and the behavior of every element are separate questions.
- Five private iCloud Pages documents were copied locally, including older packages and more recent documents. Their checks include byte captures, codec round trips, two bounded edits per copy and reverse comparisons. A disposable edited copy of each opened with the expected new marker. Originals stayed closed and were checked by fingerprint. Only aggregate evidence belongs outside the private test directory.

## Recovered image-catalog failure

At 11:47 Eastern on December 23, Pages stopped while opening the synthetic DirectNocturne file. The previous drawing had already exported and closed. The local diagnostic records a process abort in TSPersistence. Two catalog IDs in the new file pointed to identical preview bytes. That duplicate is the likely trigger. The crash trace does not identify the specific field. The failing copy and untested reset are isolated as non-document files in the private scratch area. Keep them out of Pages.

The corrected [Moonlight](examples/Moonlight.pages) changes just package metadata and the reference in one image record. All original pictures, derived image bytes and adjustment values match the quarantined test. The app reopened the corrected file twice without a warning. The native inspector showed +25% exposure and −50% saturation on the third picture. After Reset, save, close and reopen, both readings were zero and the second image still showed −50% saturation. The direct and native reset exports agreed at 2×. The native save added the existing verified thumbnail to the plain copy as well. The test checks the precise owner list. Labels in this diagnostic intentionally stay unchanged to isolate image effects.

See the [sanitized diagnostic](evidence/checks/image-catalog-incident.json) and [direct](evidence/roundtrips/Moonlight.direct.pdf) and [native](evidence/roundtrips/Moonlight.native.pdf) results. The writer checks duplicate resource checksums before publication, the reader flags the defect and staging refuses to create an app copy. No personal document was open in this test. No restart of the Mac or change to a setting was needed.

## Limits that affect a delivery

Read the matrix row before selecting a route. Direct edits reject unsupported structures. A native save may regenerate caches, identifiers, previews and review anchors. Inspect the changes and the exported document. Pixel agreement can miss a damaged interactive object. Identical bytes in an untouched payload do not establish what a future app will do with it. A clean scan does not prove every formula, import, script, drawing or text layout.

The project is private. No cloud sharing, purchases, account changes, remote intelligence, printer jobs or publishing operations are included in the tests. Protected or externally dependent content stays subject to its actual access and authorization. The installed local skill routes these cases to an explicit decision. Never treat an unsupported requirement as permission to flatten content or discard it.

