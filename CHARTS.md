# Native chart authoring and verification

Pages stores real chart data, style assignments, per-series settings and editable geometry. Keep all four. Start with the [chart gallery](examples/ChartBook.json) for 26 types and the [authoring reference](AUTHORING.md#charts) for data requirements. The examples in this guide work on the measured Blank theme. Use the Apple Pages inspector on a separate copy for other themes, stacked family settings, textures, custom numeric formats, data-editor orientation, downsampling or other controls without a measured direct path.

## Create a native chart

The following commands create and replay a chart with a real data grid, two series, text styles, custom marker symbols and a separate legend. Use a new work directory.

```sh
cd "$HOME/Pages Format Lab"
umask 077
result="$(mktemp -d "$HOME/Pages-Chart.XXXXXXXX")"
python3 -m pages_lab create examples/Canopy.json "$result/Canopy.pages"
python3 -m pages_lab check "$result/Canopy.pages" --spec examples/Canopy.json
python3 -m pages_lab stage "$result/Canopy.pages" "$result/live"
```

Open only `live/Work.pages` with the [native procedure](NATIVE.md). Verify the series values and labels in Edit Chart Data. Export a new PDF to `live/Work.pdf` before changing anything.

```sh
python3 -m pages_lab proof "$result/Canopy.pages" "$result/live/Work.pdf" \
  --expect examples/Canopy.proof.json --render "$result/pages" --scale 2
python3 -m pages_lab snapshot "$result/Canopy.pages" "$result/live" --verify
```

Use `box` for the plot in page points. The optional `legend_box` is a list of four point values giving left and top relative to the **plot center**, then width and height. The legend needs at least 72 × 10 points. Allow room for title, labels, leader lines, markers, perspective and shadows beyond the plot. Inspect the exported page. A chart can fit its plot frame while overprinting a nearby label.

## Change a chart without replacing it

Look up the object ID, grid, chart type and `chart.format` in `read`. Use a separate `chart_format` operation with `object`, `from` and `to`. The patch must include the baseline SHA-256. Use one-based string keys for rows, or use `all` only when the requested prior properties agree. Supply each requested old property. Fills, lists and complete reference-line definitions are atomic. Use the *current* values for the old color and number representation. The API below builds the old values from a verified local file. Review the generated patch before using it.

```python
from pathlib import Path
from pages_lab.archive import Document, write_new
from pages_lab.chart_format import sample
from pages_lab.read import project
from pages_lab.snapshot import fingerprint
from pages_lab.util import dump

base = Path('examples/Canopy.pages')
with Document(base) as doc:
    record, = doc.of_kind(5021)
    chart = project(doc)['objects'][record.oid]['chart']
    assert chart['type'] == 'radar'
    target = {'grid_shape': 'straight', 'series': {'2': {'symbol': 'square'}}}
    operation = {'op': 'chart_format', 'object': record.oid,
                 'from': sample(chart['format'], target), 'to': target}
write_new(Path('CanopyChange.json'), dump({
    'source_sha256': fingerprint(base)['sha256'], 'operations': [operation]}))
```

```sh
python3 -m pages_lab edit examples/Canopy.pages CanopyChange.json CanopyChange.pages
python3 -m pages_lab compare examples/Canopy.pages CanopyChange.pages --patch CanopyChange.json
```

For data edits, use `chart` with the full old and new grid. See [ReferenceChange](evidence/diagnostics/ReferenceChange.patch.json). The median, minimum and maximum update when data changes. For a style edit, preserve every numeric cell, label, row ID and column ID. Compare the actual grid and every active role after a native save. Never infer that a chart is editable from the PDF alone.

The patch example above ran successfully against the archived Canopy document. The direct edit and record-by-record replay checked 625 records and seven logical streams. Export a fresh PDF in Pages to inspect this new variant. [Native inspector actions](NATIVE.md#chart-inspector) describe the controls and the validation required for other edits.

## Supported format keys

These keys live inside the chart object's `format` on creation and under `to` in an edit. This table covers direct styling tested against Pages 16.0. Values of angle are degrees. Values of gap, radius, depth, distance and separation are percentages. Ordinary opacity and gradient stop positions are fractions from 0 to 1.

| Family | Controls and boundaries | Sample |
|---|---|---|
| All six measured families | `show_title`, `title`, `legend` and `text`. Supply a supported PostScript `face` and a `sizes` mapping keyed by the original size, such as `{"10":11,"12":13.3}`. Sizes are 5–96 pt. Use the existing printed size as the old value. | [Rings](examples/Rings.json) |
| Column | `border`, `background`, `corner_radius`, `outside_corners`, `column_gap` up to 100 and `group_gap` up to 150. The axes, references and series options below apply. | [Herbs](examples/Herbs.json), [GrowthTrend](examples/GrowthTrend.json) |
| Line | Border, background, axes, references and series. `shadow.mode` accepts `on` or `none`. Add `symbol`, `symbol_size` and `line` per series. | [Evenings](examples/Evenings.json), [LogChart](evidence/diagnostics/LogChart.json) |
| Donut | `inner_radius` from 10 to 90, `title_position` set to `center` or `top`, and the ring and pie options below. | [Rings](examples/Rings.json) |
| Pie | Ring and pie options, `separation`, individual fills and borders, local `color_set` and a full `preset` assignment. | [HerbVisits](examples/HerbVisits.json) |
| 3D column | `column_gap`, `group_gap`, `scene`, `shadow`, numeric labels, selected `value_axis` and `category_axis` options. | [Volumes](examples/Volumes.json), [DepthControl](evidence/diagnostics/DepthControl.json) |
| Radar | `rotation`, `grid_shape`, border, background, radial and numeric axes, marker and connection styles, numeric labels. | [Canopy](examples/Canopy.json) |

For a solid color use `#RRGGBB` or an exact sRGB triple. For background and pie fills use `null` for none or a gradient with `type` of `linear` or `radial`, `angle`, `advanced` and a `stops` array. Each stop has `position`, `color` and optional `midpoint`. A pie wedge also accepts `{"type":"solid","color":"#006D68","opacity":0.8}`. A supported stroke uses `visible` where available, `width` in points, `color` and `pattern` of `solid`, `short`, `medium`, `long` or `dot`. Unrecognized gradients, brush strokes or inherited custom objects must stay intact.

### Axes, series and live reference lines

- For column and line charts, use `value_axis` with numeric `minimum`, `maximum` or `null` for automatic. Use `scale` of `linear` or `logarithmic`. Supply `major_steps` and `minor_steps`, or `decades` for log. Use strictly positive values and limits on log plots. Other options are `show_title`, `title`, `line`, `show_minimum`, `major_grid`, `minor_grid`, `major_shadow` and `ticks` of `none`, `inside`, `center` or `outside`. Numeric display supports `decimals`, `negative` of `minus` or `parentheses`, `thousands_separator`, `prefix` and `suffix`.
- Use `category_axis` with `show_title`, `title`, `line`, `series_names`, `angle` of 0, 45, 90, 270 or 315, or `interval` with 0 for auto-fit. For other chart families use only the subset indicated below.
- A `series` entry can specify `labels` with `visible`, `position`, `auto_fit`, `format`, `decimals` (null for automatic), `thousands_separator`, `prefix` and `suffix`. Use `number`, `currency` (USD), `percentage`, `fraction` or `scientific`. Fraction labels have their own denominator and no decimal places. A label position on a column is `outside`, `top`, `middle` or `bottom`. A line or radar chart uses `center`, `above`, `below`, `left`, `right` and combinations such as `above_right` or `below_left`.
- Lines and radar series use `line` of `straight` or `curved`. Available `symbol` values are `none`, `circle`, `triangle`, `inverted_triangle`, `square` and `diamond`. Set `symbol_size` to null for automatic or a value from 1 to 64 on a visible marker.
- Column and line charts support `trendline` with `type` of `linear`, `logarithmic`, `polynomial`, `power`, `exponential`, `moving_average` or `none`. Use `order` only for polynomials and `period` only for moving averages. Both start at 2 and must be below the observation count. Maximum order is 6. Supply `name`, `show_name`, `equation` and `r_squared` as needed. Moving averages hide the last two. Power and exponential fits need positive observations. A successful graph comparison alone says nothing about statistical suitability.
- Set `error_bars.direction` to `positive`, `negative`, `both` or `none`. The `calculation` is `fixed`, `percentage`, `standard_deviation` or `standard_error`. Supply the matching `fixed`, `percentage` or `deviations` value where applicable. Check `auto_fit` and that the caps do not disappear at a manual axis limit.
- Use an ordered `references` array with up to five entries. Existing entries retain their type and order. Append new statistical types only once each. A full entry has `type` of `minimum`, `maximum`, `average`, `median` or `custom`, `name`, `show_name`, `show_value` and a numeric `value` for custom lines only. Remove or reorder references in Pages. See the [measured patch](evidence/roundtrips/CurvePlot.patch.json).

### Pie and ring options

Use `rotation` from 0 to 359, `leader_type` set to `straight` or `angled` and `segments` keyed like `series`. Set `names`, `values`, `distance` from 0 to 150, numeric format options or `leader`. For each leader choose a stroke and optionally `left_end` or `right_end`. The supported ends are `none`, `simple_arrow`, `filled_circle`, `filled_diamond`, `open_arrow`, `filled_arrow`, `filled_square`, `open_square`, `open_circle`, `inverted_arrow` and `line`. Check the direction on the page. Use a plot `shadow` with `mode` of `none`, `individual` or `grouped` and optional `angle`, `blur`, `offset`, `color` and `opacity` when enabled. Changing from a mixed set of wedge shadows to a group needs native review.

For a pie, a segment also accepts `fill`, `border`, a boolean `shadow` and whole-percent `separation`. On creation, the box specifies the final outer frame. On an existing pie, changing the maximum separation resizes around the center and can round the recovered radius down. Even a return to zero may produce a smaller plot. Work directly only on fixed square pies without rotation of the object itself or attached captions or object titles. Review legend spacing after the change.

A pie `color_set` changes up to six wedge colors while retaining the remaining style settings. It requires one to six wedges and a measured set of prior fills. The choices are Blue Green, Spectrum, Classic, Showroom, Blue, Green, Jade, Blue Violet, Gray, Brown, Earth Tone and Mid Century. A `preset` from 1 through 6 **resets local styling**, including shadows, line ends, fills and local typography. Apply that reset only when intended, as a separate edit. Instance settings such as angle and numeric labels can survive this reset. `last_color_set` records history and may differ from the active colors. A document-level `chart_palette` affects shared definitions. Keep it separate from a preset reset.

### 3D columns and radar

For `3d-column`, `scene` takes `x` (−90 to 90), `y` (−180 to 180), `shape` of `rectangle` or `cylinder` and `lighting` of Soft Light, Soft Fill, Medium Center, Default, Medium Right, Medium Left or Glossy. Set `depth` from 0 to 100 only for rectangular columns. Direct depth changes preserve the specified drawing frame. The Pages slider also refits the frame and can shift dimensions fractionally. Use the slider if exact native auto-fit is required. The 3D `shadow` accepts `mode` of `on` or `none`, `angle`, `blur` and `opacity`. Offset is disabled in the measured inspector. Both axes have a title and grid. Value controls include minimum, maximum, scale, decades, major steps, minimum visibility and numeric display. Category controls include series names and interval. Use numeric labels without auto-fit. Exported 3D plots can be rasterized by Pages inside a PDF. Confirm editability, data and values in the native file.

Use a **square** radar plot. The observed legacy wide frame rendered as a left-aligned square. With `grid_shape` choose `curved` or `straight` independently of each series line. `appearance` per series accepts `fill`, `stroke` or `both`. For category labels use `distance` and `angle`, with `parallel` and `perpendicular` in addition to fixed angles. Use `radial_lines` for the stroke, `extend` for the outer spokes, `shadow`, `ticks` and `interval`. A hidden stroke retains its pattern. Showing it again sets the measured black 1 pt solid default unless a replacement is specified. The radar value axis omits conventional title controls. Check `clearance` in the proof plan, especially where a top category meets the legend.

## Evidence

[The measured changes](research/chart_format_checks.py) enumerate each direct setting, baseline and independent Pages save. [Verification](VERIFY.md#chart-comparisons) distinguishes exact active-record comparisons, native automatic layout, plotted values and visual checks. Some family combinations share field definitions. An available parameter is not evidence that every combination of data and controls has been rendered.

