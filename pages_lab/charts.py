# SPDX-License-Identifier: MPL-2.0
"""Native Pages charts. Verified codes come from the 26 saved conversion controls.

The chart editor grid and the plotted series are deliberately separate concepts.
A conversion can leave additional, unplotted cells in the native grid.
"""
from __future__ import annotations
from hashlib import sha256
from pathlib import Path
import math

from .archive import Document
from .graph import CONTROLS, fresh_uuid
from .util import load, fields, string, enum, num, require
from .wire import Message, FormatError, field, ref, scalar

CATALOG = load(Path(__file__).with_name('chart_controls.json'))
KINDS = {k: v[0] for k, v in CATALOG.items() if not k.endswith('-next')}
BY_CODE = {code: k for k, code in KINDS.items()}


def control(kind):
    enum(kind, KINDS)
    p = CONTROLS / 'charts' / (kind + '.pages')
    require(not p.is_symlink() and sha256(p.read_bytes()).hexdigest() == CATALOG[kind][1],
            'chart reference changed')
    return Document(p)


def read_data(data):
    rows = [s.decode('utf8') for s in data.all(1)]
    columns = [s.decode('utf8') for s in data.all(2)]
    values = []
    for r in map(Message, data.all(3)):
        row = []
        for v in map(Message, r.all(1)):
            if not v.fields:
                row.append(None)
            else:
                require(len(v.fields) == 1 and v.fields[0].n == 1 and v.fields[0].wire == 1,
                        'chart uses a non-numeric value')
                val = scalar(v.get(1))
                require(math.isfinite(val), 'chart includes an invalid or empty value')
                row.append(val)
        values.append(row)
    return dict(rows=rows, columns=columns, values=values)


def chart_model(d, m):
    q = m.sub(10000)
    kind = BY_CODE.get(q.get(1), 'unknown')
    result = dict(type=kind, code=q.get(1), data_orientation_code=q.get(5),
                  style_id=q.rid(4), interactive=kind.startswith('interactive-'))
    from .read import color, frame_of
    if kind=='radar':
        # Even when an archive holds a wide rectangle, Pages renders the
        # radar within the upper-left square. Do not assume it is centered.
        box=frame_of(m.sub(1))
        if box and box[2]>box[3]+.01:
            result['layout_note']='Pages uses the left square of a wide radar frame. Recheck legend and axis margins.'
            result['radar_square']=[box[0],box[1],box[3],box[3]]
    if q.get(3):
        result['legend_relative_box'] = frame_of(Message().put(1,q.sub(3)))
    result['palette'] = [color(d.body(i).sub(10000, 6, 1)) for i in q.refs(17)
                         if i in d.objects and d.objects[i].kind == 5028]
    if result['interactive']:
        result['dataset_index'] = q.get(10021, 0)
    try:
        require(q.get(7), 'no embedded chart grid')
        result['grid'] = read_data(q.sub(7))
    except (ValueError, TypeError) as error:
        result['grid_unavailable'] = str(error)
    if q.rid(10) in d.objects and d.objects[q.rid(10)].kind == 5023:
        props = d.body(q.rid(10)).sub(10000)
        result['settings_id'] = q.rid(10)
        result['title_text'] = props.string(23)
        result['options'] = {str(i): props.get(i) for i in (20, 21, 22, 24, 25) if props.get(i) is not None}
    from .chart_format import describe
    try:
        result['format']=describe(d,q,kind)
    except (ValueError,KeyError,TypeError,IndexError,AttributeError):
        result['format_unavailable']='unsupported chart family, style or settings'
    return result


def grid(value):
    keys = {'rows', 'columns', 'values'}
    fields(value, keys, keys)
    rows, columns, values = (value[k] for k in ('rows', 'columns', 'values'))
    require(all(isinstance(k, list) for k in (rows, columns, values)), 'chart needs three arrays')
    require(1 <= len(rows) <= 12 and 1 <= len(columns) <= 100 and len(values) == len(rows),
            'provide 1 to 12 chart rows and 1 to 100 columns')
    for name in rows + columns:
        string(name, limit=128)
    for row in values:
        require(isinstance(row, list) and len(row) == len(columns), 'chart grid must be rectangular')
        for v in row:
            num(v, -1e12, 1e12)
    return value


