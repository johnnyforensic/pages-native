# SPDX-License-Identifier: MPL-2.0
"""Render or verify the lab's two local views from one matrix."""
from pages_lab.capabilities import HERE,markdown
from .feature_view import html,PREFIX
from argparse import ArgumentParser
from pages_lab.util import require
from tempfile import TemporaryDirectory
from pathlib import Path
import os


if __name__=='__main__':
    os.umask(0o077)
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    documents=[(HERE/'FEATURES.md',markdown(),'# Apple Pages feature matrix'),
               (HERE/'FEATURES.html',html(),PREFIX)]
    for dst,text,prefix in documents:
        require(not dst.is_symlink(),'unexpected symlink')
        if args.check:require(dst.read_text()==text,dst.name+' is out of date')
        else:require(not dst.exists() or dst.read_text().startswith(prefix),'refuse unrelated output')
    if not args.check:
        with TemporaryDirectory(dir=HERE) as tmp:
            for dst,text,_ in documents:(Path(tmp)/dst.name).write_text(text)
            for dst,_,_ in documents:(Path(tmp)/dst.name).replace(dst)
    for dst,text,_ in documents:print('Verified',dst.name,len(text.splitlines()),'lines')
