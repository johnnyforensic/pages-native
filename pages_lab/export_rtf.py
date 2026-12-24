# SPDX-License-Identifier: MPL-2.0
"""Read a deliberately bounded RTF subset for local supplemental text checks."""
import re
from collections import Counter

from .util import require
from .wire import FormatError

SKIP = set('fonttbl filetbl colortbl stylesheet listtable listoverridetable rsidtbl '
           'generator info header headerl headerr headerf footer footerl footerr footerf '
           'stylesheet colorschememapping latentstyles datastore themedata object objdata '
           'xmlnstbl pntext listtext nonshppict shppict pict fldinst annotation '
           'atrfstart atrfend author doccomm private nextgraphic datafield '
           'bkmkstart bkmkend fldtype'.split())
TEXT = dict(par='\n',line='\n',tab='\t',cell='\t',row='\n',page='\n',sect='\n',
            emdash='—',endash='–',lquote='‘',rquote='’',ldblquote='“',rdblquote='”',
            bullet='•',enspace='\u2002',emspace='\u2003',qmspace='\u2005')
CODEPAGES={1252:'cp1252',10000:'mac_roman',1250:'cp1250',1251:'cp1251',
           1253:'cp1253',1254:'cp1254',1255:'cp1255',1256:'cp1256',65001:'utf-8'}
CONTROL=re.compile(rb'\\([A-Za-z]{1,64})(-?\d{1,10})? ?')
PLAIN=re.compile(rb'[^\\{}\r\n]+')
HEX=re.compile(rb"(?:\\'[0-9A-Fa-f]{2})+")


class FormattedText(str):
    """Two views of the same text. The second marks script changes for word counting."""
    def __new__(cls,text,word_text):
        instance=str.__new__(cls,text)
        instance.word_text=word_text
        return instance


def rich_text(raw,assets=0):
    require(re.match(rb'^\{\\rtf1\b',raw) and len(raw)<=16*1024**2,'expected a bounded RTF version 1 document')
    depth=[]
    skip=False
    uc=1
    codec='cp1252'
    fallback=0
    chunks=[]
    breaks=[]
    counted=Counter()
    steps=0
    pos=0
    def emit(s):
        nonlocal fallback
        if skip:return
        n=min(len(s),fallback)
        fallback-=n
        if n<len(s):chunks.append(s[n:])
    while pos<len(raw):
        steps+=1
        require(steps<=2000000,'RTF token limit')
        c=raw[pos]
        if c in (10,13):
            pos+=1
            continue
        if c==123:
            require(len(depth)<128 and (depth or pos==0),'unexpected RTF group')
            depth.append((skip,uc,codec))
            fallback=0
            pos+=1
            continue
        require(depth,'content outside the RTF root')
        if c==125:
            skip,uc,codec=depth.pop()
            fallback=0
            pos+=1
            continue
        if c!=92:
            token=PLAIN.match(raw,pos)
            require(token,'bad text token')
            pos=token.end()
            if not skip:emit(token[0].decode(codec))
            continue
        if raw[pos:pos+2]==b"\\'":
            token=HEX.match(raw,pos)
            require(token,'bad RTF character escape')
            pos=token.end()
            if not skip:emit(bytes.fromhex(token[0].replace(b"\\'",b'').decode('ascii')).decode(codec))
            continue
        found=CONTROL.match(raw,pos)
        if found:
            name=found[1].decode('ascii')
            k=int(found[2]) if found[2] else None
            pos=found.end()
            if name=='bin':
                require(k is not None and 0<=k<=len(raw)-pos and skip,'unsupported RTF binary')
                pos+=k
            elif name.lower() in SKIP:
                if not skip:counted[name]+=1
                skip=True
            elif not skip:
                if name in TEXT:
                    counted[name]+=1
                    emit(TEXT[name])
                elif name=='u':
                    require(k is not None and -32768<=k<=65535,'invalid RTF Unicode')
                    chunks.append(chr(k & 65535))
                    fallback=uc
                elif name=='uc':
                    require(k is not None and 0<=k<=32,'excessive RTF fallback')
                    uc=k
                elif name=='ansicpg':
                    require(k in CODEPAGES,'unsupported RTF code page')
                    codec=CODEPAGES[k]
                elif name=='mac':codec='mac_roman'
                elif name in ('pc','pca','cpg','upr','ud'):
                    raise FormatError('unsupported alternate RTF encoding')
                elif name in ('super','sub','nosupersub'):
                    counted[name]+=1
                    breaks.append(len(chunks))
                elif name in ('b','i','ul','strike','field','footnote','trowd','attachment') and k!=0:
                    counted[name]+=1
            continue
        require(pos+1<len(raw),'incomplete RTF control')
        sym=chr(raw[pos+1])
        pos+=2
        if sym=='*':skip=True
        elif sym in '\\{}':emit(sym)
        elif sym in '\r\n':emit('\n')
        elif sym=='~':emit('\xa0')
        elif sym=='_':emit('\u2011')
        elif sym=='-':emit('\xad')
        else:require(not sym.isalpha(),'invalid RTF control word')
    require(not depth,'incomplete RTF group')
    def decoded(s):return s.encode('utf-16-le',errors='surrogatepass').decode('utf-16-le')
    value=decoded(''.join(chunks))
    if breaks:
        barriers=set(breaks)
        view=''.join((' ' if i in barriers else '')+s for i,s in enumerate(chunks))
        value=FormattedText(value,decoded(view))
    facts=dict(attachments=assets,picture_groups=counted['pict']+counted['shppict'],
               table_rows=counted['row'],cells=counted['cell'],footnotes=counted['footnote'],
               fields=counted['field'],paragraph_breaks=counted['par'],
               superscript_controls=counted['super'],subscript_controls=counted['sub'],
               bold_controls=counted['b'],italic_controls=counted['i'],
               underline_controls=counted['ul'],strike_controls=counted['strike'])
    return facts,value,{}
