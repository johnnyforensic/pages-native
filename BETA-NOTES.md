# Practical authoring notes (v1 beta)

A successful Grok Bot beta session reported that the core workflow (doctor, create, check, stage, proof, and native Pages PDF export) worked. The following constraints were identified in real authoring and reproduced against the direct writer on the development Mac. They are **writer boundaries**, not a claim that Apple Pages itself cannot express the feature.

## Tables and captions

The direct writer supports a native object caption only for **one** table that has header cells. Multiple tables, or one headerless table, require a different native seed and deliberately reject native table captions. Do not remove the guard or silently discard a caption. For a multi-table document, put a separate editable styled paragraph immediately after each table. It remains native text; it is not attached as a native object caption. If a true caption association is essential, use Pages' native Add Caption action on a staged duplicate after direct creation, then save, reopen and verify the owner and export.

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

Image/object-caption content supplied to the writer is plain single-line text. Both LF and U+2028 soft line breaks are rejected intentionally. To make a multi-line legend, place separate styled blocks below the image, or use a soft break within an ordinary paragraph's text, with the matching image asset explicitly bound. Use native Pages on a copy if true attached multi-line caption semantics are essential. Confirm the actual text layout in a native PDF; never flatten the legend to artwork.

## Flowing text, fixed objects and pagination

The direct writer allows fixed-page objects only on pages guaranteed by explicit section or page breaks. A text block with `"break_before": "page"` creates an explicit new page; overflowing text is not proof that a target page exists. The writer does not predict the full native typesetting engine.

A heading with `keep_with_next` can carry an inline chart, image or caption to the next page. Reserve vertical space for labels and captions, test a reduced width (350 pt worked in one reported layout, but is not a universal magic number), and check that the heading and figure are together in a freshly exported PDF. If the page must be deterministic, use a fixed page-layout document. Always check that each required page and text frame exists and that all source text rendered; a structurally valid file is not a visual proof.

These notes describe the existing constraints and tested direct workarounds; no safety guard has been removed.
