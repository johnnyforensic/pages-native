# Editable equations in Pages

The live expression and its rendered PDF belong together. A native equation can be reopened in the equation editor. A picture of a formula cannot. For new mathematical content or a change of typeface, size or color, let Pages typeset it first. Use the resulting private `.pages` copy as a source for the bounded direct operations below.

## Inspect

Run the commands from the lab directory. The examples use synthetic local documents.

```sh
umask 077
work=$(mktemp -d "$HOME/Pages Format Lab/scratch/math.XXXXXX")
garden=research/controls/977-math-annual-circumference.pages
teal=research/controls/973-math-teal.pages
python3 -m pages_lab equations "$garden" -o "$work/math.json"
python3 -m pages_lab equations "$teal" -o "$work/floating.json"
```

Each result gives the document fingerprint, equation object ID, source, original markup, syntax, font, point size, color, baseline, box, owner, text offsets and rendering SHA-256. The document fingerprint guards a patch. The rendering fingerprint guards the particular visual. `reusable` checks the supported native encoding, resource bytes and geometry. It cannot prove what untrusted markup means or that a third party paired it with the right PDF. Bind only a source you trust and have checked in Pages. Keep source and inspection output private.

## Create

Use `--asset name=path` to authorize reading a local native file. Each equation identifies one source object and its exact markup. The PDF, glyph properties and baseline travel with that selection. Parent references, styles and resource IDs are bound to the destination.

```sh
python3 -m pages_lab create research/inputs/CircleLayout.json "$work/Circle.pages" --asset teal="$teal"
python3 -m pages_lab check "$work/Circle.pages" --spec research/inputs/CircleLayout.json --asset teal="$teal"
python3 -m pages_lab create research/inputs/MovingDisk.json "$work/Geometry.pages" --asset garden="$garden"
python3 -m pages_lab check "$work/Geometry.pages" --spec research/inputs/MovingDisk.json --asset garden="$garden"
```

| Placement | JSON fragment |
|---|---|
| Inline in a body paragraph’s `runs` | `{"equation":{"asset":"garden","object":1732700,"source":"A=\\pi r^2"}}` |
| Anchored to a character in `runs` | `{"equation":{"asset":"garden","object":1732700,"source":"A=\\pi r^2","offset":[0,0],"wrap":{"mode":"above-below"}}}` |
| Fixed in `objects` | `{"kind":"equation","asset":"teal","object":1732708,"source":"A=\\pi r^2","position":[180,150],"page":1}` |

The fixed position is the upper left in points. Keep the measured natural size. Use a new Pages rendering to resize. `offset` is relative to a text anchor. The cached origin is not the final position of an anchored expression. Check its actual placement in an exported PDF.

## Edit a copy

```sh
src=research/inputs/Geometry.pages
patch=research/inputs/GeometryArea.patch.json
python3 -m pages_lab edit "$src" "$patch" "$work/Area.pages" --asset garden="$garden"
python3 -m pages_lab compare "$src" "$work/Area.pages" --patch "$patch" --asset garden="$garden"
src=research/controls/974-math-move.pages
patch=research/inputs/ChangeCircumference.patch.json
rim=research/controls/975-math-update.pages
python3 -m pages_lab edit "$src" "$patch" "$work/Rim.pages" --asset expression="$rim"
python3 -m pages_lab compare "$src" "$work/Rim.pages" --patch "$patch" --asset expression="$rim"
python3 -m pages_lab compare "$work/Rim.pages" "$rim" --native
```

