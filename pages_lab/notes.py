# SPDX-License-Identifier: MPL-2.0
"""Document note settings. Anchors and note text are stored separately."""
from .util import fields, enum, num, require

CHOICES = {'placement': ('footnote', 'document', 'section'),
           'format': ('decimal', 'roman', 'symbol'),
           'restart': ('continuous', 'page', 'section')}
NUMBERS = {'placement': 30, 'format': 31, 'restart': 32, 'spacing': 33}


def settings(opts):
    result = {}
    for name, key in NUMBERS.items():
        value = opts.get(key)
        if value is None:
            continue
        if name in CHOICES:
            options = CHOICES[name]
            value = options[value] if isinstance(value, int) and 0 <= value < len(options) else 'unknown'
        result[name] = value
    return result


def apply(opts, values):
    require(fields(values, NUMBERS), 'empty note settings')
    for name, value in values.items():
        if name in CHOICES:
            choices = CHOICES[name]
            number = choices.index(enum(value, choices))
        else:
            number = num(value, 0, 72, integer=True)
        opts = opts.put(NUMBERS[name], number)
    return opts


def change(editor, op):
    keys = {'op', 'from', 'to'}
    fields(op, keys, keys)
    require(editor.d.of_kind(2008), 'document has no notes')
    oid = editor.tx.current(1).body.rid(7)
    opts = editor.tx.current(oid).body
    actual = settings(opts)
    before = fields(op['from'], NUMBERS)
    after = fields(op['to'], NUMBERS)
    require(before.keys() == after.keys() and before != after, 'match old and new note keys')
    require(all(actual.get(k) == v and v != 'unknown' for k, v in before.items()),
            'note setting precondition failed')
    if 'placement' in before and before['placement'] != after['placement']:
        require('document' not in (before['placement'], after['placement']),
                'use Pages to add or remove the endnotes section')
    editor.tx.update(oid, apply(opts, after))

