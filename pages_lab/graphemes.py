# SPDX-License-Identifier: MPL-2.0
"""Composed-character boundaries in UTF-16 using the local Core Foundation implementation."""
from __future__ import annotations
import ctypes as C
import sys
import unicodedata
from functools import lru_cache
from .util import require


class _Range(C.Structure):
    _fields_=[('location',C.c_long),('length',C.c_long)]


@lru_cache(maxsize=1)
def _functions():
    lib=C.CDLL('/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation')
    new=lib.CFStringCreateWithBytes
    new.argtypes=(C.c_void_p,C.c_char_p,C.c_long,C.c_uint32,C.c_byte)
    new.restype=C.c_void_p
    composed=lib.CFStringGetRangeOfComposedCharactersAtIndex
    composed.argtypes=(C.c_void_p,C.c_long)
    composed.restype=_Range
    release=lib.CFRelease
    release.argtypes=(C.c_void_p,)
    release.restype=None
    return new,composed,release


def boundaries(text,offsets):
    """Receive Python string indices. Reject unverified cluster cuts on other platforms."""
    pending=sorted(set(offsets))
    require(all(type(i) is int and 0<=i<=len(text) for i in pending),'invalid text boundary')
    interior=[i for i in pending if 0<i<len(text)]
    if not interior:return True
    for i in interior:
        if text[i-1]=='\u200d' or text[i]=='\u200d' or unicodedata.category(text[i]).startswith('M'):
            return False
    if text.isascii():return not any(text[i-1:i+1]=='\r\n' for i in interior)
    if sys.platform!='darwin':
        return all(text[i-1:i+1].isascii() or text[i-1].isspace() or text[i].isspace() for i in interior)
    new,composed,release=_functions()
    raw=text.encode('utf-8')
    token=new(None,raw,len(raw),0x08000100,0)
    require(token,'cannot determine native grapheme boundaries')
    try:
        previous=at=0
        for i in interior:
            at+=len(text[previous:i].encode('utf-16-le'))//2
            previous=i
            if composed(token,at).location!=at:return False
        return True
    finally:release(token)


def boundary(text,index):
    return boundaries(text,[index])
