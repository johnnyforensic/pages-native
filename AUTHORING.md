# Authoring and editing

For caption, style-name, and pagination guidance, see [practical beta notes](BETA-NOTES.md). These writer boundaries should not be bypassed.

Use UTF-8 JSON with unique keys. The writer rejects unexpected options. Measurements are points (72 per inch), colors are `#RRGGBB`, coordinates start at the top left, and boxes are `[left, top, width, height]`. Positions inside text are zero-based UTF-16 code units. Document pages, grid rows and grid columns are one-based. Refer to [README](README.md) for the command sequence and [NATIVE](NATIVE.md) for the proof and app route.

## Start from a working plan

```json
{
  "paper": "A4",
  "margins": {"left": 60, "right": 60},
  "styles": {
    "Opening": {"base": "Heading", "font": "Georgia", "size": 24, "color": "#17493A"}
  },
  "character_styles": {"Finding": {"bold": true, "color": "#17493A"}},
  "footer": {"right": "{page} of {pages}"},
  "sections": [{
    "blocks": [
      {"style": "Opening", "text": "Night survey"},
      {"runs": ["We recorded ", {"text": "three visits", "character_style": "Finding"}, "."]},
      {"list": "bullet", "text": "First visit at dusk"},
      {"list": "bullet", "text": "Two visits after dark"}
    ]
  }]
}
```

This is a complete input for `create PLAN.json NEW.pages`. For a fixed composition try `{"mode":"layout","sections":[{}],"objects":[{"kind":"textbox","box":[60,72,430,120],"style":"Title","text":"Field notes"}]}`. A page-layout sheet has no editable flowing body. Each ordinary text box has its own editable story. Link frames with a `thread` for continuous text.

### Example index

| Open the plan | What to look for | Additional arguments for create and check |
|---|---|---|
| [Garden](examples/Garden.json) | Word processing, two sections, custom styles, rich runs, note, objects and table | `--asset night=examples/Moth.png` |
| [Form](examples/Form.json) | Eight text prompts. [Record](examples/Record.patch.json) completes them. [Invitation](examples/Invitation.patch.json) fills Fields with synthetic values. | None |
| [Notebook](examples/Notebook.json), [Routes](examples/Routes.json) | Custom page templates, tagged text, facing sections, mirrored running content and page totals | `--asset night=examples/Moth.png --asset dawn=examples/Dawn.png` |
| [Atlas](examples/Atlas.json) | Landscape sheets, curves, type and pictures | `--asset night=examples/Moth.png --asset dawn=examples/Dawn.png` |
| [Essay](examples/Essay.json), [FieldCard](examples/FieldCard.json) | Multi-page flow and short fixed content | None |
| [TypeSpecimen](examples/TypeSpecimen.json), [Typography](examples/Typography.json) | Font faces and character effects | None |
| [Moon](examples/Moon.json) | Japanese text, phonetic guides and vertical layout | None |
| [Fields](examples/Fields.json), [Index](examples/Index.json), [IndexLevels](examples/IndexLevels.json) | Inline fields, bookmarks, heading levels and live contents | None |
| [Sections](examples/Sections.json), [Endnotes](examples/Endnotes.json), [Call](examples/Call.json) | Reference numbering, section and document endnotes, links and multiple paragraphs | None |
| [Footpath](examples/Footpath.json) | Pocket book with external and internal links. [PondWalk](examples/PondWalk.patch.json) retargets a link and [CustomWalk](examples/CustomWalk.patch.json) changes the paper. | None |
| [Curves](examples/Curves.json) | Straight segments, quadratic input, cubic and three independent node shapes. [Handles](examples/Handles.patch.json) changes one outline. | None |
| [Passage](examples/Passage.json) | Compound shape with a transparent center, solid curve and dashed polyline | None |
| [Moonlight](examples/Moonlight.json) | Identical original, two native adjustment sets, shared preview | `--asset night=examples/Moth.png --asset soft=research/controls/132-saturation.pages --asset tone=research/controls/134-image-adjustments.pages` |
| [Pattern](examples/Pattern.json) | Tinted tile, clipped circular image fill and stretched picture | `--asset night=examples/Moth.png --asset compass=examples/Compass.png` |
| [Coast](examples/Coast.json) | Six exact PostScript names and matched regions | None |
| [Bench](examples/Bench.json) | Typed dates, clock durations, percentages and currency. The [patch](evidence/roundtrips/Bench.patch.json) edits a date and recalculates a formula. | None |
| [Counts](examples/Counts.json), [Functions](examples/Functions.json) | Native cells and a row of aggregate formulas | None |
| [Creek](examples/Creek.json) | Reusable paragraph and character styles, tiered decimal lists, custom symbols and picture bullets. [Switch the last two bullets](evidence/roundtrips/Creek.patch.json) | `--asset marker=examples/Compass.png` |
| [Legend](examples/Legend.json) | Local typography, hanging indents, tab stops and one style change across multiple paragraphs | `--asset moth=examples/Moth.png` |
| [Shore](examples/Shore.json) | Unequal columns, text wrapping, decimal alignment, leaders, colored rules and four spacing modes | None |
| [WindowJournal](examples/WindowJournal.json) | Four linked text boxes over two sheets. The [sample patch](evidence/roundtrips/WindowJournal.patch.json) reflows text across the page break. | `--asset moth=examples/Moth.png --asset dawn=examples/Dawn.png` |
| [Cycle](examples/Cycle.json) | Three illustrated cards, each with an inner group and an editable label | None |
| [Sketch](evidence/diagnostics/Sketch.json), [Twilight](evidence/diagnostics/Twilight.json) | An anchored image and inline symbols, or a floating shape that follows the body | Sketch uses `--asset moth=examples/Moth.png` |
| [Stone](examples/Stone.json) | A 3D object with a separate USDZ, rendered view and outline | `--asset quartz=research/controls/214-model.pages` |
| [Gallery](examples/Gallery.json), [Slides](examples/Slides.json) | Gallery object or inline gallery, separate and shared captions | `--asset dusk=examples/Moth.png --asset dawn=examples/Dawn.png` and for Gallery add `--asset moon=examples/Luna.png` |
| [Motion](examples/Motion.json), [Moonrise](examples/Moonrise.json) | Two-track movie and separate chime, or silent inline movie | Motion uses `--asset motion=examples/Duet.mp4 --asset bell=examples/Gate.m4a`. Moonrise uses `--asset silent=examples/Lunation.mp4` |
| [ChartBook](examples/ChartBook.json) | One native chart per page, including interactive forms | None |
| [Math](examples/Math.json) | Equations with editable source and native rendering | `--asset math=research/controls/90-mathml.pages` |
| [Afterlight](examples/Afterlight.json), [Windows](examples/Windows.json) | Effects, parametric shapes and editable image masks | `--asset dawn=examples/Dawn.png` or `--asset night=examples/Moth.png` respectively |

## Document and flow

