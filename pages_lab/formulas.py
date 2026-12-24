# SPDX-License-Identifier: MPL-2.0
"""Pages calculation ranges and formula tables.

Use exact native programs for bounded single-table expressions. The numeric
reader and evaluator live in expressions.py. A stale or opaque graph must
remain in Pages.
"""
from __future__ import annotations

from decimal import Decimal, localcontext
from hashlib import sha256
from math import prod
import re

from .graph import source_records
from .grid import EXTENTS
from .util import require, fields
from .wire import Message, FormatError, field, ref

OPERATIONS = {'SUM': 168, 'AVERAGE': 15, 'MAX': 84, 'MIN': 88, 'COUNT': 31, 'PRODUCT': 113}
BY_ID = {v: k for k, v in OPERATIONS.items()}
CELL = re.compile(r'([A-Z]{1,3})([1-9][0-9]{0,5})')


def address(row, col):
    require(0 <= row < 1_000_000 and 0 <= col < 1024, 'invalid cell coordinates')
    name = ''
    col += 1
    while col > 0:
        col, n = divmod(col - 1, 26)
        name = chr(65 + n) + name
    return name + str(row + 1)


def parse_address(text):
    m = CELL.fullmatch(text)
    require(m, 'use a cell address such as B2')
    col = 0
    for ch in m[1]:
        col = col * 26 + ord(ch) - 64
    return int(m[2]) - 1, col - 1


def parse_range(text):
    require(isinstance(text, str) and text.count(':') == 1, 'use a simple A1 range')
    a, b = (parse_address(t) for t in text.split(':'))
    require(all(i <= j for i, j in zip(a, b)), 'range must proceed down and right')
    return (*a, *b)


def extent(bounds):
    top, left, bottom, right = bounds
    return dict(first=address(top, left), last=address(bottom, right),
                row=top+1, column=left+1, rows=bottom-top+1, columns=right-left+1)


def signed(n):
    return n - (1 << 64) if n >= (1 << 63) else n


def read_range(token, row, col, absolute=False):
    require(token.get(1) == 67 and token.sub(40).get(5) == 1, 'unmodeled range type')
    flags = token.sub(33)
    flags_value = 1 if absolute else 0
    require([flags.get(i) for i in range(1, 5)] == [flags_value] * 4, 'mixed relative and absolute range')
    where = token.sub(40)
    ranges = []
    for axis, origin in ((2, row), (1, col)):
        part = where.sub(axis + (2 if absolute else 0))
        start = signed(part.get(1))
        stop = signed(part.get(2, part.get(1)))
        require(start <= stop, 'invalid range')
        ranges.append((start+origin, stop+origin))
    return ranges[0][0], ranges[1][0], ranges[0][1], ranges[1][1]


def formula_info(expr, key, row, col):
    tokens = [Message(s) for s in expr.sub(1).all(1)]
    codes = [t.get(1) for t in tokens]
    result = {'id': key, 'tokens': codes, 'cached': True,
              'program_sha256': sha256(bytes(expr)).hexdigest()}
    try:
        from .expressions import decoded,explain
        result.update(explain(decoded(expr,(row,col))))
    except (ValueError,TypeError,KeyError,IndexError,OverflowError,AttributeError,ArithmeticError):
        result['unmodeled']=True
    return result


def merges(model):
    result = []
    for row in map(Message, model.sub(47, 2).all(3)):
        try:
            tokens = list(map(Message, row.sub(2, 1).all(1)))
            require(len(tokens) == 2 and tokens[1].get(1) == 16 and tokens[1].get(2) == 168,
                    'nonstandard merge record')
            region = extent(read_range(tokens[0], 0, 0, True))
            require(region['row'] + region['rows'] - 1 <= model.get(6)
                    and region['column'] + region['columns'] - 1 <= model.get(7),
                    'merge outside table')
            result.append(region)
        except (ValueError, TypeError):
            result.append({'unmodeled': True})
    return result


