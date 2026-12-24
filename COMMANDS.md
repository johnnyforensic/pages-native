# Public beta command reference

The following original lab guide describes both included and privately archived examples; not every case is bundled. Start with the public README and use the local template setup.

# Native Pages on this Mac

**[Private v1 checkpoint](V1.md)** · [Proven scope and remaining work](V1.md#experimental-or-unresolved) · [Native test evidence](REPORT.md)

Read a native Apple Pages file, create a new editable document or edit a copy. The engine writes the actual IWA object graph in a Pages ZIP. Text remains text, tables contain cells, charts have a data editor, and drawings remain separate objects. Apple Pages provides layout, certain editing functions and final export. No Office converter, app login, online storage or remote service is part of the engine.

The installed **pages-native** skill points to this directory. This directory contains the only implementation. Keep the lab and installed skill together on this Mac. The Pages reader, writer and tests run independently of Keynote.

## Start here

- [Authoring and editing](AUTHORING.md) covers the JSON language, examples, exact operation names, limits and units.
- [Native actions](NATIVE.md) explains staging, safe use of Pages, the computer-use helpers, editability tests and exports.
- [Search the feature guide](FEATURES.html) offline or read the [feature matrix](FEATURES.md). Both views give a separate test result for each operation and a route for unsupported cases.
- [Verification](VERIFY.md) contains the checks, expected results and ways to reproduce them.
- [Test report](REPORT.md) separates observed results from open questions.
- [Format notes](FORMAT.md) records what the binary structures mean, where the inference ends and why a write may be refused.

Run from `$HOME/Pages Format Lab` using the local Python 3. The test Mac has Python 3.14 with Pillow, macOS, Apple Pages 16.0 and the Swift command-line tools. Pillow is needed for pictures and raster checks. Native PDF verification uses the system PDFKit and CoreGraphics frameworks through `xcrun swift`. Direct video and sound operations use local AVFoundation for track checks and poster generation. Node is used only for optional helper tests. The core CLI never opens another app.

```sh
umask 077
cd "$HOME/Pages Format Lab"
python3 -m pages_lab doctor
python3 -m pages_lab capabilities "image mask"
python3 -m pages_lab capabilities --phase edit --verification matched
python3 -m pages_lab capabilities G197 --phase create --gaps
python3 -m pages_lab --help
work="$(mktemp -d "$HOME/Pages-Practice.XXXXXXXX")"
printf '%s\n' "$work"
```

Keep that private work directory for these examples. Output names must be unused. Every path ending in `.pages` below is a genuine native file or a byte-for-byte capture. Never open a baseline or original for a native test. Pages may autosave, regenerate previews or change window records even if you did not request a save.

## Read

```sh
python3 -m pages_lab stage examples/Garden.pages "$work/inspect"
base="$work/inspect/source.pages"
python3 -m pages_lab summary "$base"
python3 -m pages_lab check "$base"
python3 -m pages_lab diagnose "$base" -o "$work/layout.json"
python3 -m pages_lab outline "$base" --ids --running -o "$work/outline.txt"
python3 -m pages_lab read "$base" --hash-media -o "$work/content.json"
python3 -m pages_lab cells "$base" -o "$work/cells.json"
python3 -m pages_lab lists "$base" -o "$work/lists.json"
python3 -m pages_lab equations "$base" -o "$work/equations.json"
python3 -m pages_lab recipients "$base" -o "$work/recipients.json"
python3 -m pages_lab running "$base" -o "$work/running.json"
python3 -m pages_lab styles "$base" -o "$work/styles.json"
python3 -m pages_lab assets "$base" -o "$work/assets.json"
python3 -m pages_lab inventory "$base" -o "$work/records.json"
python3 -m pages_lab snapshot examples/Garden.pages "$work/inspect" --verify
```

For a byte capture without the second, app-facing copy, use `snapshot ORIGINAL.pages NEW_FOLDER`. For document reads, `outline` gives the current text by default. `--reading original` excludes pending insertions. `--reading raw` exposes stored text. `--review` includes comments and tracked ranges. Private text, comments, URLs, asset names, and native author data can occur in detailed output. Keep all output local. The inventory contains member-name hashes, content hashes, IDs and references, without story text. Never follow a hyperlink or resource locator just because it occurs in a document.

To inspect local bytes use `assets INPUT.pages --extract NEW_FOLDER --id 24` after checking the actual catalog ID. Repeat `--id` or use `--all` when requested. The output uses generated names. The extractor never opens the resources. Unsupported extensions receive a `.bin` suffix.

For discussions and revisions, compare the current and original projections and inspect the exact thread or tracked range before touching a copy. Follow [Review in Pages](NATIVE.md#review-in-pages) and run `review-check` for a supported native decision. Keep review material local. For galleries, `outline` lists active captions and slide descriptions. `read` includes retained hidden captions and their IDs as well.

[Page and object diagnostics](AUTHORING.md#diagnose-a-page-or-drawing) trace hard breaks, text styles, drawing locks, section artwork, running fields and template owners. With a full PDF, the command also checks which sheets have visible marks despite yielding no text.

[Recipient fields](AUTHORING.md#recipient-fields-and-private-batches) covers local merge templates, repeated fields, individual records and verified JSON or CSV batches. All generated copies stay local.

[Editable equations](EQUATIONS.md) covers LaTeX and MathML, binding a Pages rendering to a body run or fixed object, replacing a placeholder and checking the original markup, geometry and resource identity.

[Chart authoring](CHARTS.md) covers the editable grid, plot geometry, chart styles, label placement, live trendlines, 3D scenes, pie wedges and radar charts. [Canopy](examples/Canopy.pages) includes a [proof plan](examples/Canopy.proof.json) that checks 55 pairs of labels.

[LifeCycle](examples/LifeCycle.pages) demonstrates [live connection lines](AUTHORING.md#connection-lines). Move one stage and watch its neighbors. The [direct](evidence/roundtrips/LifeCycle.direct.pdf) and [native](evidence/roundtrips/LifeCycle.native.pdf) versions of the same edit match.

[Waymarks](examples/Waymarks.pages) shows ten [line ends and stroke styles](AUTHORING.md#paths-strokes-and-picture-fills), including an editable curve and a stepped path. Compare the [Pen stroke patch](evidence/roundtrips/PenLine.patch.json) with the [inspector edit](evidence/roundtrips/PenLine.native.pdf).

[Pond](examples/Pond.pages) combines individually styled cells, a [live rule](examples/Signal.json) and a sum. Its [two-step patch](evidence/roundtrips/Pond.patch.json) changes an input and one font size. Compare the [native result](evidence/roundtrips/Pond.native.pdf) with the [direct result](evidence/roundtrips/Pond.direct.pdf).

[Bench](examples/Bench.pages) combines [editable table data](AUTHORING.md#cell-values-and-display-formats) with dates, elapsed time, currency, percentages, two live formulas and a [patch](evidence/roundtrips/Bench.patch.json). The `cells` command shows the raw data, active display format, retained settings and a display estimate by address.

[Creek](examples/Creek.pages) demonstrates [numbering, picture bullets and native styles](AUTHORING.md#lists). See [the matching PDF](examples/Creek.pdf) and [the guarded list edit](evidence/roundtrips/Creek.patch.json). Use `"style_menu":true` to offer new paragraph and character definitions in the Pages menus.

For linked boxes inspect `read` → `threads`. Edit each shared story once. [WindowJournal](examples/WindowJournal.pages) shows two sheets with four linked frames. [Shore](examples/Shore.pages) shows unequal columns, decimal alignment and paragraph rules. [Legend](examples/Legend.pages) demonstrates an update to a named style. Make working copies before viewing any example.

## Create and verify a new document

```sh
python3 -m pages_lab create examples/Afterlight.json "$work/Study.pages" --asset dawn=examples/Dawn.png
python3 -m pages_lab check "$work/Study.pages" --spec examples/Afterlight.json --asset dawn=examples/Dawn.png
python3 -m pages_lab stage "$work/Study.pages" "$work/proof"
```

Open only `$work/proof/Work.pages` in Apple Pages. Follow [the native procedure](NATIVE.md). Confirm the editable picture, title, caption, three gradients and reflected vector. Export the work copy locally as `$work/proof/Work.pdf`, close it and run the checks.

```sh
python3 -m pages_lab audit "$work/Study.pages" "$work/proof" -o "$work/audit.json"
python3 -m pages_lab proof "$work/Study.pages" "$work/proof/Work.pdf" \
  --expect examples/Afterlight.proof.json --reference examples/Afterlight.pdf \
  --render "$work/rasters" --scale 2 -o "$work/visual.json"
```

For accessible exports, also run `python3 -m pages_lab tags "$work/Study.pages" "$work/proof/Work.pdf" --order` and read [the tag checks and limits](VERIFY.md#check-the-pdf-structure-separately).

Inspect every page. A nonzero audit needs review even if the rendering matches. Native save can add a thumbnail or a layout cache. For an entirely offline proof rehearsal use the bundled `examples/Afterlight.pages` and `examples/Afterlight.pdf` pair.

## Edit

The prepared Garden patch uses the exact bytes of the bundled example. A freshly generated document has a different identity. Obtain its own digest using `summary` and derive its own patch.

```sh
python3 -m pages_lab edit "$base" examples/Edition.patch.json "$work/Edition.pages" --asset dawn=examples/Dawn.png
python3 -m pages_lab compare "$base" "$work/Edition.pages" --patch examples/Edition.patch.json --asset dawn=examples/Dawn.png
python3 -m pages_lab inventory "$base" --against "$work/Edition.pages" -o "$work/edit-delta.json"
python3 -m pages_lab stage "$work/Edition.pages" "$work/edition-proof"
python3 -m pages_lab snapshot examples/Garden.pages "$work/inspect" --verify
```

A new ZIP gets an independent document identity and no stale previews. Direct edits verify unchanged records. Untouched compressed streams are copied as-is. Use `repack BASE.pages NEW.pages` only for a codec experiment. It deliberately re-encodes streams while retaining the logical archive and identity. It is unsuitable as a separately identified edited deliverable.

## Decide what to deliver

For each requested feature check the matrix, source structure, native inspector and final proof. An exact byte capture is the recovery point. A new derivative can preserve unmodified opaque records while the meaning of their contents remains unknown. Live changes to such features need Pages on a copy. If a feature depends on another device, subscription, external account or interactive choice, describe that boundary. Do not flatten or discard it. Deliver the verified new Pages file plus only the other outputs requested.

## Maintenance

Keep `private/` and `scratch/` out of distribution and version control. The former contains authorized local captures. No example, required test or skill lookup depends on them. The latter holds disposable synthetic experiments. `research/controls/` contains synthetic controls and local native authoring seeds. Preserve them privately on this Mac. The project does not need a repository, publisher or installer service. The checked CLI returns 0 on success, 1 on a negative comparison or audit, and 2 on invalid inputs. Always read warnings even on a structurally valid package.