- `mode` defaults to `flow`. `paper` accepts `Letter` (612 × 792), `A4` (595.28 × 841.89), `A3`, `Tabloid`, `Trade Paperback`, `Postcard`, `Postcard ISO`, `Envelope 10`, `DL`, `Books iPad` or two custom edges in points, shortest first (144–2880). See `pages_lab/paper.py` for the exact installed template dimensions. A custom size such as `[612,1008]` does not install printer settings. Use a native PDF to check the resulting media box. `orientation` is `portrait` or `landscape`. `margins` may include `left`, `top`, `right`, `bottom`, `header` and `footer`. Defaults are 72 around the body and 36 at the running edges. Each is 0–500. Leave at least 90 in each direction for body content and at least 14 between a running edge and text. Increase this for large type.
- `sections` contains 1–100 entries. All allow `name` and a solid `background`. Each starts on a fresh page. In `layout` supply one entry per sheet. In `flow` provide `blocks` (1–30,000 per section). `columns` accepts 1–10 equal columns or a dictionary such as `{"widths":[292,164],"gaps":[36]}`. Every column needs at least 55 points. For multiple equal columns, `gap` is a fraction of available width, 0–0.3, default 0.05. For individual columns use 2–10 widths and one fewer gap, all in points. The total must equal paper width minus the two side margins. Omit `gap` for this case.
- Use `break_before` on a subsequent block for `paragraph` (default), `page` or `column`. A column break requires multiple columns. A plain paragraph is a string or `{"text":"Words","style":"Body"}`. Empty paragraphs use empty strings. Use separate blocks for paragraph breaks. Use `\u2028` within a string for a soft line break. The story limit is two million UTF-16 units.
- `header` and `footer` are running-slot dictionaries. Ordinary layout pages and `first_page` overrides on a non-facing flow section are experimental. Set `left`, `center` and/or `right` text and an optional paragraph `style`. Put `{page}` and `{pages}` inside strings for real page fields. Running stories repeat in each section. Verify long labels on every page.
- `locale` such as `ja_JP` controls document language and region. For vertical flow set `vertical:true` with `ja_JP`, `ja_US`, `zh_Hans_CN`, `zh_Hant_TW` or `ko_KR`. Verify the exact fonts, fallback and reading order. A language tag alone does not establish paragraph direction.
- See [Lists](#lists) for marker styles and nesting from 0 to 8. Use `drop_cap` in a simple unlisted body paragraph with options `preset` 1–6, `lines` 2–6 and `characters` 1–4. Choose whole initial letters.
- Place one `{"contents":2}` in a single-column block for a document-wide table of contents with one to three levels. Use 1–100 plain headings in the built-in Heading styles. Initial caches use explicit breaks. Let Pages repaginate and check every entry and destination. Automatic flow cannot be reliably predicted by character count.

### Spreads and running content

Use `facing_pages:true` to treat the left margin as the inside edge and the right as the outside edge. In flow mode, `hyphenate` and `show_ligatures` are document booleans. Override `header` and `footer` by section. Optional `verso` supplies separate left-page header and footer dictionaries, for example `{"verso":{"footer":{"left":"{page} / {pages}"}}}`. Inspect a complete spread. Use `number_format` at document or section level with `decimal`, `upper-roman`, `lower-roman`, `upper-alpha` or `lower-alpha`.

On a flow section, `hide_first:true` suppresses running content on its first page. `start_on` chooses `next` or, with facing pages, `right` or `left`. A side-specific start can insert a blank sheet. `start_at` restarts numbering at an integer from 1 through 3999. Use `null` to continue. A restart changes the total field too. See [Turn](evidence/diagnostics/Turn.json) for an inserted sheet. When natural flow moves section starts, give the proof plan the actual `section_pages`, for example `[1,4]`. Inspect any inferred blank pages independently.

### Diagnose a page or drawing

Run `python3 -m pages_lab diagnose SOURCE.pages` on the protected baseline. The report omits story text, object descriptions, document titles, author identities, URLs and field values. It returns IDs, offsets and the relevant inspector routes.

- In flow mode, examine `body.boundaries` and `style_signals`. A story can end in an empty paragraph or explicit break. A style can request a page break, a border or keeping paragraphs together. Position values refer to the stored text in UTF-16 units, before any revision filtering. A section can start on a particular side. Check tracked ranges and View → Show Invisibles before changing the flow.
- In layout mode, match the thumbnail to `sections[].page`. Compare `page_objects`, `template_objects`, `artwork`, `stored_slots` and the two background flags. A sheet with no fixed objects can still have content. Use `--probe-page 2` for a read-only trial of the second sheet’s `layout_remove_blank` preconditions. The trial checks native ownership and scope in memory. It neither edits a file nor authorizes deletion.
- For apparently unselectable artwork inspect `objects`. Check `layer_index`, `locked_ancestors`, `group_path`, `thread_id`, `placement` and the owning story, section or template. Use `Arrange` on a duplicate. A line can also be a paragraph rule, underline, highlight, running item or display aid. Inspect those separately.
- Add `--pdf WORK.pdf` to analyze a fresh, full native export. For a flowing document that spans more pages than its explicit breaks predict, pass observed starts such as `--section-pages 1 4 7`. The report distinguishes an inferred map from one supplied by the operator. A uniform 1× raster, missing text extraction or a background color is never sufficient evidence for page removal. Check the actual export visually and run `proof` separately.

### Repeating section artwork

Use `section_art` inside a word-processing section for an array of 1–32 simple `line`, `textbox`, `rectangle`, `ellipse` or `image` objects. Use page coordinates. Leave out the page number, wrap, transformations, locks, captions, masks and rich blocks. This creates independent section layouts throughout the document. The current writer requires ordinary horizontal sections without facing pages or first-page overrides.

```json
{"sections":[{"section_art":[{"kind":"line","points":[[64,62],[548,62]],"stroke":{"width":2.4,"color":"#167369"}}],"blocks":["First tide",{"break_before":"page","text":"Second tide"}]}]}
```

Use `read` to find the section, object and inherited scope. The `section_art_move` operation takes `section`, `scope`, `object` and exact point pairs `from` and `to` in a separate patch with `source_sha256`. Confirm every linked section. A generic `move` refuses section drawings. For a proof plan, `"section_frames":true` checks plain text inside repeated frames on each active page. Sample the repeated graphics with `pixels` on every page and check the absence of the old position. The reader identifies native template decorations. Generated artwork and moves currently have structural tests and still require live confirmation in Pages.

### Page templates and prompts

In layout mode, define up to 32 additional `page_templates`. Give each a unique `name` other than Blank, an optional solid `background` and up to 60 plain fixed `objects`. Supply a unique `tag` on each object. Use `placeholder:true` on a simple nonempty textbox to make its text a prompt. Keep charts, groups, masks, titles and captions outside the template. Set `template` by name on each desired section. Optional `values` maps exact placeholder tags to new plain text. Omitted tags remain editable prompts on that page. Template and page objects have separate IDs. Verify the inspector assignment and on-page objects independently.

In body paragraphs or ordinary text boxes use a run like `{"placeholder":"Garden name"}`. This creates a native text prompt without personal data or an external connection. Use `fill_field` to replace a complete prompt. Its single-use marker is consumed while other tags and content remain in the file. Use native Pages for fields spanning styles, headers, cells, placeholders tied to unavailable objects or anchored review ranges.

## Text and styles

Use `styles` for named paragraph styles and `character_styles` for named spans. Both take up to 128 new names, each up to 80 characters. For reusable document styles, include `"style_menu":true` at the top level to expose both collections in the Pages style pickers. Omitting that option keeps the preexisting behavior of storing these definitions on the style sheet for applied paragraphs and runs. Custom list definitions always appear in their picker. The paragraph `base` must be built in. Available built-ins are Body, Title, Subtitle, Heading, Heading 2, Heading 3, Caption, Label, Header & Footer, Footnote, Object Caption and Object Title. A paragraph style may also set character options.

| Paragraph option | Supported values |
|---|---|
| `align` | `left`, `center`, `right`, `justify` |
| `space_before`, `space_after`, `first_indent`, `left_indent`, `right_indent` | 0–400 points |
| `keep_with_next`, `keep_together`, `page_break_before` | Boolean |
| `line_spacing` | 0.5–5 times. Use this or `leading`. |
| `leading` | `{"mode":"exactly","value":21}`. Choose `lines` with a multiplier, `exactly` or `at_least` with 1–500 points, or `between` with 0–500 points of extra spacing. Check raised characters and tall inline objects. |
| `widows`, `hyphenate` | Booleans. Check both paragraph and document hyphenation. |
| `decimal`, `tab_spacing` | `.` or `,` for the decimal separator and 1–500 points for the default tab interval |
| `tabs` | Up to 100 increasing positions. Use `[{"at":220,"align":"decimal","leader":"."}]` and actual tab characters in text. Positions are in points from the text origin. Align left, center, right or decimal. Leaders are an empty string, `-`, `.`, `_` or `→`. |
| `border` | Use `{"sides":["top","bottom"],"color":"#306167","width":1,"pattern":"square","offset":8}`. Any combination of top, bottom, left, right. Width 0.1–24, offset 0–72. Set `rounded:true` only for all sides. Set `border:false` to remove. |
| `fill` | Solid paragraph background |

Border patterns include `solid`, `square`, `short`, `medium`, `long`, `dot`, `chalk`, `feather`, `calligraphy`, `dry` and `pen`. See [Strokes](evidence/diagnostics/Strokes.json). For a hanging indent, set `first_indent` smaller than `left_indent`. Proof the first and subsequent lines.

For mixed type use `runs` in place of `text`. Each of the 1–4,000 runs can be a string, a `text` and `character_style` pair or a `text` and character options. A link or a smart field gets a separate run.

| Character option | Supported values |
|---|---|
| `font` | Arial, Avenir Next, Baskerville, Courier New, Georgia, Gill Sans, Helvetica Neue, Iowan Old Style, Menlo, Optima, Palatino, Times New Roman, Trebuchet MS, Verdana |
| `size`, `color`, `highlight` | 4–288 points, solid foreground, solid background |
| `bold`, `italic`, `underline`, `strike`, `uppercase` | Boolean |
| `caps` | `normal`, `all`, `small`, `title`, `start`. Omit `uppercase` if used |
| `tracking`, `ligatures` | −20 to 100 percent, `none`, `default` or `all` |
| `baseline`, `baseline_shift` | `normal`, `super` or `sub` and −36 to 36 points |
| `outline`, `shadow` | Boolean or a `color` dictionary. Outline also accepts `width` 0.1–8 |

### Count words, characters and pages

`python3 -m pages_lab counts examples/Sections.pages --pdf examples/Sections.pdf` returns numeric counts by text storage and role with separate body totals. Add `--storage body --at 0 --length 13` for a selection, or specify a numeric storage ID. Offsets and lengths use UTF-16 units in `--reading current` (default), `original` or `raw`. A selection that would divide a composed character is refused.

Foundation supplies word boundaries. Character counts use extended grapheme clusters and exclude line breaks unless the metric explicitly includes them. Object, note and break markers separate words. Totals for separate stories can include template, hidden, repeated or generated content. Inspect the roles before adding them. For the precise totals shown by Pages choose View → Show Word Count, click the counter and check the selection. Use the PDF from that saved copy to count rendered pages.

### Select a local face precisely

```sh
python3 -m pages_lab fonts AvenirNext Heavy
python3 -m pages_lab font-check examples/TypeSpecimen.pages --pdf examples/TypeSpecimen.pdf --require IowanOldStyle-Bold
```

The short family names in the table choose from 56 faces represented in the native specimen. For other local text faces, use an exact name such as `"font":{"postscript":"AvenirNext-HeavyItalic"}`. Core Text supplies its bold and italic traits. Explicit conflicting traits, missing faces, ambiguous descriptors and color fonts stop the operation. A cell’s exact face must be regular. Use the short family with explicit cell style flags for weight and slant. Choose a new exact face explicitly when changing a nonstandard weight.

`fonts` inspects locally present descriptors without installing, registering or downloading fonts. A supplemental font on disk might be inactive in the destination app. `font-check` lists projected style names, cell overrides and PDFKit font names by page. Repeat `--require` for an exact match in source and export. Inherited but unused styles and fallback glyphs can legitimately differ. Inspect the marker, point size, line breaks and PDF glyphs before calling the result verified.

### Change selected words with existing formatting

Inspect `read` first. Use one operation per patch with the current `source_sha256`. Offset `at` is in UTF-16 code units. Apply a single character change with `{"op":"character_format","storage":"body","at":17,"old":"Seven","from":1733062,"attributes":{"tracking":1}}`. Set `from` to the active character style ID, or null for ordinary text inheriting its paragraph. The change builds a private override on the current named parent. Other spans using the old style remain intact. In place of `attributes`, use `to` with a registered character style ID or null to revert to paragraph formatting. Use the original ID reported by this document.

Use `rich_text` for an exact selection crossing several character styles within one paragraph. State all prior and replacement segments. For example, in a body that starts with “Track mint by moonlight” the selection after “Track ” can look like this.

```json
{
  "op": "rich_text",
  "storage": "body",
  "at": 6,
  "from": [
    {"text":"mint","style":1732660},
    {"text":" by ","style":null},
    {"text":"moonlight","style":1732662}
  ],
  "to": [
    {"text":"basil","style":1732660},
    {"text":" in ","style":null},
    {"text":"July","style":1732662},
    {"text":" rain","style":null,"attributes":{"color":"#15644D"}}
  ]
}
```

Both sides need explicit style IDs or null. Replace the example IDs with those in the source. Keep existing local styles by ID only if they occur within the range. Other referenced IDs need to be registered named styles. The replacement may change length. The writer shifts later references and checks composed characters with macOS Core Foundation. Keep links, bookmarks, phonetic text, notes, initial capitals, review marks, structural breaks and other internal metadata boundaries outside the selection. Make separate edits around them. Use Pages to make one integrated edit across unsupported field boundaries.

### Gradient lettering

Use `text_gradient` on a named paragraph style with a `linear` type, an inspector angle and two opaque RGB stops at positions 0 and 1. [The sky study](research/inputs/Sky.json) uses 270° and 335.2°. The `named_style` operation can replace the gradient or return the style to a single `color`. Both settings affect every paragraph using that definition. `styles` exposes `text_gradient` and the first stop’s fallback `color` separately. For other text fills use the Pages text inspector. The two-stop encoding was measured in ten built-in styles. Check actual text and color variation in Pages, especially if text is outlined or spans more than one line.

### Language, guides and initials

Each of these edits uses a separate source-bound patch. Set `source_sha256` from the exact input and pick a full UTF-16 offset from `read`. Both creation and editing use local Pages records.

- `{"op":"language","from":{"locale":"","vertical":false},"to":{"locale":"ja_JP","vertical":true}}` changes the document language and vertical text together. Include only changed keys, with matching keys in `from` and `to`. The default locale is the empty string where the file stores it. This preserves `base_locale`. Vertical edits require a single simple horizontal or vertical flow section, no objects, no columns beyond the first, no notes and no running matter. Choose a supported East Asian locale for vertical writing. Use Pages when locale affects calendars, numbers, charts or mail merge. Check bidirectional scripts and text direction separately.
- `{"op":"ruby","storage":"body","at":13,"old":"小川","from":"おがわ","to":"こがわ"}` changes one phonetic reading without replacing the base text. Set `from` to null to add a guide or `to` to null to remove it. Use the complete range. Remove a guide before changing its base. An ordinary `replace` may shift an intact reading farther along the same story.
- `{"op":"drop_cap","storage":"body","at":56,"from":null,"to":{"preset":1,"lines":4,"characters":2}}` applies an initial in a simple horizontal paragraph. Use `from` equal to the active style ID for a change. Use `to` null for removal. Choose 1–4 whole initial letters and 2–6 lines. Keep multi-code-unit, linked, combining or decorated initials in Pages.

### Lists

Use a real paragraph per item. Supply `list` as `none`, `bullet`, `bullet_big`, `image`, `lettered`, `numbered`, `harvard`, `dash`, `note_taking` or a custom name. Each `level` is a zero-based depth from 0 to 8. When omitted, `start` restarts at a list change or a new sequence. Use `1` to restart explicitly, `2` through `3999` to choose a start or `0` to continue. Do not prefix the text with typed numbers or symbols. A sentence may have several differently styled runs.

```json
{
  "style_menu": true,
  "list_styles": {
    "Steps": {
      "base": "numbered", "color": "#006D68",
      "all": {"tiered": true, "gap": 2.75},
      "levels": [{"indent": 0}, {"indent": 27}]
    },
    "Notes": {"base": "bullet", "all": {"symbol": "✦", "scale": 1.1}}
  },
  "sections": [{"blocks": [
    {"text": "Check the gate.", "list": "Steps", "start": 1},
    {"text": "Test the latch.", "list": "Steps", "level": 1, "start": 1},
    {"text": "Cross the bridge.", "list": "Steps", "start": 0},
    {"text": "Keep the path clear.", "list": "Notes"}
  ]}]
}
```

Use up to 64 distinct `list_styles` names of up to 80 characters. Choose `base` from `numbered`, `lettered`, `bullet`, `bullet_big`, `dash` and `image`. Unspecified properties inherit the preset. `all` sets defaults for nine depths and `levels` contains up to nine objects overriding those defaults in order. Use `{}` to skip a depth. For symbols or numbers use a style-wide `color` of `"auto"`, `"#RRGGBB"` or three sRGB components from 0 to 1.

| Level setting | Meaning |
|---|---|
| `indent`, `gap` | Marker position in points, 0–400. Text indentation relative to the marker in em, 0.05–24. Allow for the widest label and type size. |
| `scale`, `offset` | Marker size factor, 0.1–4. Signed vertical shift, −100 to 100 points for symbols and pictures. Verify the actual baseline in the PDF. |
| `symbol` | One to eight visible characters on a text preset. Check fallback fonts. |
| `image` | Asset binding key for an image preset. The same image can serve all depths. See [Creek](examples/Creek.json). |
| `tiered` | Boolean. Include preceding number levels when true. |
| `format` | `decimal`, `upper-roman`, `lower-roman`, `upper-alpha` or `lower-alpha`, optionally followed by `-parentheses` or `-right`. See [15 formats and all nine depths](evidence/diagnostics/Markers.pdf). |

Use `python3 -m pages_lab lists INPUT.pages` to inspect the menu IDs, paragraph offsets in UTF-16 units, style, start and depth. `predicted_marker` is an estimate. Compare it with a native PDF, especially across list changes, section boundaries, discontinuities or style overrides. Use `read --hash-media` to identify pictures. For a text-only paragraph set `style` to `"none"`, `level` and `start` to zero in an edit.

[Creek's patch](evidence/roundtrips/Creek.patch.json) uses `items` with `at`, an exact `from` containing `style` ID, `level` and `start`, and a partial `to` with the requested state. Use an ID for an existing named style, a built-in key on matching Blank documents, or supply `define` on the operation using the `list_styles` syntax and refer to that new name. A local `to.override` takes `color`, `all` and/or `levels` on a named base. Existing local styles can be retained by ID, or replaced explicitly with a named parent and complete new overrides. To change all uses, send a separate `named_list` operation with the source digest. Leave deletion, style reordering and complex or unrecognized inheritance to native Pages.

### Live tables of contents

`{"contents":2}` inserts a live table of contents for Heading and Heading 2. Use `{"contents":{"levels":2,"styles":{"1":{"font":"Avenir Next","bold":true,"color":"#285574","size":16,"leader":"."}},"pages":[2,2,3]}}` to choose level-specific typography and seed three known heading pages. Omit `pages` to use explicit page and section breaks. Supply a page for every included heading when overriding the initial numbers. Use ordinary decimal pages that start at 1. Check the PDF again after automatic pagination.

Make one change at a time with `source_sha256` and the numeric ID of the inline `contents` object. Use the exact ID from the current file. In [Index](examples/Index.pages), the object is `1732653`.

| Operation | Additional values |
|---|---|
| `contents_heading` | `"object":1732653,"paragraph_index":7,"old":"Nightfall","new":"Moonrise"`. Use a displayed entry’s zero-based paragraph index and the entire plain heading. |
| `contents_levels` | `"object":1732653,"from":1,"to":2,"pages":[2,2,3]`. Use 1–3 levels. Supply the resulting numbers in order for newly included entries. Retained entries keep their original IDs. |
| `contents_pages` | `"object":1732653,"from":[2,3],"to":[2,4]` only if page 4 now contains the second heading. This refreshes the cache without moving any source text. |
| `contents_style` | `"object":1732653,"scope":"document","level":1,"attributes":{"leader":".","size":16}`. Available font, size, bold, italic, underline, strike, color, spacing and indents follow paragraph formatting. A leader is an empty string, `.`, `-`, `_` or `→`. |

These operations support a single standard document-wide contents object in the tested Blank family. They check the rule set, one-to-one ownership, heading labels, ranges, cached page fields and source styles first. General edits to a file with live contents are refused. For multiple scopes, custom inclusion, lists or special numbering use Pages on a duplicate. In the sidebar use View → Table of Contents → Edit for navigation. For an on-page table use Insert → Table of Contents, then select the table and edit its settings. Use `"contents":true` in the proof to verify PDF links, labels, cached pages and headings. Multiline link rectangles may need individual review.

### Fields, notes and links

| Run | Meaning |
|---|---|
| `{"text":"Read more","link":"https://example.org/notes"}` | HTTP or HTTPS without credentials. Also accepts a single ASCII `mailto:field@example.org` with no extra headers or `tel:+12025550123` with 8–15 international digits. The writer never activates the link. Inspect the exported annotations. |
| `{"text":"Details","bookmark":"details"}` and `{"text":"See details","jump":"details"}` | Unique body target and matching jump by plan name. May point ahead. |
| `{"field":"page"}` or `{"field":"pages"}` | Current page or page count |
| `{"date":"2027-05-12"}` | Explicit ISO date, years 1900–2199, tested English long date |
| `{"merge":"first_name"}` | Recipient placeholder. Other keys are `last_name`, `full_name`, `company`, `job_title`, `home_email`, `mobile_phone`, `home_address` and `work_address`. No recipient data or sending is involved. |
| `{"note":"Observed at dusk."}` | Body reference and separate editable native note story |
| `{"text":"小川","ruby":"おがわ"}` | Phonetic guide on a body span |
| `{"equation":{"asset":"math","object":1732758,"source":"x=\\frac{1}{2}\\sum_{k=1}^{n}k^2"}}` | Reuse the matching native source and graphic in the Math donor. For a new expression first use Pages to create the donor on a synthetic copy. |

A document with notes may also set `notes` with `placement` of `footnote`, `section` or `document`, `format` of `decimal`, `roman` or `symbol`, `restart` of `continuous`, `page` or `section`, and integer `spacing` of 0–72. Document endnotes need a terminal section. Examine the last page after pagination.

Use `{"note":{"runs":["See ",{"text":"the field form","link":"https://example.org/form"},"."]}}` for a rich note. Replace `runs` with `paragraphs` for an array of text strings or arrays of styled spans. [Call](examples/Call.json) shows both. Pages supplies the reference and note numbers. Do not type them into the text.

A marker edit requires its own one-operation patch and the exact source digest. Use a horizontal Blank-family body with standard markers. Find the UTF-16 positions in the original story's `runs.footnote`. Use `ref` as `note` for the marker commands. For a change to the words alone use `replace` on the separate storage designated by the run’s `note` value. Leave its leading field and space intact.

- [AddNote](examples/AddNote.patch.json) inserts at the end of the exact preceding suffix `after`. Pick a plain span away from field and style boundaries. The `text` may be plain or rich.
- [MoveNote](examples/MoveNote.patch.json) moves a reference without recreating its story. Give both `at` and `to` in the original body, even when moving forward. Verify the numbers again after reflow.
- [RemoveNote](examples/RemoveNote.patch.json) requires the complete `old` plain text. It refuses rich stories, extra owners, active selection links and the final note in a document endnote section. Use Pages on a work copy for those cases.

### Recipient fields and private batches

Run `python3 -m pages_lab recipients INPUT.pages` before editing. It returns the document digest, object IDs, property keys, native role and template codes, UTF-16 ranges and the count of standard body fields. This does not read Contacts or substitute any values. The reader can classify additional field types in stock templates. Do not assume a matching property name makes a sender, template or spreadsheet field interchangeable with a standard recipient tag.

To add a tag or make another occurrence, start with a plain text slot. [The badge input](research/inputs/Badge.json) has one First Name field and placeholders for a second occurrence and a company. [The patch](research/inputs/Badges.patch.json) works backwards through the text to avoid invalidating later offsets. Each field has independent identifiers. Inspect the saved document in Document → Mail Merge before using it to generate records.

```sh
umask 077
work=$(mktemp -d "$HOME/Pages Format Lab/scratch/merge.XXXXXX")
python3 -m pages_lab edit research/inputs/Badge.pages research/inputs/Badges.patch.json "$work/Badges.pages"
python3 -m pages_lab compare research/inputs/Badge.pages "$work/Badges.pages" --patch research/inputs/Badges.patch.json
python3 -m pages_lab recipients "$work/Badges.pages"
python3 -m pages_lab merge-batch examples/Fields.pages research/inputs/OrchardBatch.json "$work/Invitations"
python3 -m pages_lab merge-batch examples/Fields.pages research/inputs/OrchardBatch.json "$work/Invitations" --verify
```

[The batch plan](research/inputs/OrchardBatch.json) supplies `source_sha256`, `field_count` including repeats, `record_count` and `records`. A row maps every required key to a nonempty string. For `home_address` or `work_address` you may supply an array of up to six lines. These use native line breaks within a paragraph. For an explicit UTF-8 CSV, leave `records` out of the plan and supply `--csv LOCAL.csv` on creation and verification. List each key once in the first row. Use quoted cells for addresses with newlines. Values are literal text. The tool does not follow links or run formulas.

Each output has a fresh document identity. Filenames follow the order of the records, from `Copy-0001.pages`. The private `manifest.json` contains output checksums and counts without recipient values. Verification rebuilds each transaction, checks unique identities and a complete output set, verifies the manifest and checks for residual merge fields. The limit is 250 records per batch, 250 standard body fields and 1 GiB of generated document bytes. Use smaller batches for large inputs. Inputs and output documents can contain personal data. Keep them local, review pagination on the longest and shortest records and verify every required output before delivery. This workflow never sends messages.

### Equations

Read [Editable equations](EQUATIONS.md) for inline and anchored expression runs, fixed mathematical objects, exact local bindings, source edits and the Pages equation editor. Treat placement and point size as separate decisions. A body attachment can retain its markup yet change its paragraph style when moved.

## Tables

Add up to eight inline flow tables. For example, use `{"table":[["Name","Count"],["Mint",3],["Sage",7],["Total",{"formula":"SUM(B2:B3)"}]],"column_widths":[155,90],"row_height":28,"header_fill":"#145950"}`. The table stays editable.

- Use 2–30 rows and 2–10 columns. Use 0–5 `header_rows`, `header_columns` and `footer_rows`. The defaults are one top row, one label column and no footer. Keep a body row and column. Set `repeat_headers` to false to suppress repeated headings on later pages. Use nonempty trimmed text in heading cells. Other cells accept finite numbers, booleans, text, typed dates, durations, supported formulas and `null`. Each row needs at least one value. Very precise JSON decimals can lose precision before binary encoding. Check stored values after writing.
- Use `width` or `column_widths`, at least 36 points per column. Set `row_height` or a `row_heights` array, from 20 to 200 points per row. A `caption` supports multiple tables with headings; each native caption has its own owner and editable storage. Use U+2028 for an attached soft line break. The headerless-caption guard remains. Set the surrounding paragraph `style` as needed. Use `break_before` set to `inline` to put a table marker at the end of the preceding text paragraph and inherit its style. Use `cell_style`, `label_style`, `header_style` and `footer_style` for text, then `header_fill`, `label_fill`, `stripe_fill` and `footer_fill` for color. The relevant band must be present.
- See [Flock](examples/Flock.json) for two heading bands and a footer, [Colony](evidence/diagnostics/Colony.json) for eight tables with overlapping names, [Bare](evidence/diagnostics/Bare.json) for a grid without headers and [Transect](examples/Transect.json) for a table that flows onto a second page. `split:true` allows an unmerged grid taller than the body. It cannot force a particular row break. Pages makes the layout decision. Inspect its PDF. Use [this plan](examples/Transect.proof.json) as a guide to checking repeated rows and boundaries.
- The writer selects a native control based on the number of tables. If all headings in the document are disabled, use a single grid. Multiple tables support literals and typed cell formats. Calculations and merges require a single grid with one heading row and at most one heading column. Local highlighting and merges require no footer. Use Pages for cross-table references and complex structures.
- Enter local calculations as `{"formula":"B2+C2*2"}`. The label column and top header are excluded. See [Formulas](#formulas).
- A single `merge` such as `"B2:C2"` identifies a rectangular body range. Give only the upper left cell a string and leave the covered cells null. Keep calculation inputs outside the merge. Check the visible bounds of every cell because the app can expand rows.

### Table titles, lines and presets

Use `name` for a unique trimmed table name of at most 128 characters, with no colon or tab. Set `show_title` to display it. `outline_title` controls whether the table outline includes the title. Keep the title and the caption distinct. Recheck formulas that refer to a table by name.

In the Blank family use `preset` with `gray`, `blue`, `green`, `red`, `orange` or `plain`. [Visits](examples/Visits.json) uses all six. Use booleans for `alternating_rows` and the keys within `gridlines`. Available keys are `body_horizontal`, `body_vertical`, `header_column_horizontal`, `header_row_vertical` and `footer_row_vertical`. Only request bands present in the grid. For a matching uniform outer line, the `outline` object accepts `visible`, `width` in points from 0.1 to 12, and `color`. Enable the outline before changing its stroke. To style individual cell edges or alter a saved shared preset, use Pages.

```json
{
  "table": [["Walk", "Dates"], ["Woodland", 4], ["Garden", 3]],
  "name": "June walks",
  "show_title": true,
  "outline_title": true,
  "preset": "blue",
  "alternating_rows": false,
  "outline": {"visible": true, "width": 1, "color": "#145950"},
  "gridlines": {"body_vertical": false}
}
```

For an edit, find `objects[ID].table.appearance` in the inspection. Use one `table_style` operation with matching `from` and `to` keys, including within nested objects. Include the source SHA-256 in the surrounding patch. To replace a preset, change only `preset` and verify the current role styles and local overrides first. The writer rejects a preset replacement that would discard known customizations.

```json
{"op":"table_style","object":1734844,"from":{"outline":{"width":0.35}},"to":{"outline":{"width":1}}}
```

### Change a grid on a copy

Run `cells` for the table object ID, `nominal_points` and the current typed values. The operations below require `source_sha256` and a separate patch for each operation. A1 addresses and numeric positions start at one. Use only a canonical small inline table. The writer checks label indexes, member ownership, legacy and current offsets, and the routing of formula and header dependencies. Unknown structures require Pages. After any change use a fresh digest and check every affected page and cell in a native export.

| Operation | Required information in addition to `object` |
| --- | --- |
| `table_size` | Copy `rows` and/or `columns` from `nominal_points` into `from`. Give the same keys in `to` with an array of point values or one value for the whole axis. The total must fit the text area. Check wrapping and captions. |
| `table_headers` | Change the label-column count `from` 1 `to` 0 or vice versa. The column needs literal text. For more roles use `table_bands`. |
| `table_bands` | Supply the same keys in `from` and `to`. Use any subset of `header_rows`, `header_columns`, `footer_rows` and `repeat_headers`. For example, `{"op":"table_bands","object":1734844,"from":{"repeat_headers":true},"to":{"repeat_headers":false}}`. Use Pages to add or detach the last label registry or to change locally styled cells whose role would change. |
| `table_order` | Give `rows` and/or `columns` as a complete permutation such as `[1,3,2,4]`. Keep header and footer positions. The operation moves identities, dimensions and all values together. |
| `table_sort` | One numeric `column` and `direction` of `ascending` or `descending`. Stable sort of a complete body column of one kind. Decimal, Boolean, date, duration or simple ASCII letters and spaces. Use Pages for blanks, natural sorting, multiple keys and localized collation. |
| `table_insert` | Specify `axis` as `rows` or `columns`, the resulting one-based position `at`, a `size` in points, and `values` for one full line including any label. A column requires space within the current text width. |
| `table_remove` | Same arguments without `size`. Provide every exact old value in `values`. Only ordinary unstyled literals and blanks can be removed. Keep the header and at least two rows and two columns. |
| `cell_content` | `items` such as `[{"cell":"B3","old":null,"new":9},{"cell":"C5","old":true,"new":null}]` to populate blanks, clear cells or change types. Only plain automatic body literals or blanks. Do not leave a row empty. |
| `merge` or `unmerge` | Give an exact A1 `range` such as `"B2:C3"` and its surviving top-left text in `label`. All other cells must already be blank. Unmerge keeps that label intact, including tabs or line breaks. No joining or splitting of actual data. |

Use the [market table](examples/Harvest.json) and the [sort](examples/HarvestSorted.patch.json), [size](examples/HarvestScaled.patch.json), [order](examples/HarvestSwap.patch.json), [insert](examples/HarvestExtra.patch.json), [remove](examples/HarvestCompact.patch.json), [label](examples/HarvestNoLabels.patch.json) and [blank cell](examples/HarvestExact.patch.json) patches independently on the original example. Each patch names its exact input by digest. Use `{"kind":"automatic","decimals":2}` on a literal number for the implicit two-decimal precision Pages can retain after pasting. `"automatic"` restores default precision.

Supply numeric preconditions as JSON numbers and Boolean preconditions as JSON Booleans. Text is compared exactly. For changes to formatted or calculated cells use the narrower `cell`, `cell_format` and `formula` operations. The structure operations above except size require tables without calculations. Use Pages to change cell addresses with dependent formulas, rich text, highlighting, charts or retained label history. For a simple size change on a table with formulas, independently change one input in a disposable copy and verify recalculation.

### Formulas

[This native calculation](evidence/diagnostics/Cascade.json) uses four formulas. Start with `B2+C2*2` in D2, then `ROUND(D2/10,2)` in D3, `IF(D3>100,B3,C3)` in D4 and `SUM(D2:D4)` in D5. Apply [this patch](evidence/roundtrips/Cascade.patch.json). Changing B2 to 100 moves the total from 1521.585 to 286.605. This includes a half-way rounding case and a switch to the other IF branch. Read the result with `cells` and inspect `calculation_check` for program use counts, dependencies, stale entries and the verification flag. A saved number alone cannot verify a calculation.

| Feature | Accepted in a new table or supported formula patch |
|---|---|
| References | Use A1 body cells in this table. `$B$2`, `B$2` and `$B2` lock both axes, row and column respectively. Use matching anchors on both ends of a range, such as `$B2:$C4`. A rectangle with two or more rows and columns also accepts opposing row and column locks, as in `$B2:C$4` and `B$2:$C4`. References can point forward. Acyclic chains are resolved before writing. Identical relative programs share a record. |
| Operators | `+ - * / ^`, unary minus, percentages, explicit parentheses, `> >= < <= = <>`. Group powers explicitly when chaining or negating. Use a positive divisor for MOD, an integer exponent from −12 to 12, and exact roots. |
| Aggregates | SUM, AVERAGE, PRODUCT, MIN, MAX, MEDIAN, COUNT with up to 16 numeric arguments or regions. Both single-cell arguments and rectangles work. |
| Conditions | IF with two branches of the same result type, NOT, AND, OR. A branch may return a number, Boolean or short text. Both branches must evaluate safely. COUNTIF, SUMIF and AVERAGEIF accept simple numeric criteria such as `0` or `">0"`. Give equal-sized comparison and result ranges to SUMIF or AVERAGEIF. |
| Numeric functions | ABS, INT, ROUND, ROUNDUP, ROUNDDOWN, TRUNC, SIGN, MOD, POWER, SQRT, CEILING and FLOOR. Specify precision −12 to 12 for rounding and truncation. Use nonnegative values with positive multiples for CEILING and FLOOR. |

Use uppercase names, US decimal points and commas with no spaces outside quoted strings. Each expression needs a local reference. Limit it to 384 characters, 96 tokens and 24 levels of nesting. Use ordinary finite numeric inputs and constants with at most 15 significant digits. The interpreter uses bounded decimal arithmetic. Compare a native save before relying on precision-sensitive results. Retain the original if a specific result cannot be independently confirmed.

The `formula` patch changes an existing calculation. Give both expressions with a leading equals sign and use the stored current expression from `cells`. One changed program can split away from the other cells sharing its record. The replacement must retain the result category and cannot create or remove the table’s last range registry. The `cell` patch changes only a literal. Both operations validate the calculation maps, caches and usage first. Verify that each dependent result changed as expected.

Use the [native editor](NATIVE.md#native-formula-entry) for cross-table references, duplicate ranges, other mixed endpoint combinations, conditional range branches, unsupported names or criteria, formulas that need empty or text inputs, type-changing edits or results, imported structures and other formats. A complex program stays intact when unrelated records are edited. Unknown or inconsistent programs must not be evaluated from a visible result.

### Cell values and display formats

Use `python3 -m pages_lab cells INPUT.pages` to inspect every decoded table by object ID and A1 address. Stored decimals are strings to preserve precision. `value` retains the actual sign and magnitude even if a style shows a negative amount in red or rounds a fraction. `predicted` is a display estimate for the tested US English document language. In other locales or narrow cells, inspect the native PDF and the formula editor. An automatic format can carry cached options. In that case `automatic_format` is true. `retained_formats` contains inactive properties such as the last currency code on a cell that now displays scientific notation.

In a new table use `{"date":"2026-05-14"}` or `{"date":"2026-05-14T15:16:00"}` for a local calendar value. Supply no time zone. Use `{"duration":4355}` for elapsed seconds, up to three fractional places. An optional `format` inside the value chooses the corresponding format directly. For an ordinary number or percentage enter the numeric value. A value of 0.325 formatted as a percentage displays as 32.5%. Keep numbers as numbers even when they represent a cost.

Use `formats` on the table block to apply options to a single cell or an inclusive rectangle. One format per occupied cell. Do not overlap ranges or combine an inline format and a range covering the same cell. The [Bench plan](examples/Bench.json) contains a complete example.

```json
{
  "formats": {
    "B2:B6": {"kind": "date", "pattern": "MMM d, yyyy"},
    "C2:C6": {"kind": "duration", "style": "digital", "largest": "hours", "smallest": "minutes"},
    "D2:D7": {"kind": "percentage", "decimals": 1},
    "E2:E6": {"kind": "currency", "currency": "USD"},
    "F2:F7": {"kind": "number", "decimals": 0}
  }
}
```

| Format kind | Options |
|---|---|
| `number`, `percentage` | `decimals` 0–12 or `auto`, `thousands` Boolean, `negative` set to `minus`, `red`, `parentheses` or `red-parentheses`. For accessible signed values prefer a visible sign. |
| `currency` | Same settings, explicit decimal count (default 2), currency USD, EUR, GBP or JPY. `accounting:true` controls symbol alignment and negative signs. Use literal numbers. |
| `scientific` | `decimals` 0–12 or `auto`. Verify the exponent in the export. |
| `fraction` | `accuracy` of `digits-1`, `digits-2`, `digits-3`, `halves`, `quarters`, `eighths`, `sixteenths`, `tenths` or `hundredths`. Fixed denominators stay unreduced. |
| `numeral` | `base` 2–36, `places` 0–32. `complement:true` accepts base 2, 8 or 16. The control is hexadecimal with a 32-bit negative value. Other bases and extremes need native verification. |
| `text` | Explicit text format on existing text. Avoid converting a code with leading zeros to a number. |
| `date` | `pattern` uses a measured date, time or both separated by a space. See the list below. |
| `duration` | `style` can be `digital`, `abbreviated` or `words`. Supply `largest` and `smallest` from weeks, days, hours, minutes, seconds, milliseconds. Leaving both out chooses automatic units. Check fractional rounding and zero units. |

Date patterns are `EEEE, MMMM d, yyyy`, `EEE, MMM d, yyyy`, `MMMM d, yyyy`, `MMM d, yyyy`, `MMMM d`, `MMMM yyyy`, `MMMM`, `yyyy`, `M/d`, `M/d/yyyy`, `MM/dd/yyyy`, `M/d/yy`, `MM/dd/yy` and `yyyy-MM-dd`. Time patterns are `h a`, `h:mm a`, `h:mm a`, `h:mm:ss a`, `H:mm` and `H:mm:ss`. The short gap before `a` in the third and fourth options is U+202F. Use the exact output of `cells` when matching an existing pattern.

For edits, `cell_format` requires one current format throughout the target. The shorthand `"automatic"` as `from` means the default state of that category. Use `cell_convert` with one exact old string and one explicit typed value per cell. The editor does no locale guessing. Sample operations follow. Choose the correct baseline for each one.

```json
{"op":"cell_format","object":1734844,"range":"D2:D7",
 "from":{"kind":"percentage","decimals":1},"to":{"kind":"percentage","decimals":2}}
```

```json
{"op":"cell_convert","object":1734844,"items":[
  {"cell":"B2","old":"5/14/2024 3:16 PM","new":{"date":"2024-05-14T15:16:00"}}
]}
```

Use `cell` for same-kind dates with ISO strings and for durations with seconds. If automatic duration boundaries would change, set a fixed range first. Ordinary cell edits require a supported scalar layout, coherent owners and complete reference counts. The time conversion operation also requires simple literals, no affected headers and a formula-free table. Use Pages on a copy for unfamiliar data formats, merged cells, complex formulas and rich or externally linked values.

### Custom number, date and text formats

Use [Estuary](examples/Estuary.json) as a complete example. Its native [document](examples/Estuary.pages) keeps a negative fraction, zero, half units, a grouped number, a leap day and a blank. The [PDF](examples/Estuary.pdf) shows whole millimetres. The negative fraction −0.25 appears as `-0 mm` in Pages. Choose a built-in format with decimal places if the rounding would mislead the reader.

`read` reports `document.custom_formats` including recognized dormant definitions. `cells` resolves the format actually attached to each value. Use a nonempty body literal with a compatible underlying type. Keep formulas, headings, footers, mixed types, rich text and conditional patterns in Pages. A custom header may change the table’s formula lookup index.

```json
{
  "formats": {
    "B2:B9": {"kind":"custom_text","name":"Site tag","suffix":" east"},
    "C2:C9": {"kind":"custom_date","name":"Reading time","suffix":" dawn"},
    "D2:D8": {"kind":"custom_number","name":"Height","suffix":" mm"}
  }
}
```

The direct families are a live text token, a local date displayed as `MMM d, y`, and a grouped whole number. Every example has a literal suffix starting with a single space. Use short ASCII words up to 24 characters including spaces. Choose a document-wide name starting with an English letter and at most 48 characters using letters, digits, spaces, periods, underscores or hyphens. Reuse the same spelling and definition to link cells. For an existing table, apply the format using `cell_format` as in [Vernal](evidence/roundtrips/Vernal.patch.json).

To detach one use, supply the old definition as `from`. Use `automatic` or `number` on decimal cells, `text` on a text cell, and an explicit `date` pattern on a date. The default observed after a date reset was `y-MM-dd h:mm a`, with U+202F before the period indicator. Detached definitions remain available in the document. [PlainVisit](evidence/roundtrips/PlainVisit.patch.json) preserves the underlying time and code.

To rename or revise a definition, use a separate source-bound patch. `uses` must include every affected object ID as a string and every address in row order, across all linked tables. An unused definition has `uses:{}`. The [full patch](evidence/roundtrips/Estuary.patch.json) applies to the archived Estuary example. Use a new fingerprint for any independently created document.

```json
{"op":"custom_format",
 "from":{"kind":"custom_number","name":"Height","suffix":" mm"},
 "to":{"kind":"custom_number","name":"Gauge height","suffix":" mm"},
 "uses":{"1734844":["D2","D3","D4","D5","D6","D7","D8"]}}
```

`remove_custom_format` uses the same fields except `to`. It supports an unused definition or simple linked numbers. Removing the latter retains grouping in automatic mode. See [ClearUnits](evidence/roundtrips/ClearUnits.patch.json). First detach other types. Unrecognized definitions, missing users or a possible external use block shared changes. Use Pages for alternate tokens, scaling, rules, custom precision, non-English templates and any unresolved dependency.

### Per-cell typography and fills

Use `cell_styles` on a single unmerged table for specific occupied cells, including headers and formula results. It is independent of the named `cell_style` paragraph style for body cells. Set each address or rectangle only once. The [Pond plan](examples/Pond.json) combines these overrides with a live sum, two conditional rules, a gradient and named styles.

```json
{"cell_styles":{
  "A1:D1":{"vertical":"middle","inset":5,"bold":true},
  "B2:B4":{"align":"right","font":"Menlo","size":11,"color":"#184654"},
  "C2:C4":{"wrap":false,"fill":"#E8F3EF"}
}}
```

- `vertical` takes `top`, `middle` or `bottom`. `align` takes `left`, `center`, `right`, `justify` or `natural`. `inset` sets equal padding in points, 0–36. `wrap` is Boolean.
- Specify a supported `font`, `size` of 4–144 points, `color`, Boolean `bold`, `italic`, `underline` or `strike`, and point values `space_before` and `space_after` up to 120. Test a face with its traits in the exported PDF. Check text bounds, line breaks and row heights.
- `fill` accepts a color, a shape gradient with an optional `advanced` flag, or `null` to suppress an inherited fill. A color may also be three exact normalized RGB components from `cells`. Use the exact triple when replaying a native preset.
- Edit with [`cell_style`](evidence/roundtrips/Pond.patch.json). Both `from` and `to` are **complete local overrides**, excluding inherited values. `{}` means no override. For differing old values use separate operations. A shared override splits on write. Use Pages if `unmodeled_styles` appears. Re-read after native saves. Pages can remove repeated settings when the named style already supplies them. Compare the named styles as well as the visible appearance.

### Conditional highlighting

The [Signal example](examples/Signal.json) gives numbers above and below one quarter different styles. Use a `highlighting` map on an unmerged table. Each key names one rectangle of nonempty body cells. Rules within a group are ordered. Pages uses the first match.

```json
{"highlighting":{"D2:D5":[
  {"when":"gt","value":0.25,"fill":"#A2E5C7","color":"#035936","bold":true},
  {"when":"lt","value":0.25,"fill":"#FFD995","color":"#762600"}
]}}
```

Use `eq`, `ne`, `gt`, `ge`, `lt` and `le` on ordinary literal numbers. Use `text_is` on printable ASCII text, case insensitive. Keep one value kind per group. Both color fields are required. Optional traits are `bold`, `italic`, `underline` and `strike`. Supply at most 30 non-overlapping rectangles with 1–10 rules each. Use Pages for references, formulas as targets, other comparison types, missing values, non-ASCII text, or ambiguous thresholds. The direct writer rejects values extremely close to a threshold that has no exact double representation.

Use `cells` to read each cell’s `highlighting.rules`, one-based `applied_rule` (null if none) and `cache_consistent`. `cell` updates a tested cached winner after a literal edit. A `cell_rules` operation requires `source_sha256` and a complete shared rectangle. Use `from: []` only to add the first group to a supported table. Otherwise copy the exact existing list to `from` and give a changed, equal-length list as `to`. See [the overlapping-rule patch](evidence/roundtrips/Overlap.patch.json) against [this saved state](evidence/roundtrips/Signal.direct.pages). Native edits support a wider range through the inspector. Check results at, above and below a threshold in the exported PDF and repeat after a real input change.

## Artwork and data

Use `objects` with up to 1,000 fixed items. Each takes `kind`, `box`, optional `page` (default 1), `alt`, `title` and `caption`. Only pages guaranteed by sections and explicit page breaks can receive fixed objects. Automatic text overflow can move the surrounding content. Inspect all pages. The box excludes labels and some effects. Keep rotated extents and margins in mind.

### Anchors and wrapping

In a body `runs` array use `{"inline":{"kind":"ellipse","size":[11,11],"fill":"#147568"}}` for a real object next to the surrounding letters. An inline object consumes a single U+FFFC character in the text. For an object that moves with a line, use a run such as the following.

```json
{"anchor":{"kind":"image","size":[240,144],"offset":[252,1],"asset":"moth","alt":"Luna moth with long tails.","wrap":{"mode":"around","fit":"rectangle","spacing":17}}}
```

- `size` is width and height in points. `offset` is the displacement relative to the text column and anchor line. It must fit inside the body. Give shapes, text boxes or pictures ordinary unrotated geometry, no page, title, lock or mask. For existing pictures with a fixed `box`, do not use `offset`. Simpler stand-alone inline photos and movies also have dedicated block forms.
- The `wrap` option works on anchored runs and fixed art in word processing. Use `mode` of `around`, `above-below`, `automatic` or `none`, `fit` of `rectangle` or `contour` and `spacing` in points from 0 to 144. Optional image `alpha` is a fraction from 0 to 1. Confirm transparency behavior in the inspector. Anchored runs default to around, fixed objects to none. Margins, effects and narrow gaps can displace text unexpectedly.
- In the reader, `anchors[].offset` is the UTF-16 position of the attachment character. `anchors[].displacement` is in points on a floating item with `relative_codes:[0,0]`. The stored `box` may be stale after pagination. Use the PDF for the final position. Do not infer accessibility support from a stored description alone. Pages exposed the picture description and the shapes’ names in the Sketch test.

### Groups and layers

Use `kind:"group"` with a `box` on the page, optional `alt` or `locked` and `items` ordered back to front. Each child has a box **relative to the group**. Together they must span the declared group bounds. Include 2–256 ordinary unrotated shapes, text boxes, unmasked images or groups. Omit child page, rotation, lock, flip and title/caption options. Use up to eight levels. [Cycle](examples/Cycle.json) shows nested shapes and text. The reader gives `group_path` from outermost to innermost and, for untranslated axes without rotation, `containing_page` and `page_box`. Check all text frames in the exported PDF.

### Linked text boxes

Use `kind:"thread"` as a top-level drawing. Supply `blocks` or `text` with optional `style`, optional `locked`, and 1–256 `frames` in reading order. Each frame has `box`, optional `page` and optional `insets`, `alt`, `fill` or `effects`. Frames are fixed to pages in both document modes. Supply pages in ascending order and order frames on each page explicitly. Placeholders, populated second boxes and merges belong in Pages. Allow plenty of room to reflow and keep all frame rectangles free of other text.

```json
{"mode":"layout","sections":[{},{}],"objects":[
  {"kind":"thread","text":"First words in a story. More lines will continue in the next available frame.",
   "frames":[{"box":[72,90,138,36]},{"page":2,"box":[72,90,265,160]}]}
]}
```

`read` lists `threads` by object ID. Use its `storage_id` once for the whole story. Each frame reports `thread_position`, `thread_size` and `thread_storage_id`. The private `local_storage_id` keeps the empty frame available if detached. Never edit that private story. Reading order can differ from layer order. Check the final frame for overset text even if the entire text is visible to accessibility tools.

### Shapes and text boxes

Use `textbox`, `rectangle`, `ellipse`, `polygon`, `path`, `rounded`, `triangle`, `right_triangle`, `arrow`, `double_arrow`, `diamond`, `bubble`, `callout`, `star` or `regular_polygon`. Define `text` with optional `style` or use `blocks` for rich text (up to 1,000 paragraphs). Use `vertical` of `top`, `center` or `bottom` to align the text in its frame. Uniform `insets` range from 0 to 72 points. A textbox needs content. Default fill is transparent for a textbox and black for other shapes.

- A free polygon takes `points` in local coordinates from 0 to 1. A closed `path` starts at `[x,y]`, followed by line endpoints or cubic segments `[x1,y1,x2,y2,x,y]`. See [Afterlight](examples/Afterlight.json).
- Use `parameters` for `star` (`points` 3–15, `inner` 0.1–0.9), `regular_polygon` (`points` 3–12) or `rounded` (`radius` up to half the shorter dimension). Leave room for the tails of a callout or bubble.
- `fill` accepts a color, `null` or a gradient dictionary with `type` of `linear` or `radial`, optional `angle` and 2–12 `stops`. Stops require `color` and increasing `position` from 0 to 1 inclusive. Optional `midpoint` is 0.05–0.95 between adjacent stops.

### Paths, strokes and picture fills

Use `line`, `polyline` or `curve` for an open native path. Supply `points` in **absolute page points**, followed by the required `stroke` and optional `page`, `alt` or `locked`. Two endpoints give a straight line. A polyline adds straight endpoints. A curve must include at least one quadratic `[cx,cy,x,y]` or cubic `[c1x,c1y,c2x,c2y,x,y]` segment. Quadratics are stored as equivalent editable cubics because Pages 16 omitted quadratic segments in a mixed path test. The frame uses the extrema of the actual curve. A control handle may sit outside that frame. Leave room for the stroke and check bends and joins visually. See [Passage](examples/Passage.json) and [its two shape replacements](examples/StarRoute.patch.json). Use `endpoints` for a fixed stroke. A connection line attached to two shapes has its own native object type.

[Waymarks](examples/Waymarks.json) and its [Pages export](examples/Waymarks.pdf) show every measured standalone stroke. The width is in points from 0.1 to 36. Patterns are `solid`, `short`, `medium`, `long`, `rounded`, `chalk`, `feathered`, `calligraphy`, `dry_brush` and `pen`. Specify `start` or `end` relative to the order of the points. Choose `none`, `simple_arrow`, `filled_arrow`, `open_arrow`, `inverted_arrow`, `filled_circle`, `open_circle`, `filled_square`, `open_square`, `filled_diamond` or `line` (a bar). Leave seven stroke widths of margin for an endpoint and a span of six widths per tip. Tighter designs require checking the native rendering. Curves and polylines can be identified as Shape in the inspector.

```json
{"kind":"line","points":[[45,160],[567,160]],"stroke":{"width":1.5,"color":"#106758"},"endpoints":{"start":"filled_circle","end":"filled_arrow"}}
```

### Connection lines

For a live connection place two ordinary, unrotated, unlocked closed shapes directly on one page, with space between them. Add the connector later in the object list. `start` and `end` are **one-based positions among earlier fixed objects on that page**, in layer order, including any applied template instances. The reader and editor use actual object IDs. A connector requires two distinct targets. Grouped objects and text attachments need native handling.

```json
{"kind":"connector","start":1,"end":2,"route":"straight",
 "start_gap":4,"end_gap":6,"stroke":{"width":2,"color":"#006D68"},
 "endpoints":{"end":"filled_arrow"}}
```

Use `straight`, `curve` or `corner`. A curved link accepts an optional `bend` as a point in page coordinates at initial placement. Gaps are points from the corresponding shape edge. Pages calculates the route. Save and check every route for clipping and collisions after changing either target. The stored fallback frame can be unrelated to the visible connection. Avoid using it for collision detection. [LifeCycle](examples/LifeCycle.json) includes three arrows and a return loop. Its [move](evidence/roundtrips/LifeCycle.patch.json) changes two visible connection paths automatically.

### Closed paths and picture fills

Closed shape coordinates instead use a normalized 0–1 box. Independent contours are useful for cutouts. Check winding and the visible result before delivery. A compound shape is a single editable path. Boolean combinations of selected objects require Pages.

```json
{
  "kind":"compound",
  "box":[50,215,120,120],
  "fill":"#12746E",
  "contours":[
    [[0.5,0],[1,0.5],[0.5,1],[0,0.5]],
    [[0.5,0.26],[0.26,0.5],[0.5,0.74],[0.74,0.5]]
  ]
}
```

- A `compound` takes 2–64 closed contours, each beginning with a move, then line, quadratic or cubic segments. Closing is implicit.
- A `node_path` takes 1–64 closed contours. Each node is either `[x,y]` or an object such as `{"anchor":[0.5,0],"incoming":[0.2,0],"outgoing":[0.8,0],"node_code":3}`. Code 1 is the default and allows independent handles. For code 3 put the handles on opposite sides along a common line. An incoming handle shapes the segment arriving at this point. Its outgoing handle shapes the next segment. The reader reports local points. Normalize them by natural width and height before using as input.
- A single or double arrow shape accepts `parameters.handle` as two fractions. The first range is 0.05–0.95, limited to 0.48 for a double arrow. The second is 0.05–0.48. Bubbles and callouts accept a tip `tail:[x,y]` in relative units outside the box, a corner `radius` and the native `tail_size` parameter. Keep the tip on the page.
- A picture can fill an editable shape or text box. Use `"fill":{"type":"image","asset":"night","mode":"fill"}` with an explicit local image binding. The alternatives are `stretch` or `tile`. A tile may include `"tint":{"color":"#116B62","opacity":0.4}`. Optional `auxiliary_color` is the separately stored color in field 9. Its full role is unresolved. [Pattern](examples/Pattern.json) demonstrates all three modes. [MorningPattern](examples/MorningPattern.patch.json) replaces two fills with `--asset dawn=examples/Dawn.png`. Check the crop, repeat interval, tint and resizing natively. Use the Pages inspector for fitting and other effects.

### Pictures and effects

Bind local files explicitly with `--asset name=path`. Use PNG or JPEG. Use `{"image":"night","width":180,"alt":"Pale moth above leaves."}` as a block for a real inline picture. Include optional `caption`, `title`, `style` and `effects`. For a fixed image use `kind:"image"` and `asset:"night"` in an object. Match the natural aspect ratio. A non-destructive `mask` on an unrotated fixed image without title or caption takes a local `box` and a `shape`. See [Windows](examples/Windows.json) for all twelve shapes. Put mask parameters such as `radius` or `points` directly in the mask.

A matching adjusted native picture can be reused on the **same original bytes**. Add `adjustments` to a simple fixed or inline image. Supply an additional local `--asset photo=research/controls/134-image-adjustments.pages` for this example, and use `--asset night=examples/Moth.png` as the original picture.

```json
{
  "image": "night",
  "width": 312,
  "adjustments": {
    "asset": "photo",
    "object": 1732770,
    "source_sha256": "65c81d85f33428897bc48935059c6a175cb3af50851cda3ca1c4d0c92035f1a6",
    "parameters_sha256": "2984f8c2fd571997b532bb754f1a44e07bf358fa291f5c04fcc59be4a11a57ff"
  }
}
```

Use `summary` on the adjusted donor for its hash and `read --hash-media` for the donor object ID, parameter digest and original data. The hashes bind this operation to the intended rendering. To make a new adjustment, use the Image inspector in Pages, save and reopen a disposable copy, then use the resulting native image as donor. The command never recomputes an approximation or reuses a JPEG made for a different source. It transfers only the exact thumbnail if needed, native settings and adjusted renditions. Check the adjusted display and full-resolution original after reopening. An asset may include embedded camera or author metadata. Do not distribute those files without review.

Shapes and fixed pictures accept `angle` in inspector degrees (0–360), `flip_horizontal` and `locked`. The `effects` dictionary can hold `opacity` and `reflection` (0–1), `stroke` (`color`, `width` of 0.1–36 and optional `pattern` of `solid` or `medium`), and `shadow`. Shadow `type` is `drop`, `contact` or `curved` with `color`, `opacity` and integer `blur` of 0–100. Only a drop shadow accepts `angle` and `offset` up to 100. Use a null shadow or reflection to remove it where supported.

### 3D objects

Use `kind:"model3d"` and `source` with an `asset` key for a trusted, local Pages donor, the donor's `object` ID, the embedded USDZ's `sha256` and `rotation` as [X,Y,Z] degrees. Get these from `read DONOR.pages --hash-media`. Optional `alt` describes the object. The visible silhouette fits inside the requested `box` and is centered without stretching. The transparent square `render_box` may extend outside the page. Use `box` for `move` or proportional `frame` and allow for changes in visible size and origin when rotating. Review a fresh PDF for overlap.

The writer copies the self-contained model and a corresponding 4096 × 4096 PNG and contour from Pages. A donor must have the tested static signature and fit the resource limits. The package checks do not interpret USD directives. Use only trusted local models with no external dependencies. To use a new model or a fresh pose, insert the USDZ and set angles in a disposable Pages file first. See [the native procedure](NATIVE.md#3d-objects).

### Image galleries

A fixed gallery uses `kind:"gallery"`, `box` and `items`, with optional `page` or `title`. A flow block takes `gallery` instead of `items`, with optional `width`, `height`, `title` and paragraph `style`. Supply 1–24 local images larger than 256 pixels on their long edge. Each entry takes `asset`, optional `alt` and `caption`. Use `captions:"each"` (default, all captions required), `"shared"` (provide `shared`) or `"hidden"`. Both caption sets can be stored at once. Leave room above for the title and below for captions. Pages crops to fill a fixed shape. Match aspect ratios for uncut edges.

```json
{"gallery":[{"asset":"dusk","alt":"A moth on a dark background."},{"asset":"dawn","alt":"The moth at sunrise."}],"captions":"shared","shared":"The light changes.","width":400,"height":240}
```

Each slide remains independently selectable. The PDF shows the first slide. Verify other slides and their descriptions using the Gallery inspector. `read` exposes `gallery.slides` in order, including each item's `id`, `caption_id` and assets. The gallery's `shared_id` points to separate text. Use `replace` on actual caption text by storage ID. Keep unfilled prompts distinct.

### Movies and audio

Use `kind:"movie"`, `asset` and a fixed `box` matching the movie aspect ratio. A flow block uses `movie:"ASSET_KEY"` with optional `width` and `style`. Both take optional `title`, `caption`, `alt` and `playback`. A fixed `kind:"audio"` has an `asset`, a `point:[x,y]` for the playback control and optional `alt` and `playback`. Keep it at least 22 points from each page edge and clear of text. A PDF displays the poster but omits sound controls. Include useful equivalent text for readers of static exports.

```json
{"kind":"movie","asset":"motion","box":[48,200,516,290.25],"alt":"A shaded disk against the sky.","playback":{"start":0.5,"end":2.75,"poster":3.5,"volume":0,"repeat":"loop"}}
```

`start`, `end` and movie-only `poster` are seconds. Keep at least 0.05 seconds between trim points. A poster may lie outside the trimmed interval but must lie within the original movie. `volume` is 0–1. `repeat` is `none`, `loop` or, for movies, `back_and_forth`. Default playback is the whole native duration, volume 1, no repeat and frame zero. When guarding sound trims use the exact `read` value. A nominal four-second M4A may be shorter in Pages.

The direct subset is a self-contained H.264 MP4 with an optional following AAC track, or AAC in an M4A file. Inputs are limited to 64 MiB each, 200 MiB combined, one hour, 400,000 samples per track and nine million video pixels. Use simple enabled tracks, no transforms, no alternate languages, no external data references and a single media-data box. Other codecs, edit lists, rotations, protected media, streaming and remote movies need separate inspection. Native playback and codec checks require macOS. The CLI never plays a clip. `research/media.sh` can generate the local synthetic media into an unused folder with the installed Swift and ffmpeg tools.

### Charts

See the [chart authoring guide](CHARTS.md) for the native `format` dictionary, `legend_box`, guarded edits, rectangular and 3D axes, radar charts, rings and pie wedges, leader paths, fonts, colors and reference lines. [Canopy](examples/Canopy.json) uses a separate legend region and an explicit clearance check. Use a square frame for radar charts.

Use `kind:"chart"`, a `type` from [ChartBook](examples/ChartBook.json) and `grid` with `rows` (1–12 series names), `columns` (1–100 category names) and a rectangular `values` array of numeric rows. Keep values within ±10¹². Use a plot frame at least 130 × 105 with 38 points above and room beside it for the legend. Pie and donut need a square frame with one column and one nonnegative value per slice, including at least one positive value. For scatter start with an x row. For bubble follow it with y and positive area pairs. Mixed and two-axis types require multiple series. The optional top-level `chart_palette` supplies 1–6 solid colors. On an interactive chart `dataset` selects a zero-based category index. Check the selected view and every other dataset separately. Verify the legend, axis scales, individual marks and interactive datasets in Pages.

## Editing an existing document

Run `summary`, `read --hash-media`, `styles` and `check` on a verified baseline. A patch is `{"source_sha256":"…","operations":[…]}`. Always include the digest even where optional. Operations execute in order. Use current offsets after preceding changes or edit right to left. Copy the IDs and exact existing values from that file. Breaks, sheet insertion, duplication, removal and ordering, section splitting and section ordering require the source digest and their own separate patch. A storage ID is different from the ID of its owner. Use `"body"` as the primary storage shorthand.

| Operation | Additional keys and restrictions |
|---|---|
| `replace` | `storage,old,new` and optional `at`. One exact match inside one supported run. Refuses unsafe boundaries, attachments and ambiguous text. |
| `set_text` | `storage,old,new`. Replace a complete simple uniform story. Do not flatten a rich story to fit this operation. |
| `insert_before` | `storage,at,before,style,paragraphs`. Exact paragraph boundary, guarded leading text, existing paragraph style ID, list of plain paragraphs. |
| `list` | `storage,items` and optional `define`. Paragraph offsets, old states and desired states as in [Lists](#lists). |
| `named_list` | `id,name,scope:"document"` with `attributes` and/or `rename`. Requires `source_sha256`. Only simple registered custom definitions. Retains existing picture data. |
| `paragraph` | `storage,at,from,to`. Apply a named paragraph style by ID at a paragraph start. |
| `paragraph_format` | `storage,at,from,attributes`. Current paragraph style ID, exact paragraph start and one or more paragraph options. Creates a local override. Use `paragraph` with its original named parent to revert. |
| `named_style` | `id,name,scope:"document"` with `attributes` and/or `rename`. Requires `source_sha256`. Changes all uses, including inherited uses. Simple named character and paragraph styles only. Omit outline and shadow. Direct renaming is limited to definitions created here. [Example](evidence/roundtrips/Legend.patch.json) |
| `columns` | `storage:"body",at,end,from,columns` and optional `gap`. Exact start and exclusive end of a complete layout run, plus its current layout style ID. Follow the column rules above. [Example](evidence/roundtrips/Column.patch.json) |
| `thread` | `thread,storage,from,to`. Supply the thread ID, shared story ID, complete previous order and complete new order as frame ID arrays. For a new thread set `thread:null`, `from:[]` and give the first frame’s nonempty story ID. Only attach empty, independent boxes. Keep at least one original box on an existing thread. [Reorder](evidence/roundtrips/ReadingOrder.patch.json) |
| `thread_lock` | `thread,storage,from,to:true`. Give the complete ordered array of frame IDs as `from`. Check every frame. Use Pages for Unlock. Thread operations each need a separate patch. |
| `span` | `storage,old` and optional `at` with either a named character `style` ID or `attributes`. Start with plain unlinked text. |
| `link` | `storage,at,old,new`. Exact unique target URL at field start. |
| `bookmark` | `storage:"body",at,old`. Mark the specified unlinked text. Read its new bookmark `ref` before using it as a destination. |
| `link_range` | `storage:"body",at,old` and either `url` or `target` (bookmark object ID). Apply the built-in hyperlink style to plain text. |
| `retarget` | `storage:"body",at,old,from,to`. Match the entire jump label and supply both bookmark object IDs. |
| `unlink`, `remove_bookmark` | `storage:"body",at,old,object`. Exact full label and field object ID. Keep the text. First retarget or unlink all inbound links. These five range and target operations each require a separate patch. |
| `date`, `merge_field` | `storage,at,from,to`. Use ISO dates or recipient keys on an eligible field. |
| `insert_merge` | `storage:"body",at,old,key`. Replace a single plain slot with a standard recipient field. |
| `copy_merge` | Same as `insert_merge` plus `source` set to the ID of a matching field in this body. |
| `remove_merge` | `storage:"body",at,old,key,object,keep_text`. Keep the label as plain text or set `keep_text:false` to delete the label strictly within one ordinary run. Use `fill_field` to supply a replacement. All three range edits require `source_sha256` and a separate patch containing only these operations. |
| `fill_field` | `storage,at,key,old,new`. Use `placeholder` or the exact recipient property as `key`. Supply the displayed field, its UTF-16 start and a single nonempty value. A consumed tag cannot be filled twice. |
| `personalize` | `count,values`. Exact number of recipient tags in the document and a local mapping covering all their keys. All must be standard fields in the main story. One operation yields one editable local document. No address book access, imports or dispatch. Keep values private. |
| `template_name` | `template,old,new`. Use an existing layout master ID. Do not duplicate names, including case variants. |
| `page_settings` | `from,to` dictionaries with the same document options. Choose `hyphenate`, `show_ligatures` or `facing_pages` in a flow file. Resolve side-specific content first. |
| `section` | `section,from,to`. Section ID plus matching keys among `match_previous`, `different_sides`, `hide_first`, `start_on` and `start_at`. |
| `page_format` | `storage,at,from,to`. Select an actual page or total field by start offset. See [Folios](examples/Folios.patch.json). |
| `add_note` | `storage,at,after,text` for a new native note and marker |
| `move_note` | `storage,at,note,to,after` to change the anchor only |
| `remove_note` | `storage,at,note,old` for a complete plain note with exclusive ownership |
| `notes` | `from,to` with matching sets of settings. For conversion to or from terminal document endnotes use Pages. |
| `break` | `storage:"body",at,from,to`. UTF-16 offset. Change between `none`, `paragraph`, `page` or `column`, with a page or column break on one side. Use `none` to insert at a boundary or remove the entire break. A column break requires multiple columns. |
| `section_order` | `from,to` as arrays of all section IDs in the current and desired order. Horizontal word processing, no fixed or anchored objects, document endnotes or empty sections. Allows independent running matter, or uniform inheritance if the first section stays first. Verify side starts, numbering and list continuation. |
| `section_copy` | `section,after,name`. Copy text and formatting without attachments, notes, fields or bookmarks. Use the preceding section ID or 0. |
| `section_split` | `section,at,name`. Replace an existing paragraph, column or page break with a section break at its exact UTF-16 offset. Splitting and copying require simple sections without spreads or running matter. |
| `page_order` | `from` and `to` are the complete ordered arrays of numeric section IDs, one per layout page. The latter is a permutation. |
| `layout_insert` | `after,template,name` with optional solid `background`. Supply the existing template ID. Use the ID of the preceding layout section or 0 to insert at the front. |
| `layout_copy` | `after,section,name`. Copy the specified layout section as independent objects. Like insertion, supports ordinary unlocked text boxes, whole-box prompts, shapes and unmasked embedded stills with wrap set to None. Styles and image bytes remain shared. |
| `layout_remove_blank` | `section,name` of one completely blank layout page. It must have a blank template, empty running stories, no drawing layer or background and no history. Always leave one sheet. |
| `document_mode` | Standalone patch with source SHA-256, `from` and `to` set to the two different values `layout` and `flow`, plus `pages` with the current count. Limited to an empty body, original Blank master, one section per page, and fixed, unwrapped text boxes, images or shapes. The reverse requires preserved layout template links. Use Pages for populated stories, fields, active headers and footers or custom templates. Conversion can remove text and inline objects. |
| `page_size` | Separate patch. Supply `from` with `paper` (the raw tag, e.g. `na-letter`), `orientation` and `size` from the reader. Use `to` with a creation `paper` and `orientation`. Changes sheet dimensions without scaling objects. Complex placements, locked or rotated objects, labels and narrow columns may require native resizing. Check line wrapping, pagination and every fixed frame after the change. |
| `running` | `storage,scope,from,to` taken from `python3 -m pages_lab running INPUT.pages`. Supply all inheriting section IDs from the owning section in `scope` and the current and desired template strings. Accepts `{page}` and `{pages}`, optional `number_format` and named paragraph `style` ID. Empty text clears this slot. Use primary variant 25 or active left-side variant 24. Active first-page variant 23 is experimental on non-facing flow sections. |
| `running_enabled` | `from,to` dictionaries with `header` and/or `footer` Booleans. Enable before filling. Clearing every affected slot is necessary before disabling. Both running operations use a patch with only running operations and a source digest. |
| `margins` | `from,to` dictionaries with the same selected margin keys. |
| `background` | `section,from,to` for a simple section fill. A missing fill is `null`. |
| `cell` | `object,row,column,old,new`. Existing same-kind scalar cell in the supported grid. Rejects caches or dependencies that cannot be safely rebuilt. |
| `cell_style` | `object,range,from,to`. Change complete cell-local overrides without changing the parent style. |
| `cell_rules` | `object,range,from,to`. Supply `source_sha256`. Change a whole matching group or install the first. |
| `custom_format`, `remove_custom_format` | `from,uses` with `to` for a change. See [the shared definition procedure](#custom-number-date-and-text-formats). Keep either operation alone with a source fingerprint. |
| `cell_format` | `object,range,from,to`. Match the previous format by A1 rectangle and write only an appropriate format for that type. [Three changes](evidence/roundtrips/Retained.patch.json) |
| `cell_convert` | `object,items`. Convert explicit text literals into date or duration values. See [typed cells](#cell-values-and-display-formats). |
| `formula` | `object,row,column,old,new`. Exact existing [expression](#formulas) and replacement, both with a leading `=`. Supported dependent caches are rebuilt for `cell` edits too. See [NewRange](examples/NewRange.patch.json) and [Recalculated](examples/Recalculated.patch.json) for Functions. |
| `chart_format` | `object,from,to`. Separate operation on one measured plot. Supply the requested old and new properties. See [worked example](CHARTS.md#change-a-chart-without-replacing-it). |
| `chart_type` | `object,from,to` with measured type names. Preserve size, original grid and identities. Convert among 19 category types, within compatible scatter and bubble layouts, or between a donut and 3D pie with matching defaults. Start at dataset 0. Apple may choose a different plot frame on conversion. |
| `chart_frame` | `object,from,to` with complete current and desired plot frames in page points. Fixed, unrotated, unlabeled charts only. Retain the existing horizontal legend offset and gap above the plot. |
| `chart_legend` | `object,from,to` with `[x,y,width,height]` in points relative to the plot **center**. Check the title, legend, axes and neighboring objects after layout. |
| `chart_dataset` | `object,from,to`. Zero-based dataset index in an interactive row-oriented chart. |
| `chart_extend` | `object,type,from,to`. Supply both complete grids to append categories or series to a simple category chart. Existing labels, numbers and identities must remain. |
| `chart_palette` | `scope:"document"`, `from,to`. Supply matching dictionaries keyed `"1"` through `"6"` containing opaque RGB colors. Affects every chart using the verified shared theme. Requires `source_sha256` and its own patch. |
| `chart` | `object,type,from,to`. Provide complete old and new grids of identical dimensions for the same chart type. |
| `layers` | `page,from,to`. Give the entire fixed page order twice, back to front. [Shade](evidence/roundtrips/Shade.patch.json) swaps two ovals. |
| `group`, `ungroup` | In page layout use `page,objects` with adjacent IDs from back to front, or `page,object,children` with a simple outer group and its ordered children. See [Join](evidence/roundtrips/Join.patch.json) and [Split](evidence/roundtrips/Split.patch.json). Keep these and `layers` alone in the patch. Retain template-bound, locked, described or complex groups in Pages. |
| `arrange` | `page,objects,from,method` with the selected IDs and corresponding full current boxes. Align `left`, `center`, `right`, `top`, `middle` or `bottom` within the selection, or a single object against a layout page. To space centers, use `horizontal` or `vertical` with at least three IDs in increasing center order. [Spacing](evidence/roundtrips/Spacing.patch.json) uses `line` with explicit ordered endpoints and intermediate IDs. Inspect overlaps. |
| `wrap` | `object,from,to` with matching dictionaries of changed wrap properties. Switch floating and fixed modes only within their current placement. |
| `anchor_offset` | `object,from,to` with old and new [x,y] displacement in a body anchor. Verify the actual position after text reflows. |
| `insert_equation` | `storage:"body",old,to` and optional `at`. Replace a unique plain slot with a native equation. Bind the rendering as described in [Equations](EQUATIONS.md#edit-a-copy). Use a separate patch with `source_sha256`. |
| `equation` | `object,from,to`. Guard the markup and rendering digest, then bind a native equation. Optional `inline:true` can also return an anchored expression to inline. Use a separate patch with `source_sha256`. |
| `placement` | `object,from,to` between `inline` and a floating wrap mode on a body attachment. Moving back into the floating layer puts the item in front. |
| `attach` | `object,page,at,before,offset` inserts a marker at an interior UTF-16 index of an ordinary body paragraph. Match `before` to text immediately following the insertion point and give `offset` as [x,y]. |
| `detach` | `object,page,at,to` removes a plain frontmost anchor at the expected UTF-16 position and fixes the object on page 1 at `to:[x,y]`. Use `attach`, `detach` or `placement` in its own patch. |
| `move`, `frame` | `object,from,to`. Use coordinate pairs or full boxes respectively for eligible fixed objects. |
| `fill` | `object,from,to` for a simple solid shape. |
| `alt` | `object,old,new` for an eligible accessibility description. |
| `image` | `object,sha256,asset`. Replace an unshared original using the same format and pixel dimensions. Use Pages for adjusted or multirendition pictures. Experimental `isolate:true` gives one shared instance its own image reference. Use a single operation with a source digest. |
| `pose` | `object,from,source`. Give the old three angles and an independently rendered view of the **same** USDZ. [Stone](evidence/roundtrips/Stone.patch.json) uses `--asset other=research/controls/217-model-xyz.pages`. |
| `gallery` | `object,from,to`. Match `order` (full arrays of slide IDs) or `captions` (mode), or both. Reordering preserves every caption and resource. See [Gallery](evidence/roundtrips/Gallery.patch.json). |
| `gallery_insert`, `gallery_remove`, `gallery_image` | Experimental. One operation per source digest. Give `object`, all current slide IDs in `order` and one-based `position`. Insert an `item` with bound `asset`, `caption` and optional `alt`. Remove with `expected` containing `id`, `caption`, `alt` and image `sha256`. Replace with `id`, `sha256` and `asset`. Check all slides in the inspector. |
| `gallery_alt` | `object,item,old,new`. Use the gallery ID, one unshared slide ID, the old description or `null` and new text. |
| `playback` | `object,from,to`. Supply matching dictionaries of supported settings, including their old values. Changing a poster rebuilds the frame from the actual movie and requires an unshared poster. See [Motion](evidence/roundtrips/Motion.patch.json). |
| `clip` | `object,sha256,asset`. Replace an unshared movie or audio clip of the same track structure, timing, orientation and dimensions. Retains playback settings and regenerates the poster. [Mirror](examples/Mirror.patch.json) edits Motion with `--asset mirror=examples/Mirror.mp4 --asset echo=examples/Echo.m4a`. |
| `reshape` | `object,from,to` with source digest, current `path_sha256` and a new closed geometry specification, omitting the box. Preserve an ordinary unwrapped, unrotated empty shape’s frame and style. |
| `line_points` | `object,from,to` with source digest, current `path_sha256` and a new `kind` and absolute `points`. Retains verified stroke and end styles. Use a simple fixed path on one page. |
| `connection` | `object,from,to` with current and new `route`, `start_gap` or `end_gap`. A request for `route` of `curve` can include a new `bend` in `to`. Use a source digest. A route change initializes native routing geometry. Check it visually. [Bend](evidence/diagnostics/Bend.patch.json) works from control 961. |
| `line_style` | `object,from,to`. Match the changed keys in `line_style`, including `start`, `end`, `color`, `width` or `pattern`. Use one operation, a source digest and an untransformed fixed stroke. Specify width explicitly when imitating a Pages brush change. See [PenLine](evidence/roundtrips/PenLine.patch.json). |
| `appearance` | `object,style,sha256` with `fill` and/or `effects`. Guard the actual style payload. |
| `transform` | `object,from,to`. Supply current `angle` and `flip_horizontal` and desired changes. |
| `lock` | `object,from,to` with booleans. Locked artwork refuses other changes. |
| `image_adjustments` | `object,from,to`. Require outer `source_sha256`. Supply current `parameters_sha256` or `null`, then a matching `adjustments` donor object or `"reset"`. Retires only the sole-owned adjusted JPEG pair. Original bytes and thumbnail stay intact. |
| `mask` | `object,from,to` with current mask digest or `null` and a new mask or `"reset"`. |

See [Edition](examples/Edition.patch.json) for Garden (`--asset dawn=examples/Dawn.png`), [Study](examples/Study.patch.json) for Atlas, [FirstLight](examples/FirstLight.patch.json) for Afterlight, [Reframe](examples/Reframe.patch.json) for Windows and [Footnotes](examples/Footnotes.patch.json) for Sections. A successful comparison establishes the modeled transaction. Confirm native rendering and editability independently.