def evaluate(name, values):
    """Independent decimal computation for the local testable numeric subset."""
    with localcontext() as ctx:
        ctx.prec = 128
        numbers = [Decimal(str(x)) for x in values]
        if name == 'SUM': value = sum(numbers)
        elif name == 'MIN': value = min(numbers)
        elif name == 'MAX': value = max(numbers)
        elif name == 'COUNT': value = Decimal(len(numbers))
        elif name == 'PRODUCT': value = prod(numbers)
        elif name == 'AVERAGE': value = sum(numbers) / len(numbers)
        else: raise FormatError('unmodeled function')
        require(value.is_finite(), 'invalid calculation')
        ctx.prec = 34
        result=value.normalize()
        # Pages retains a full integer coefficient in a recalculated whole
        # number. Avoid converting 220 to 2.2E+2 when it fits in 34 digits.
        if result.as_tuple().exponent>0 and result.adjusted()<34:
            result=result.quantize(Decimal(1))
        return result


def prepare(grid, header_columns):
    require(isinstance(grid, list) and grid and all(isinstance(row, list) for row in grid)
            and all(len(row) == len(grid[0]) for row in grid), 'use a rectangular table')
    from .expressions import plan
    return plan(grid,header_columns)


def calc_link(col, row, bounds):
    a, b, i, j = bounds
    flags = ref(5) + field(2, ref(b) + field(2, a) + field(3, j) + field(4, i))
    spec = ref(row) + field(2, col) + field(4, flags)
    cell = field(2, col) + field(3, row)
    region = field(1, field(2, b) + field(3, a))
    extent = (ref(j-b+1) if j>b else b'') + (field(2, i-a+1) if i>a else b'')
    link = field(1, cell) + field(2, region + field(2, extent))
    return ref(col) + field(2, row) + field(6, b''), spec, link


def install(tx, model, entries, merge=None):
    if not entries and not merge:
        return model
    require(tx.created, 'only new grids can be registered')
    engine, = tx.d.of_kind(4000)
    engine_id = engine.oid
    require(EXTENTS in engine.infos[0].packed(5) and tx.d.body(EXTENTS).get(2) == 5,
            'unknown calculation engine')
    proto, = [r for r in source_records('66-product.pages').values() if r.kind == 4010]
    if entries:
        formulas = model.sub(4).rid(6)
        lookup = tx.d.body(formulas, 6005)
        require(lookup.get(1) == 3 and not lookup.get(3), 'nonempty formula table')
        from .expressions import structures,lookup_rows
        cells,specs,links=structures({pos:item[1] for pos,item in entries.items()})
        recipes=lookup_rows(entries)
        tx.update(formulas,lookup.put(2,len(recipes)+1).replace(3,recipes))
        table=tx.current(EXTENTS).body
        bucket=table.sub(13).rid(1)
        require(table.get(4)==table.get(5)==table.get(15)==b'','existing calculations')
        tx.update(bucket,tx.d.body(bucket,4009).replace(4,cells))
        table=table.put(4,Message().replace(1,cells)).put(5,Message().replace(2,specs))
        refs=[bucket]
        if links:
            dep=tx.add(4010,Message(ref(5)).replace(2,links),component=engine_id,proto=proto)
            table=table.put(15,field(1,ref(dep)))
            refs.append(dep)
        tx.update(EXTENTS,table,refs=refs)
    if merge:
        model = install_merge(tx,model,merge)
    return model


def check_merge(text, grid, header_columns, entries):
    a, b, i, j = region = parse_range(text)
    require(1 <= a <= i < len(grid) and header_columns <= b <= j < len(grid[0])
            and (a, b) != (i, j), 'merge must be a body rectangle of two or more cells')
    require(isinstance(grid[a][b], str), 'a merged range needs a label in its top left cell')
    require(all(grid[r][c] is None for r in range(a, i+1) for c in range(b, j+1)
                if (r, c) != (a, b)), 'a merge cannot discard values')
    from .expressions import dependencies,positions
    for _,node in entries.values():
        points,areas,_=dependencies(node)
        touched=set(points).union(*(positions(area) for area in areas))
        require(not touched.intersection(positions(region)),'merged calculation inputs are unsupported')
    return region


def install_merge(tx,model,bounds):
    from .merge import install
    return install(tx,model,bounds)

