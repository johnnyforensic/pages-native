# Checking a Pages result

Use three kinds of evidence. Direct replay checks the binary transaction. A real Pages reopen and edit checks native behavior. A PDF exported by Pages checks pagination and visible output. Keep the baseline, candidate and independent proof separate.

## Equation checks

Run `python3 -m unittest tests.test_equations` and `node native/test_equations.js`. The native control checks read all 14 controls from 971–984, compare ten directed changes and verify normalized native object and attachment records for four creation and insertion cases. For size, pigment and source changes Pages supplies the typeset rendering. Check the source after a live reopen and review the PDF separately. See [Equations](EQUATIONS.md).

## Run the local checks

```sh
umask 077
cd "$HOME/Pages Format Lab"
result="$(mktemp -d "$HOME/Pages-Test.XXXXXXXX")"
python3 -m pages_lab doctor
python3 -m research.matrix --check
python3 -m unittest discover -v
for test_file in native/test_*.js
do
    node "$test_file" || break
done
python3 -m research.arrange
python3 -m research.verify --scale 2 -o "$result/verification.json"
python3 -m research.templates -o "$result/templates.json"
python3 -m research.discovery -o "$result/skill-validation.json"
```

These are local replays. They do not perform fresh interactive edits. The suite checks the observed controls, examples, expected failures and native evidence. The template scan reads the installed nonpremium templates locally. It does not instantiate, purchase or download a template. Inspect the warning counts as well as the number parsed. Discovery launches a new local Codex app-server process, requests the skill list with a forced reload in two directories and checks for one enabled user skill at the intended path. It also runs the local skill validator. No model turn is needed.

## Check an individual example

```sh
python3 -m pages_lab check examples/Garden.pages --spec examples/Garden.json --asset night=examples/Moth.png
python3 -m pages_lab proof examples/Garden.pages examples/Garden.pdf --expect examples/Garden.proof.json \
  --scale 2 --render "$result/garden" -o "$result/garden.json"
python3 -m pages_lab compare examples/Garden.pages evidence/roundtrips/Garden.direct.pages \
  --patch evidence/roundtrips/Garden.patch.json
python3 -m pages_lab compare examples/Garden.pages evidence/roundtrips/Garden.native.pages \
  --patch evidence/roundtrips/Garden.patch.json --native
python3 -m pages_lab proof evidence/roundtrips/Garden.direct.pages evidence/roundtrips/Garden.direct.pdf \
  --reference evidence/roundtrips/Garden.native.pdf --scale 2
```

Inspect the PNGs at readable scale. Check all four corners, margins, leading, headings, bullets, table labels, pictures, legends, captions, text boundaries, page and column breaks and end matter. Check dark and light colors, font substitutions and all intended interactive elements. A matching raster cannot prove that two objects are editable.

- `check` verifies structure. With `--spec` it also rebuilds and compares the output. A direct `compare --patch` replays the transaction, checking records and members with narrowly defined normalization for fresh identities. A ZIP timestamp need not be identical. An unrelated changed logical member should fail.
- `compare --native` compares modeled groups with a Pages resave. Native view state, caches and a few layout-derived attributes can differ. The checker has narrow cases for verified picture previews and equivalent reset masks. Inspect the raw `inventory --against` and run the staged [native audit](NATIVE.md) as well. Unknown properties can be absent from the model.
- `proof` checks dimensions, count constraints, visible modeled word multiplicity, running text where supported, URL annotations and printable glyph bounds. A reading-order mismatch, transformed typography or number formatting can fail a strict test. Diagnose it against the actual rendered page. Do not suppress missing words simply to get a passing result.

### Review and media checks