def write_grid(data, new, *, creating=False):
    g = grid(new)
    old = read_data(data)
    require({f.n for f in data.fields} == {1, 2, 3, 4} and len(data.all(4)) == 1,
            'external or nonstandard chart grid')
    if not creating:
        require(len(g['rows']) == len(old['rows']) and len(g['columns']) == len(old['columns']),
                'a chart edit must retain grid dimensions')
        grid(old)
        require(old != g, 'chart unchanged')
    encoded = []
    for i, values in enumerate(g['values']):
        if creating:
            row = Message()
            cells = [field(1, v, 1) for v in values]
        else:
            row = Message(data.all(3)[i])
            cells = [Message(cell).put(1, v, 1) for cell, v in zip(row.all(1), values, strict=True)]
        encoded.append(row.replace(1, cells, 2))
    data = data.replace(1, g['rows']).replace(2, g['columns']).replace(3, encoded)
    if creating:
        ids = Message()
        for i, role in enumerate(('rows', 'columns'), 1):
            ids = ids.replace(i, [field(1, fresh_uuid()) + field(2, j) for j in range(len(g[role]))])
        data = data.put(4, ids)
    return data


def normalized_chart(m, validate, original=(0,0)):
    ids = m.sub(10000, 7, 4)
    seen = set()
    for n in (1, 2):
        group = []
        for record in map(Message, ids.all(n)):
            key = validate(record.string(1))
            require(key not in seen, 'duplicate chart grid UUID')
            seen.add(key)
            group.append(record if len(group)<original[n-1] else record.put(1, 'id'))
        ids = ids.replace(n, group)
    return m.within((10000, 7), lambda q: q.put(4, ids))


def check_geometry(kind, g):
    n = len(g['rows'])
    if kind in ('pie', '3d-pie', 'donut'):
        require(len(g['columns']) == 1, 'use one column and one row per slice')
        require(min(v[0] for v in g['values']) >= 0 and max(v[0] for v in g['values']) > 0,
                'slice values must be nonnegative with a positive total')
    if kind in ('two-axis', 'mixed'):
        require(n >= 2, 'use two or more series')
    if kind.endswith('scatter'):
        require(n >= 2, 'scatter needs x and y values')
    if kind.endswith('bubble'):
        require(n >= 3 and n % 2 == 1, 'use x, then pairs of y and bubble size')
        require(all(min(v) > 0 for v in g['values'][2::2]), 'bubble areas must be positive')


def recolor(style,color,*,strict=False):
    from .util import paint
    properties=style.sub(10000)
    base=properties.sub(6).get(1)
    for n in [*range(6,18),47,48,50,51,53,55,76,77,79,80,165,172,183]:
        if properties.sub(n).get(1)==base:
            properties=properties.within((n,),lambda v:v.put(1,paint(color)))
        elif strict:require(False,'native series colors have divergent overrides')
    return style.put(10000,properties)


def set_palette(tx, colors):
    """Style the six native theme series on a new blank document only."""
    require(tx.created and isinstance(colors, list) and 1 <= len(colors) <= 6,
            'chart_palette needs 1 to 6 colors')
    for i, color in enumerate(colors):
        oid = 1731874 + i
        style = tx.d.body(oid, 5028)
        require(style.sub(1).string(2) == f'chart-0-series_{i}', 'different series palette')
        tx.update(oid, recolor(style,color))


