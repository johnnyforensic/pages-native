# SPDX-License-Identifier: MPL-2.0
"""One-step replays of the independent Pages Cell inspector controls."""
from __future__ import annotations
from pages_lab.archive import Document
from pages_lab.compare import compare
from pages_lab.cell_display import inventory
from pages_lab.snapshot import fingerprint
from pages_lab.util import require
from .arrange import file

def operation(region,old,new):
    return {'op':'cell_format','object':1734844,'range':region,'from':old,'to':new}


def convert(col,start,old,new):
    return {'op':'cell_convert','object':1734844,'items':[
        dict(cell=col+str(i),old=k,new=v) for i,(k,v) in enumerate(zip(old,new,strict=True),start)]}


def plans():
    def cycle(region,series):
        previous='automatic'
        for i,target in series:
            yield i,[operation(region,previous,target)]
            previous=target
    def fmt(k,**args):
        return dict(kind=k,**args)
    numbers=[dict(kind='number',decimals=x) for x in ['auto',0,1,2]]
    numbers+=[dict(numbers[3],thousands=True,negative=k)
              for k in ['minus','red','parentheses','red-parentheses']]
    b=list(enumerate(numbers,384))
    b+=list(enumerate([fmt('scientific',decimals=2),fmt('scientific',decimals=3),
        fmt('numeral'),fmt('numeral',base=16),fmt('numeral',base=16,places=4),
        fmt('numeral',base=16,places=4,complement=True)],401))
    yield from cycle('B2:B5',b)
    currencies=[('USD',False),('USD',True),('EUR',True),('EUR',False),('JPY',False),('GBP',False)]
    c=list(enumerate([fmt('currency',currency=name,accounting=v) for name,v in currencies],392))
    yield from cycle('C2:C5',c+[(416,'scientific')])
    acc=['digits-3','digits-1','digits-2','halves','quarters','eighths','sixteenths','tenths','hundredths']
    d=list(enumerate([fmt('percentage',decimals=k) for k in ('auto',0,1)],398))
    d+=list(enumerate([fmt('fraction',accuracy=v) for v in acc],407))
    yield from cycle('D2:D5',d)
    yield 419,[convert('D',2,['1h 12m 35s\n'],[dict(duration=4355)])]
    last='duration'
    dig=fmt('duration',style='digital')
    fixed=dict(dig,largest='hours',smallest='seconds')
    for i,target in enumerate([fmt('duration',style='words'),dig,fixed,dict(fixed,smallest='milliseconds')],420):
        yield i,[operation('D2',last,target)]
        last=target
    first=fmt('date',pattern='M/d/yyyy h:mm a')
    values=['2024-05-14T15:16:00','2024-06-24T16:41:00','2024-09-30T05:08:00','2024-12-01T18:22:00']
    inputs=['5/14/2024 3:16 PM','6/24/2024 4:41 PM','9/30/2024 5:08 AM','12/1/2024 6:22 PM']
    typed=[dict(date=x,format=first) for x in values]
    yield 425,[convert('D',3,inputs[:1],typed[:1])]
    yield 427,[convert('B',2,inputs,typed)]
    last=first
    pats=['yyyy-MM-dd '+time for time in ['h:mm a','H:mm','H:mm:ss','h a','h:mm\u202fa','h:mm:ss\u202fa']]
    pats+=['yyyy-MM-dd','EEEE, MMMM d, yyyy','EEE, MMM d, yyyy','MMMM d, yyyy','MMM d, yyyy',
           'MMMM d','MMMM yyyy','MMMM','yyyy','M/d','M/d/yyyy','MM/dd/yyyy','M/d/yy','MM/dd/yy',
           'yyyy-MM-dd','yyyy-MM-dd H:mm:ss','H:mm:ss','yyyy-MM-dd H:mm:ss']
    for i,pattern in enumerate(pats,428):
        next_format=fmt('date',pattern=pattern)
        yield i,[operation('B2:B5',last,next_format)]
        last=next_format
    yield 452,[convert('C',2,['1h 12m 35s','25m 40s','2h 1m 15s','2h 5m'],
                       [dict(duration=x) for x in [4355,1540,7275,7500]])]
    yield 453,[operation('C2:C5','duration',dig)]
    spans=[fixed,dict(fixed,largest='minutes'),fixed,dict(fixed,smallest='minutes')]
    yield 454,[operation('C'+str(i),dig,target) for i,target in enumerate(spans,2)]
    hours=dict(fixed,smallest='hours')
    yield 455,[operation('C'+str(i),prior,hours) for i,prior in enumerate(spans,2)]
    yield 456,[operation('C2:C5',hours,fixed)]
    yield 457,[operation('D2:D5','automatic','text')]


def retained_history(direct,native):
    from pages_lab.compare import semantics,differences
    with Document(direct) as a,Document(native) as b:
        before,after=semantics(a),semantics(b)
    marks=0
    for cell in after['objects'][1734844]['table']['cells']:
        if cell['row']>1 and cell['column']==3:
            require(cell.pop('retained_formats')==dict(currency=dict(kind='currency',currency='GBP',
                    decimals=2,negative='minus',thousands=False,accounting=False)),'unknown secondary settings')
            marks+=1
    require(marks==4 and not differences(before,after),'unexpected visible or stored differences')
    return dict(ok=True,active_settings_equal=True,extra_native_sterling_settings=marks)


def checks():
    rows={}
    for i,ops in sorted(plans()):
        src=file(i-1)
        patch=dict(source_sha256=fingerprint(src)['sha256'],operations=ops)
        result=compare(src,file(i),patch,native_save=True)
        require(result['ok'],f'format replay to {i} differs at {result["differences"][:3]}')
        rows[i]=dict(source=i-1,operations=ops,checked=result['checked'])
    with Document(file(417)) as d:
        sample=inventory(d)['tables'][1734844]['cells']['D2']
        require(sample['retained_formats']['duration']['style']=='abbreviated'
                and sample['predicted']=='33/100','inactive setting replaced the visible format')
    return rows

if __name__=='__main__':print(len(checks()),'data format changes matched')