- [Insert an equation](research/inputs/GeometryArea.patch.json) with `insert_equation`. Supply `storage:"body"`, exact `old` placeholder, optional zero-based UTF-16 `at` and `to` with the three binding fields. Choose plain text in a single run. The editor adds an equation environment if needed and shifts following ranges. A linked, marked or ambiguous selection is refused.
- [Replace a rendering](research/inputs/ChangeCircumference.patch.json) with `equation`. Give the target `object` and guard `from` with its source and PDF `sha256`. Supply `to` with `asset`, source `object` and `source`. A shared original PDF stays with the other owners. An unshared, fully identified original rendering is removed from the derivative. Both operations require `source_sha256` and their own patch.
- Position a fixed object with `move`. Use `wrap` for a floating expression in a flowing document. Use `placement` to change an attachment between inline and anchored wrapping without moving the text marker. If conversion to inline must change the glyph style too, supply `inline:true` to `equation` with a matching typeset source. `attach` and `detach` have additional text and page restrictions in [Authoring](AUTHORING.md#editing-an-existing-document). For an equation just before a paragraph break the `before` guard may begin with `\n`.

## Create a new rendering in Pages

1. Follow [guarded computer use](NATIVE.md#guarded-computer-use) to open only a staged `Work.pages`. For an inline equation, put a unique placeholder in an ordinary paragraph with the intended font, size and color. For a floating equation, open a layout page, end text editing and deselect other objects.
2. The [equation helper](native/equations.js) uses the same verified Pages handle and `pagesWork` instance. Declare `const q=pagesEquations(app,w)`. For body content use `await w.body("A formula goes here")`. Check the exact selection. In a subsequent call use `await q.prepare({slot:"A formula goes here"})`. For a layout page use `await q.prepare({layoutMarker:"A circular bed"})`. Review the menu before `await q.open()`.
3. When the blank editor is focused, run `await q.type("A=\\pi r^2")`. Inspect the actual preview and accessible wording. If they match the desired content, commit in a later invocation with `await q.commit("A=\\pi r^2","A = π r squared")`. Use the wording observed on this Mac. A disabled Insert or Update, focus change or mismatched preview stops the helper. Cancel an unchanged or pending sheet with `await q.cancel()`. If the helper loses its place, inspect the live sheet directly.
4. For a selected floating expression, `await q.inspect("A = π r squared","A=\\pi r^2")` double-clicks the selected equation, verifies the editor’s current input and leaves it open. Use `q.cancel()` after inspection or repeat the separate type, review and commit steps to update it. If an inline expression lacks an accessible button, inspect the current app screenshot and double-click the visible expression. Check the exact editor source before acting. Some accessibility views use a single U+FFFC character for a mathematical attachment.
5. Confirm the visible object or body attachment, save explicitly, close, reopen and inspect again. Verify both equation source and accessible reading. Export a fresh native PDF and check glyphs, size, color, baseline, neighboring lines and pagination. Audit all other changes to the copy. Keep the closed source and verified working copy separate.

## Known behavior and evidence

Pages 16 controls 971–975 isolated first insertion, a change from 11 to 32 points, a change to teal, a horizontal move and a LaTeX update. Controls 976–977 inserted a LaTeX area expression and a MathML circumference into two paragraphs. The native editor reopened with the updated floating source.

Controls 978–984 show why a placement check needs a text offset. The first inline to anchored conversion retained object 1732700, the original attachment and UTF-16 offset 38. Adjusting X in Arrange recreated the anchor one unit earlier, at 37. That put it in a different paragraph. Returning it to inline there yielded Avenir Next at 13 points in place of Georgia at 22. The explicit direct placement operation preserves the chosen marker. Do not assume a native drag or nudge preserves it.

[Replay checks](research/equation_checks.py) test complete projected content and exact equation payloads after mapping local identities. A native render is an input to the rendering-change checks. They validate transfer and preservation. Pages remains the typesetter. [Python tests](tests/test_equations.py) cover mismatched sources, invalid dimensions, sharing, shifts and wrong selections. [Mock UI checks](native/test_equations.js) cover menu, editor and preview guards. They do not exercise the Mac.

Multiline source editing through the helper, mathematical input inside linked text boxes and arbitrary preexisting equation variants need an individual native check. There is no direct LaTeX engine, generic PDF substitution or silent fallback to an image.