def make(drawings, spec, box):
    tx = drawings.tx
    kind = enum(spec.get('type'), KINDS)
    values = grid(spec.get('grid'))
    check_geometry(kind, values)
    require(box[2] >= 130 and box[3] >= 105, 'leave space for axes and labels')
    if kind in ('pie', 'donut', '3d-pie') or (kind=='radar' and 'format' in spec):
        require(abs(box[2] - box[3]) < .1, 'use a square frame for pie, donut and formatted radar charts')
    require(box[1] >= 38, 'leave space above the plot for the legend')
    with control(kind) as donor:
        proto, = donor.of_kind(5021)
        q = proto.body.sub(10000)
        require(q.get(1) == KINDS[kind] and q.get(5) == 1, 'unexpected chart type or orientation')
        tx.object_container(donor)
        mapping = {}
        oid = tx.alloc()
        draw, _ = drawings.base(proto.body.sub(1), oid, box, spec, False)
        for n in (10, 11):
            mapping[proto.body.sub(1).rid(n)] = draw.rid(n)
        for old in donor.body(61).refs(2):
            r = donor.objects[old]
            require(r.kind in (5023, 5025, 5027, 5029) and not r.infos[0].packed(5)
                    and not r.infos[0].packed(6), 'unexpected linked chart settings')
            mapping[old] = tx.add(r.kind, r.body, component=61, proto=r)
            tx.chart_links.append(mapping[old])
        for n in (10, 12, 14, 16):
            q = q.replace(n, (ref(mapping[i]) for i in q.refs(n)))
        for n in (18, 19):
            overrides = q.sub(n)
            q = q.put(n, overrides.replace(2, (v.put(2, ref(mapping[v.rid(2)]))
                                               for v in map(Message, overrides.all(2)))))
        refs = []
        for k in proto.infos[0].packed(5):
            if k in mapping:
                refs.append(mapping[k])
            else:
                require(k in tx.d.objects and tx.d.objects[k].kind == donor.objects[k].kind,
                        'chart style not found in this seed')
                refs.append(k)
        from .drawing import point
        width, height = box[2:]
        # The native legend origin is relative to the center of the plot, not the page.
        legend_width = min(590, width if len(values['rows']) < 4 else max(width, 460))
        require('legend_box' in spec or (box[0] + width / 2 >= legend_width / 2 and
                box[0] + width / 2 + legend_width / 2 <= drawings.canvas[0]),
                'center the chart far enough from page edges to fit the legend')
        if 'legend_box' in spec:
            from .util import box_of
            dest=spec['legend_box']
            require(isinstance(dest,list) and len(dest)==4,'use [left,top,width,height] relative to plot center')
            lx,ly,lw,lh=(num(v,-100000,100000) for v in dest)
            require(lw>=72 and lh>=10,'make space for the legend')
            box_of([box[0]+width/2+lx,box[1]+height/2+ly,lw,lh],drawings.canvas)
        else:lx,ly,lw,lh=-legend_width/2,-height/2-35,legend_width,11.72
        legend = q.sub(3).put(1, point(lx,ly)).put(2, point(lw,lh))
        q = q.put(3, legend).put(7, write_grid(q.sub(7), values, creating=True))
        if 'dataset' in spec:
            from .chart_edit import select
            q=select(q,spec['dataset'])
        m = proto.body.put(1, draw).put(10000, q)
        tx.add(5021, m, refs, oid=oid, proto=proto)
        if 'format' in spec:
            from .chart_format import Plan
            Plan(tx,tx.current(oid)).update(spec['format'])
        return oid


def change(editor, op):
    keys = {'op', 'object', 'type', 'from', 'to'}
    fields(op, keys, keys)
    oid = op['object']
    editor.drawable(oid, ('chart',))
    r = editor.tx.current(oid)
    q = r.body.sub(10000)
    kind = enum(op['type'], KINDS)
    require(q.get(1) == KINDS[kind] and q.get(5) == 1, 'chart type or orientation differs')
    require(grid(op['from']) == read_data(q.sub(7)), 'chart grid precondition failed')
    new = grid(op['to'])
    check_geometry(kind, new)
    from .chart_series import check_trend
    from .chart_axis import positive
    for axis_id in q.refs(14):positive(editor.tx.current(axis_id).body.sub(10000),new)
    for link in map(Message,q.sub(19).all(2)):
        series=editor.tx.current(link.rid(2))
        require(series and series.kind==5029,'missing series settings')
        prefs=series.body.sub(10000)
        if prefs.get(37) or prefs.get(62):
            index=num(link.get(1),0,len(new['values'])-1,integer=True)
            check_trend(prefs,new['values'][index])
    m = r.body.within((10000, 7), lambda x: write_grid(x, new))
    editor.tx.update(oid, m)

