# Practical authoring notes (v1 beta)

A successful Grok Bot beta session reported that the core workflow (doctor, create, check, stage, proof, and native Pages PDF export) worked. The initial constraints were identified in real authoring and reproduced against the direct writer. The caption fixes below have now been verified in native Pages, including a saved and reopened independent edit. Other safeguards are **writer boundaries**, not claims that Apple Pages itself cannot express the feature.

## Tables and captions

Native captions are now supported on **multiple tables with header cells** (up to eight tables using the existing table-authoring limits). A native caption has its own editable text and exact table owner. For example, two blocks can each specify `"caption": "Table 1. First count."` or `"caption": "Table 2. Second count."`; the writer constructs separate native captions. This was opened in Pages, the second caption edited independently, then saved, closed, reopened and exported to PDF. Mixed captioned and uncaptioned tables are supported. The existing guard for headerless table captions remains; use a native app edit on a staged duplicate if one is essential.

The alternative of putting a separate editable styled legend paragraph after each table remains useful when you want custom typography or need a headerless table. It remains native text; it is not attached as an object caption.

For example, this complete plan creates two tables and two ordinary legend paragraphs:

```json
{
  "styles": {
    "Table Legend": {
      "base": "Caption",
      "font": "Baskerville",
      "size": 12,
      "bold": false,
      "italic": true,
      "caps": "normal"
    }
  },
  "sections": [
    {
      "blocks": [
        {"table": [["Metric", "Value"], ["Count", 2]], "width": 300},
        {"text": "Table 1. First count.", "style": "Table Legend"},
        {"table": [["Metric", "Value"], ["Count", 3]], "width": 300},
        {"text": "Table 2. Second count.", "style": "Table Legend"}
      ]
    }
  ]
}
```

## Styles and object-caption text

Built-in style names are reserved, case-insensitively. Do not declare a new style named `Caption`, `Body`, `Title` or another existing name. Choose a descriptive new name and, if appropriate, set its `base` to a built-in. The stock Caption style can display small caps; explicitly set `"caps": "normal"` in the custom style and set other inherited attributes (such as bold) deliberately. The example above does this. Do not conflate a body paragraph's Caption style with an actual object's Object Caption.

The direct writer now accepts U+2028 soft line breaks in attached table and image/object captions, e.g. `"caption": "First line\u2028Second line"`. LF paragraph breaks, multi-line object titles, and control characters remain rejected; use ordinary styled paragraphs for separate paragraph formatting or enter the text natively on a copy. A real two-line native table caption and two-line image caption rendered in Pages and survived a native save/reopen. Confirm the actual text layout in a native PDF; never flatten the legend to artwork.

## Flowing text, fixed objects and pagination

The direct writer allows fixed-page objects only on pages guaranteed by explicit section or page breaks. A text block with `"break_before": "page"` creates an explicit new page; overflowing text is not proof that a target page exists. The writer does not predict the full native typesetting engine.

A heading with `keep_with_next` can carry an inline chart, image or caption to the next page. Reserve vertical space for labels and captions, test a reduced width (350 pt worked in one reported layout, but is not a universal magic number), and check that the heading and figure are together in a freshly exported PDF. If the page must be deterministic, use a fixed page-layout document. Always check that each required page and text frame exists and that all source text rendered; a structurally valid file is not a visual proof.

The caption fix replaces only proven empty caption markers, respects distinct table ownership and preserves the existing guard for headerless tables and unmodeled layouts. Reserved style names and page guarantees now have actionable error messages; they are intentionally not silently overridden.