```sh
python3 -m pages_lab review-check research/controls/34-revision.pages research/controls/167-accept.pages evidence/roundtrips/Review-34-167.json
python3 -m pages_lab compare examples/Motion.pages evidence/roundtrips/Motion.native.pages --native --patch evidence/roundtrips/Motion.patch.json
python3 -m pages_lab compare research/controls/226-group-ungroup.pages research/controls/225-group-split.pages --native --patch evidence/roundtrips/Join.patch.json
python3 -m pages_lab compare research/controls/246-anchor-restored.pages research/controls/247-anchor-reflow.pages --native --patch evidence/roundtrips/Drift.patch.json
python3 -m pages_lab compare examples/Stone.pages evidence/roundtrips/Stone.native.pages --native --patch evidence/roundtrips/Stone.patch.json --asset other=research/controls/217-model-xyz.pages
python3 -m pages_lab compare examples/Gallery.pages evidence/roundtrips/Gallery.native.pages --native --patch evidence/roundtrips/Gallery.patch.json
python3 -m pages_lab compare examples/Motion.pages examples/Mirror.pages --patch examples/Mirror.patch.json --asset mirror=examples/Mirror.mp4 --asset echo=examples/Echo.m4a
```

For a PDF of a document with review material declare `comments:"included"` or `"excluded"` and, when revisions are present, `revision_view:"markup"` or `"final"`. Verify actual review marks and authors visually. A final-view PDF does not remove tracked data from the Pages file. Inspect active and hidden caption stories separately. Neither audio nor a second gallery slide can be established by the first printed page. Verify playback settings, descriptions, slide navigation and source hashes after a fresh reopen. A movie poster or rendered 3D preview may get a new ID on native save. The comparison accepts only an exact PNG match with an equivalent catalog row and the same unique object owner on both sides.

## Convert a package or compact a single file

```sh
python3 -m pages_lab package examples/Garden.pages "$work/Project.pages" --as package
python3 -m pages_lab package "$work/Project.pages" "$work/Compact.pages" --as single --compact --smaller
python3 -m pages_lab compare examples/Garden.pages "$work/Compact.pages"
python3 -m research.packing_checks
```

`single` writes a stored ZIP. `package` writes a fresh directory with a nested `Index.zip`, following the captured directory specimen. `folder` uses loose index files for analysis. Directory publication requires exclusive rename on macOS. Open a disposable copy in the installed app to confirm that build accepts the chosen container. An analysis folder is unproven for delivery.

Without `--compact` every logical member must match byte for byte. With it, only smaller Snappy encodings replace existing IWA frames. Every decompressed record, resource, preview, identifier and property must match. `--smaller` fails before publication if the total content bytes have not fallen. Directory byte totals exclude filesystem allocation and extended attributes. ZIP member order, archive comments, extra fields, timestamps, permissions and empty directories are outside this comparison. Use `snapshot` to preserve the exact input. Pages’ Reduce File Size media transformations need the native app on another copy.

## Check the PDF structure separately

```sh
python3 -m pages_lab tags examples/Garden.pages examples/Garden.pdf --expect examples/Garden.tags.json --order
python3 -m research.tag_checks
```

`tags` checks the native PDF structure tree using Core Graphics. The report omits alternate text. It counts roles, records label matches with one slot per object, omits page template prototypes and checks each simple table’s header and data cell grid. Fixed-page descriptions require that page. An enclosing group gets a page hint only when descendant pages agree. An inline object with no fixed position may match any unused copy of the same description. Duplicate labels cannot identify a unique object. A merged table needs inspection.

An optional `--expect` plan accepts `pages`, `language`, exact `roles` counts including zero, an ordered `sequence` of roles as a subsequence, and booleans `marked`, `structure_tree`, `suspects`, `parent_tree`, `language_present`, `all_pages_indexed`, `descriptions_match` and `table_grids_match`. An unmet assertion fails the check. Without a plan, success means the analysis ran. Always read `review`. PDF hashes bind the result to the actual export.

`--order` lists node indices, parents and page hints in structure traversal order. This cannot determine spoken reading order. For a split grid, set `table_segments` to the array of tables from the matching PDF proof plan and `table_grids_match` to false. Check the order, repeated header rows and per-page cell roles. A fragment match cannot establish that assistive technology sees one logical table. See [Transect](examples/Transect.proof.json). The initial 45 synthetic exports had marked trees and 85 matching description labels. Core Graphics resolved no parent tree or document language in those examples, and reported zero indexed pages. Check these properties on the actual deliverable. Verify heading navigation, table headers, image descriptions, meaningful sequence and link names with assistive technology. This tool does not certify PDF/UA compliance.

## Supplementary exports

When an additional format is requested, export a fresh local copy from Pages. Keep the native master. Inspect in the destination reader too. These parsers have synthetic unit controls. The matrix distinguishes those from exports actually observed in Pages.

