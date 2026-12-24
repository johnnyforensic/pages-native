# SPDX-License-Identifier: MPL-2.0
"""Make disposable, synthetic files for native control experiments."""
from pathlib import Path
from argparse import ArgumentParser
from pages_lab.archive import write_new
from pages_lab.util import require
from pages_lab.create import create
from research.verify import CONTROLS

CASES = {
    'NativeType': '01',
    'NativeFields': '01',
    'NativeEquation': '01',
    'NativeChart': '01',
    'NativeMovie': '01',
    'NativeSound': '01',
    'NativeDuet': '01',
    'NativeGallery': '01',
    'NativeScene': '01',
    'NativeEndnote': '06',
    'NativeFormula': '03',
    'NativeMerge': '03',
    'NativeCrop': '37',
    'NativeFace': '25',
    'NativeShape': '13',
    'NativeReview': '40',
    'NativeTOC': {'sections': [{'blocks': [
        {'style': 'Title', 'text': 'Field index'},
        'A map of five paths through the garden.',
        {'style': 'Heading', 'text': 'First light'},
        'Count the buds along the eastern fence.',
        {'style': 'Heading 2', 'text': 'A second count'},
        'Leave the wilted flowers on the stem.',
        {'style': 'Heading', 'text': 'Nightfall', 'break_before': 'page'},
        'After dark, check the same five paths.' ]}]},
    'NativeLayout': {'mode': 'layout', 'sections': [{'name': 'Apple tree'}],
                     'objects': [{'kind': 'textbox', 'text': 'Orchard walk', 'style': 'Title',
                                  'box': [72, 72, 468, 66]}]},
    'NativeLanguage': {'sections': [{'blocks': ['One moon', 'شرق', '小川', 'L’été à Bogotà 🌙']}]},
}


def prepare(key):
    require(key in CASES, 'only configured synthetic controls are allowed')
    src = CASES[key]
    path = Path('scratch') / (key + '.pages')
    if isinstance(src, str):
        original, = CONTROLS.glob(src + '-*.pages')
        write_new(path, original.read_bytes())
    else:
        create(src, path)
    return path


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('cases', choices=list(CASES), nargs='+')
    for key in parser.parse_args().cases:
        print(prepare(key))