```sh
python3 -m pages_lab check-export FOLDER/source.pages FOLDER/Work.epub --expect book-plan.json
python3 -m pages_lab check-export FOLDER/source.pages FOLDER/Work.docx
python3 -m pages_lab check-export FOLDER/source.pages FOLDER/Images --expect image-plan.json
```

The inspection without a plan reports structure and a `review` list. Passing means all declared checks succeeded. A plan may name the exact `kind`, literal `facts` from the report, exact `metadata` as one string or an array per property, and arrays `markers`, `absent` or `sequence`. Text comparisons preserve case and join runs of whitespace after Unicode NFC normalization. Each next sequence item starts after the previous match. For flow documents `body_words` tests word multiplicity and `body_text` tests normalized equality with the current flowing body, omitting attachment markers. Neither covers every story. For example, a table or a caption may add text to one export format and disappear from another. Give them explicit checks. Reports omit the source text and metadata values.

A possible reflowable book plan follows. Use the real intended title, chapter sequence, language and options.

```json
{
  "kind": "epub",
  "metadata": {"title": "Low water", "language": "en"},
  "facts": {"layout": "reflowable", "cover": true, "navigation_files": 1},
  "sequence": ["The first crossing", "The last ferry"]
}
```

For an image series use a directory containing only those files and a plan such as `{"kind":"images","facts":{"images":2,"format":"png","page_aspect":true,"dimensions":[[1224,1584],[1224,1584]]}}`. The dimensions use numeric filename order. Verify page selection against the PDF and inspect for omitted review layers. The checker reads ImageIO metadata, without claiming pixel equivalence.

- `epub` checks container, manifest, local document links, spine order, cover declarations, navigation, font entries, viewport counts, and selected metadata. External links are counted without fetching. Protected fonts remain opaque. Protected text, multiple renditions or unsupported declarations stop the check. Reflow and fixed layout require separate visual checks in a book reader.
- `docx` checks internal relationships, main document text, tables, drawing descriptions, sections, notes, comment references, tracked insertions and deletions, and related parts. Counts describe the package. Markers test main document text, excluding deleted text, comments, notes, headers and footers. Word compatibility and pagination need a separate reader.
- `txt` accepts UTF-8 or BOM-marked UTF-16. Pages exports the flow body. Check expected omissions. `rtf` and `rtfd` read a bounded RTF subset with escaped Unicode, common formatting controls, row and cell delimiters, and package attachment counts. Confirm fonts, objects and conversion to images visually. Complex character sets and nonstandard destinations can require native inspection.
- `legacy_xml` checks a bounded plain or gzipped XML index. With one top-level body storage it counts sections, links, paragraphs, attachments and note references and checks its visible text separately from drawing and note stories. Confirm compatibility in the intended older reader. Encrypted exports, conversion, scripts, network requests, password handling and publication are outside these checks.

## Write a proof plan

Use [Garden](examples/Garden.proof.json), [Index](examples/Index.proof.json), [ChartBook](examples/ChartBook.proof.json) and [a paired edit](evidence/roundtrips/Garden.proof.json) as working examples. The plan should be explicit about the intended result before final review.

| Key | Assertion |
|---|---|
| `pages` | Exact expected page count |
| `markers` | Array with one-based `page` and literal `text` from the PDF. Add `occurrence` for repeats, `region` for position, `font` for PostScript name, `size`, `color`, `align` and `tolerance` as needed. |
| `absent` | Array of unwanted literal strings |
| `pixels` | Compare known flat colors by page, point and optional tolerance |
| `ink` | Require `minimum` square points of marks inside `region` on `page`. With `metric` set to `colored` (default), `dark` or `light`, compare channel spread, inverse luminance or luminance against `contrast` from 1 to 255. |
| `frames` | Check text within supported fixed objects when true |
| `equations` | Match the embedded native rendering by glyphs, position, font, color and scale. Give `object`, `source` and one-based `page`. For inline material add `storage` and UTF-16 `at`. See [native controls](evidence/manual/equations/977.proof.json). |
| `tables` | Check every cell by `object` ID, `page` and `origin`. For a paginated unmerged grid, replace page and origin with `segments`. Give each segment a `page`, `origin` and one-based inclusive `last_row`. See [Transect](examples/Transect.proof.json). |
| `note_pages` | One `[body page,note page]` pair per body marker in reading order. Checks phrases, note paragraphs, small numeral runs, format, restarts and placement. |
| `contents` | Check each cached page, heading and clickable PDF label, consuming one distinct annotation per destination when true |
| `destinations` | Exact multiset of internal PDF links, each with `page` and `to` |
| `reference_pages` | With `--reference`, specify one original page number per result page. Compare a reversed two-page document using `[2,1]`, or a duplicated first page using `[1,1,2]`. Use `null` for an entirely new page and test it separately. Every participating page must match outside permitted differences. |
| `differences` | With `--reference`, permit changes inside only these `page` and `box` regions. The default permits no pixel changes. |

Keep any allowed region tight. Check that each intended visible change really occurred. Check a nonvisual change such as locking directly in the inspector and in the record. PDFKit’s text, glyph positions and rasterization can vary across platforms and fonts. A difference on another Mac calls for inspection.

### Text position and order

Run `python3 -m research.chart_checks` for comparisons against the 18 consecutive category-chart conversions and the interactive bubble dataset advance. Twelve complete 5021 records match, including message descriptors. Seven require substitution of the native plot geometry to match. The grid bytes agree in all 19. The native conversion may also recreate an attachment outside the chart record. Only the dataset check here asserts a full projected semantic match.

Run `python3 -m unittest tests.test_notes` for note editing and the native PDF label tests. The check expects ordinary horizontal text with a nearby two-thirds-size mark, up to two different symbols per sequence, and unsplit footnotes in the lower half of the page. For dense notes, custom typography, multiple columns or unusual numbering, inspect the actual page and the Footnotes inspector.

Run `python3 -m unittest tests.test_adjustment` for donor validation, repeated thumbnail ownership, adjustment resets, invalid parameter sets and catalog rejection. See [the incident analysis](REPORT.md#recovered-image-catalog-failure). Never reproduce an application crash by opening a failing fixture. For Moonlight the new owner must match the same image, the existing thumbnail bytes and all prior owners. Both reset PDFs change only the third image area relative to the baseline.

Run `python3 -m unittest tests.test_paths` for open stroke bounds, anchor nodes, presets and invalid paths. The Passage proof samples both dots, the hollow center, the background and nine points calculated along the cubic. Its independent Pages edit moves the marker 12 points right. Outside the declared movement rectangle all pixels must remain identical. StarRoute tests a new curve and two stars. Pattern and MorningPattern sample the repeated stamp and the two different pictures. Recheck the full prints visually.

For reordered or copied layouts provide `reference_pages` with the source page number for each output page. [Shuffle](examples/Shuffle.patch.json) applied to Notebook must match pages 3, 2 and 1 in that order. For a retargeted bookmark require both identical pixels and a changed `destinations` list. [PondWalk](examples/PondWalk.proof.json) tests exactly that. Always inspect the PDF page count. The Pages accessibility tree can list only the visible pages.

Run `python3 -m unittest tests.test_contents` for eight live contents checks. Pages regenerated both 2052 entry IDs and both 2010 page field IDs while saving the heading change in IndexUpdate. The native comparison accepts a reassignment only with the same payloads, offsets, order, object types, parents and sole owners. A wrong destination fails even when every page contains all the expected words.

Run `python3 -m research.character_checks` for eleven native character-attribute comparisons. `python3 -m unittest tests.test_character` checks exact mixed-run rewrites, anonymous and named styles, shifts of following field, note and paragraph ranges, protected ranges, Unicode clusters and outline fallback data. The [style fixture audit](evidence/checks/style-count-comparison.json) covers ten earlier direct archives with a corrected property count or outline descriptor. Original files and renders remain in `scratch/style-v2/before`. Each corrected archive now has a new Pages export. See the [fresh render audit](evidence/checks/fresh-proofs.json).

Run `python3 -m research.language_checks` to replay ten language, direction and initial-letter changes against controls 77–80 and 91–94. Local style IDs may differ only after checking complete payloads, parent, descriptor and bijection of affected ranges. `python3 -m unittest tests.test_language` also checks phonetic reading identity, adjacent ranges, shifts by a surrogate pair and refusal to split combining or joined characters.

Run `python3 -m unittest tests.test_table_bands` for comparisons with controls 572–587, multiple grids, role changes, negative preconditions and the 32-cell partition boundary. The split-table proof checks every cell, including blanks and repeated headings, with consecutive segments ending on the last row. In the 27-row example the first page has 18 rows. The second page has nine source rows plus two headers when repetition is enabled. PDFKit can report the same glyph twice where the header rows meet header columns. The checker counts and collapses only coincident header glyphs within one millionth of a point in this configuration. Look for double printing and clipped labels in the render too. Accessibility may expose off-page header labels even with repetition disabled.

Run `python3 -m research.table_checks` for fifteen merge structure checks across three saved ranges and two projected comparisons against the opposite native state. Run `python3 -m unittest tests.test_table_edit` for sizes, caption geometry, stable sorting, axis identities, header dependencies, row and column insertion and removal, scalar replacement, unmerge, stale input and refusal cases. The main replay compares the stored total with the count of all calculation nodes in each native control with a table. See [the historical fixture comparison](evidence/checks/table-counter-comparison.json) for twenty direct archives that changed only in the engine total. The previous files and PDFs remain in `scratch/engine-v2/before`. Run `python3 -m research.reproof` to compare the 30 synthetic working copies, saved archives and new exports with both sets of historical renders. The [fresh render audit](evidence/checks/fresh-proofs.json) verifies all 43 exported pages across the 20 tables and 10 text-style files. It compares text, glyph boxes, font runs, links and 2× pixels on every page. Pages rewrote 28 working files on open. All 30 matched the direct archives in the modeled comparison. The check records any native normalization and never treats an autosave as an intentional edit.

Run `python3 -m research.navigation_checks` for 17 native control comparisons. Eight compare both directions for 18–19, 19–20, 20–21 and 148–149. A different page marker ID is accepted only when the exclusive owner, exact field offset and full record apart from the ID match. Controls 21–22 and 28–29 exercise break operations in each direction. Compare 82 → 81 after unlinking and 157 → 156 after removing a blank page. In the other direction 81 → 82 compares body runs except the freshly created jump ID. From 158, two different operations reproduce 159’s placement, template, section settings, text and prompt structure with independent story IDs. This narrower projection does not require equality of the native edit history or cloned IDs.

Run `python3 -m research.expression_checks` for the formula controls. These verify full programs, use counts, references, dependency maps and recalculated results. Compare the Cascade control and both edited outputs with the separate native inputs from 532 and 533. Controls 570 and 571 use Pages Autofill Down and share a single formula program across four rows. Two endpoint-anchor controls are explicit exclusions. Compare decimals before display formatting.

Use `python3 -m research.grid_style_checks` for 46 adjacent native inspector operations and `python3 -m research.highlight_checks` for six predicate controls. Verify Tint, Gradient and Pond against the other branch of each edit. Pond changes the font size of the larger count in C5, with the count in C3 moving over its threshold. The three allowed PDF regions are C3, C5 and the total in C8. The named parent style must retain identical bytes where the native application removes duplicate settings.

Run `python3 -m research.number_checks` for 70 native data-format replays. Controls 383–457 distinguish a display change from an actual type conversion. Measures, Calendar, Radians and Retained test 20 cells per file and include three independent Pages PDF references. Radians starts from new cells. Retained starts from a currency-bearing file and must match the recorded inactive settings too. Bench checks 49 cells per version, both formulas and a scoped three-region difference. Numeric format estimates assume US English. Confirm currency marks, color, dates, duration and clipping on each page. If a teal or red sign is semantically important, include a PDF font-color assertion.

Run `python3 -m research.list_checks` for 37 independent list transactions. Controls 337–382 isolate preset changes, each number format, sizing, indents, color, tiering, paragraph depth, restarts and a custom rename. The full verifier also compares the resolved settings, source text, marker image hashes and PDF rasters of Compass, Stars and Tiers against three native documents. Creek adds a guarded two-paragraph change with a region test. Markers verifies 15 numeric styles, explicit resets, the eight active presets and nine levels. The black ring is checked by luminance. Image bullets may be represented as attachment characters in PDF text.

The proof checks linked frames even if `frames` is off. Every linked story is read once. Glyphs are assigned to the box containing their centers, then joined in the thread's real order. The result reports `compact_start` and `compact_length` after removal of whitespace and Unicode compatibility normalization. These are visual checks, not source UTF-16 offsets. Overlaps, reordered PDF glyphs, generated list labels or complex typography can require separate inspection. Check the raster too. WindowJournal starts with four nonempty frames. Its longer sentence moves a two-line ending across a page break. The native and direct branches must match on both pages.

### Negative controls

```sh
python3 -m pages_lab proof evidence/diagnostics/Overflow.pages evidence/diagnostics/Overflow.pdf
```

This must fail. The native textbox retains eight modeled words that are missing from its export. Enlarge the frame or change the design on a new copy, then export again. The unmodified negative control is a regression fixture.

```sh
python3 -m pages_lab proof evidence/diagnostics/ThreadOverflow.pages evidence/diagnostics/ThreadOverflow.pdf
```

This second check must fail for 135 missing nonspace characters across a two-box thread. The archive contains the full text even when the PDF omits its ending.

## Repeat a live acceptance test

1. Select an example, stage two independent work directories and keep the original closed. Recreate the direct result in one branch. Use the real Pages interface on the other. Confirm the exact URLs and the existing markers. Stop on a repair, conversion, password or missing-resource prompt.
2. Apply the matching native change from the patch. Verify that the object remains editable using the relevant inspector. For a formula, change an input and observe a dependent result. For a chart, use Edit Chart Data. For an equation, reopen its source. For a mask, confirm its separate shape and unmodified source image.
3. Save the native copy. Close only that verified window and reopen the saved URL. Recheck the edited values and one unrelated control. Export a local Best-quality PDF from each branch with identical settings. Check for any warning before closing.
4. Use `inventory`, `audit`, `compare` and `proof` as applicable. Check every page visually. Recheck the original with `snapshot ORIGINAL.pages STAGE --verify`. Record the app build, changes, any unexpected deltas, final evidence and remaining limitations.

The private corpus is opt-in and separate from the default tests. `python3 -m research.corpus verify` touches authorized original paths to recompute their fingerprints. `python3 -m research.private_checks NEW-LOCAL-LABEL` repeats copy-only reversible changes on the five existing captures and rechecks originals. Use these only within the same explicitly granted local authorization. Never put original names, extracted text, screenshots or working copies in a distributable test report.


## Native export and template controls

Run `python3 -m research.export_checks` to check the supplemental files recorded in [checks.json](evidence/exports/checks.json). The files are synthetic local controls. Source names, plans, output hashes, expected omissions and reported conversion notes are stored separately from the checker. Count body words both with original formatting boundaries and with superscripts and subscripts separated. Keep the two diagnostics and use the lower total of missing words across those complete views. Marker checks always use the original sequence. A passing expected omission still appears in `review`. Inspect every such notice.

[Garden](examples/Garden.pages) was exported from Pages with three different EPUB settings. The reflowable edition with first-page cover omitted 85 of 516 body words from the reading text. Its first spine document contains only an image. Without a cover, all 516 words were present. The application converted notes to endnotes and removed running matter and multiple columns. The fixed-layout sample retained all body words and running matter. The fixed layout of [Atlas](examples/Atlas.pages) used two-page spreads. The font checkbox was selected in these trials but the manifest contained no embedded fonts. The tests inspect documents and local anchors without running scripts or retrieving external content.

Other supplemental controls include DOCX, RTF, RTFD, plain text and legacy XML. Pages changed Word titles and captions to text boxes and removed captions from inline legacy tables. For the three full-size Letter JPEGs, the replay normalizes the Display P3 profile to sRGB and compares with PDFKit at 2×. The A4 PNG range covered pages two and three. The PNGs used floor dimensions of 1190 by 1683 pixels, while PDFKit rounded up to 1191 by 1684. The range replay compares both full-size and reduced images, allowing only a one-pixel rounding discrepancy in the size and bounding the color error. These checks do not establish visual compatibility with other readers.

A saved [custom template](evidence/exports/Work.template) and the resulting [new document](evidence/exports/Instance.pages) have distinct identities and the same projected content as the original. The new document matches all three original PDF pages exactly. The separate [reduced copy](evidence/exports/Reduced.pages) has an image resampled from 1200 × 720 to 937 × 562 and a new 256 × 154 thumbnail. All changes in the rendering are inside the image area. The protected source had the same hash before and after the trials.

Run `python3 -m research.container_checks` for the single-file recompression, expanded folder and nested `Index.zip` layouts. The direct step compares all records before a native open. Pages saved all three as ordinary single files. The modeled content still matched and all nine rendered pages were identical. For the standalone table-appearance experiments run `python3 -m research.table_style_checks` and `python3 -m unittest tests.test_table_style`. All 23 changes match the corresponding native model fields, style bytes and strong reference ordering.

## Body frames in mode conversions

Use `python3 -m research.mode_checks` and `python3 -m unittest tests.test_modes`. Compare the output with the corresponding page-for-page PDF. The six direct files plus two native controls account for fourteen exactly matching renderings. Check `Document Body`, the direction offered by the File menu and the number of accessible text entry areas described as Body. All three must agree. An empty layout should have zero. The controlled flow cases have one per page.

For a saved cache, also compare the entire 10131 payload with the native counterpart. The [NoBody](evidence/modes/NoBody.pages) and [RestoreBody](evidence/modes/RestoreBody.pages) checks exercise both directions from previously saved two-page documents. NoBodyLetter checks one page. The uncorrected test retained two body frames after disabling the option. It is excluded from the examples. The stale-view negative test is required even if the rendered proof succeeds.

## Chart comparisons

Run the chart regression from the project root. The commands use only local control files and native PDFs.

```sh
python3 -m unittest tests.test_charts tests.test_chart_format tests.test_chart_axes tests.test_chart_wedges tests.test_chart_scene
python3 -m research.chart_format_checks
python3 -c 'from research.chart_format_checks import depth_checks; print(depth_checks())'
```

The [comparison series](research/chart_format_checks.py) covers 79 column, 31 donut, 36 line, 75 pie, 26 three-dimensional column and 56 radar changes. Each step uses the actual prior save. Replay the change, align new IDs by role and compare the complete active chart, local style and settings records, strong references and data UUIDs against the independent Pages save. Three depth readings are separate because the app also adjusts the frame. Test both toggling a feature and changing its settings while visible. Hidden options may survive. [ScenePlot](evidence/roundtrips/ScenePlot.patch.json) has a cylindrical plot, lighting, shadow, labels, spacing and axis changes. Compare the chart grid in Pages before trusting a flat PDF view.

The full regression independently recomputes the least-squares slope, intercept and R² in GrowthTrend. It locates ten hollow log-axis markers by the source data and samples the pixels for three statistical reference lines before and after editing the source data. Dark lines overlapping the diagnostic value labels can be identical on two exports. These intentionally dense controls are unsuitable for presentation. Use a visually reviewed example such as [Canopy](examples/Canopy.pdf), [HerbVisits](examples/HerbVisits.pdf), [Volumes](examples/Volumes.pdf) or [Rings](examples/Rings.pdf) as a starting point.

### Text clearance

When two labels could collide, include both as complete `markers` with any required page and occurrence. Add one or more `clearance` groups to the proof plan. Each group references distinct one-based marker numbers on a single page. The following example requires at least three points of separation between two label rectangles.

```json
{
  "markers": [{"text":"Mint","page":1},{"text":"Morning","page":1}],
  "clearance": [{"markers":[1,2],"minimum":3}]
}
```

For each pair, measure the shortest gap between the PDFKit bounds in page points. The check rejects intersecting rectangles even when the minimum is zero. A group of eleven markers checks 55 pairs. The nearest pair in Canopy is separated by 8.69 pt. The original [LabelCollision](evidence/diagnostics/LabelCollision.pdf) passes a presence check and fails clearance on that same pair. The rule only covers the specified text. Use separate checks for plots, rules, symbols, rotated text, vertically stacked lines or images. Inspect the final raster at reading size, including the margins.


## Independent copies and custom cell formats

`python3 -m research.duplicate_checks` verifies controls 919–924 at both 1× and 2×. Each Pages duplicate has a separate chart settings record or table model. Hiding only the copied legend reassigns its settings ID. Showing the copied title preserves its table model. Removing only the duplicate restored the original object, anchors and full modeled state. Both one-page exports matched the original pixels at both scales. This covers one 2D line chart and one literal inline table. Tables with dependent calculations and charts in anchored text need separate validation.

Run `python3 -m unittest tests.test_custom_formats tests.test_cell_formats` and `python3 -m research.custom_checks`. The latter checks eleven transaction matches against 925–936. Control 928 is a separate native-only header test. Verify the actual displayed cells and native exports with the commands below.

```sh
python3 -c 'from research.custom_checks import pairs
for scale in (1, 2):
    print(scale, list(pairs(scale)))'
python3 -m pages_lab cells examples/Estuary.pages
python3 -m pages_lab compare examples/Estuary.pages evidence/roundtrips/Estuary.direct.pages --patch evidence/roundtrips/Estuary.patch.json
python3 -m pages_lab proof examples/Estuary.pages examples/Estuary.pdf --expect examples/Estuary.proof.json --scale 2
```

Vernal matches 930, Lengths matches 927, ClearUnits matches 934, and PlainVisit matches 936. The comparison uses the actual Pages exports archived beside those controls. Each direct and native pair rendered identically at both scales. The separate Estuary example showed the old name Height in the Pages inspector. The native rename was made from D7, saved, closed, reopened and checked on D8. The direct and native copies reported Gauge height, preserved the two other definitions and produced the same pixels as the original. An unchanged appearance alone would miss a failed rename. The two-table use check, stale users and unmodeled records have offline tests. Helper tests use simulated controls. Recheck live results when the app or UI language changes.


### Standalone strokes

Run `python3 -m research.stroke_checks` for the 24 independent changes and `python3 -m unittest tests.test_strokes tests.test_paths` for path edits, retained tips, selection of one shared line, malformed tips and edge clearance. Controls 937–960 start with [Relief](research/inputs/Relief.json). [Waymarks](examples/Waymarks.pdf) checks ten labeled endpoint shapes, ten stroke patterns, a cubic and a stepped path. Check arrow direction, texture, empty interiors and edge clipping. The [PenLine edit](evidence/roundtrips/PenLine.patch.json) and the final native control both reopened with the 8 pt Pen, a filled circle and a filled arrow. Pages exported matching pixels at 1× and 2×. The proof includes separate start, middle and end regions.

### Connection lines

Run `python3 -m research.connection_checks`, `python3 -m unittest tests.test_connections` and `node native/test_lines.js`. The main regression also compares straight, curved, corner and edited routes to the captured Pages PDFs. Proofs use both the full image and ink counts. Inspect the point of attachment on each shape. The [LifeCycle test](examples/LifeCycle.proof.json) checks 4 live links on reopening, the exact movement of the second stage, two changed line regions and absence of any change at the return and final routes.

An `ink` rule can use `minimum`, `maximum` or both, in square points. With `"metric":"swatch"` supply `color` as RGB hex and optional `tolerance` (default 8 per channel). The initial reversed bend put 338 square points of the return stroke in the caption band at 1×. The corrected document has zero at both scales. A color check can miss blended or antialiased edges, so inspect the whole exported page.

## Page ownership and repeat checks

Run `python3 -m unittest tests.test_diagnose tests.test_section_art tests.test_sheets`. Controls 21–22 and 28–29 expose two kinds of hard break and their exact offsets. Controls 156–158 show an inserted blank layout page followed by a populated instance. The in-memory blank-page test accepts the 24-record empty sheet and rejects the populated sheet. The saved reverse removal agrees with control 156. Additional checks cover group and thread ownership, inherited running slots, section frames, hidden review text and physical page counts. The no-text PDF negative control contains both a uniform page and an image with a visible colored mark.

For repeated section text, enable `section_frames` in a proof plan. Check both pages in the first section, then change the section and inspect a new heading and color. Reach each expected page from the physical section map. A frame with a missing letter or a correct letter outside the frame must fail. Use a separate region or pixel check on graphics. A move should leave every unaffected page unchanged.

For calculations, `python3 -m research.expression_checks` includes the two directions of 556 ↔ 557. Each computes the same total while storing distinct programs and anchors. A mutation of one interval that double-counts an endpoint is an explicit negative test in `tests.test_expressions`.

