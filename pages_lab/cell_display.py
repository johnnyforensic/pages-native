# SPDX-License-Identifier: MPL-2.0
"""Independent en_US predictions for comparing native exports.

Stored values stay unmodified. Fail proof when an unknown format cannot be
predicted. The app is authoritative for locale and width-sensitive rendering.
"""
from __future__ import annotations
from decimal import Decimal,ROUND_HALF_UP,localcontext
from fractions import Fraction
from datetime import datetime
import re
from .cell_formats import PATTERNS, UNITS, MILLIS, PRECISIONS, CURRENCIES, duration_number
from .formulas import address
from .util import require
from .wire import FormatError

MONTHS='January February March April May June July August September October November December'.split()
DAYS='Monday Tuesday Wednesday Thursday Friday Saturday Sunday'.split()


def calendar(value,pattern):
    require(pattern in PATTERNS,'verify the calendar pattern in Pages')
    dt=datetime.fromisoformat(value)
    if pattern=='y-MM-dd h:mm\u202fa':pattern='yyyy'+pattern[1:]
    d=dt.day
    month=MONTHS[dt.month-1]
    weekday=DAYS[dt.weekday()]
    maps={'yyyy':str(dt.year),'yy':str(dt.year)[2:],'MMMM':month,'MMM':month[:3],
          'MM':f'{dt.month:02d}','M':str(dt.month),'dd':f'{d:02d}','d':str(d),
          'EEEE':weekday,'EEE':weekday[:3],'h':str(dt.hour%12 or 12),'H':str(dt.hour),
          'mm':f'{dt.minute:02d}','ss':f'{dt.second:02d}','a':'AM' if dt.hour<12 else 'PM'}
    return re.sub('|'.join(maps),lambda m:maps[m[0]],pattern)


def duration(value,fmt):
    start=UNITS.index(fmt['largest'])
    end=UNITS.index(fmt['smallest'])
    scale=MILLIS[end]
    ticks=Decimal(str(abs(duration_number(value))))*1000/scale
    amount=int(ticks.to_integral_value(rounding=ROUND_HALF_UP))*scale
    sign='-' if value<0 and amount else ''
    digits=[]
    for i in range(start,end+1):
        part,amount=divmod(amount,MILLIS[i])
        if fmt['style']=='digital':
            digits.append(str(part) if i==start else (f'.{part:03d}' if i==5 else f':{part:02d}'))
        elif part or not fmt['automatic'] or (not digits and i==end):
            if fmt['style']=='abbreviated':unit=('w','d','h','m','s','ms')[i]
            else:unit=' '+(UNITS[i][:-1] if part==1 else UNITS[i])
            digits.append(str(part)+unit)
    return sign+('' if fmt['style']=='digital' else ' ').join(digits)


def numeral(n,fmt):
    n=int(n.to_integral_value(rounding=ROUND_HALF_UP))
    require(-2**31<=n<2**31,'check large non-decimal numbers in Pages')
    alphabet='0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    if fmt['complement']:n=n%(2**32)
    left=abs(n)
    digits=''
    while left:
        left,digit=divmod(left,fmt['base'])
        digits=alphabet[digit]+digits
    return ('-' if n<0 else '')+(digits or '0').zfill(fmt['places'])


def fraction(n,accuracy):
    amount=n.copy_abs()
    whole=int(amount)
    fraction=amount-whole
    if accuracy.startswith('digits-'):
        f=Fraction(fraction).limit_denominator(10**int(accuracy[-1])-1)
        a,b=f.numerator,f.denominator
    else:
        b=PRECISIONS[accuracy]
        a=int((fraction*b).to_integral_value(rounding=ROUND_HALF_UP))
    if a==b:whole+=1;a=0
    body=' '.join(x for x in (str(whole) if whole else '',f'{a}/{b}' if a else '') if x)
    return (('-' if n<0 else '')+body) if body else '0'


def fixed(value,places,group):
    spec=',' if group else ''
    if places=='auto':
        s=format(value,spec+'f')
        return s.rstrip('0').rstrip('.') if '.' in s else s
    return format(value,spec+'.'+str(places)+'f')


def format_number(n,fmt):
    require(n.is_finite() and -200<=n.adjusted()<=200,'unsupported decimal extent in proof')
    with localcontext() as ctx:
        ctx.prec=280
        ctx.rounding=ROUND_HALF_UP
        kind=fmt['kind']
        if kind=='numeral':return numeral(n,fmt)
        if kind=='fraction':return fraction(n,fmt['accuracy'])
        require(kind in ('number','currency','percentage','scientific'),'unmodeled numeric format')
        places=fmt['decimals']
        if kind=='scientific':
            exponent=n.adjusted() if n else 0
            digits=n.copy_abs().scaleb(-exponent)
            s=fixed(digits,places,False)
            if Decimal(s)>=10:
                exponent+=1
                s=fixed(Decimal(1),places,False)
            return ('-' if n<0 else '')+s+f'E{exponent:+03d}'
        quantity=n.copy_abs()*(100 if kind=='percentage' else 1)
        s=fixed(quantity,places,fmt['thousands'])
        if kind=='percentage':s+='%'
        currency=CURRENCIES[fmt['currency']] if kind=='currency' else ''
        if fmt.get('accounting'):return currency+('('+s+')' if n<0 else s)
        if n>=0 or fmt['negative']=='red':return currency+s
        if fmt['negative'].endswith('parentheses'):return '('+currency+s+')'
        return '-'+currency+s


def display(cell):
    k=cell['kind']
    fmt=cell.get('data_format',{})
    require(fmt.get('kind')!='unmodeled','unrecognized data format. Check the cell natively')
    from .custom_formats import recognized
    if recognized(fmt):
        spec=fmt['kind']
        if k=='date' and spec=='custom_date':result=calendar(cell['value'],'MMM d, yyyy')
        elif k=='string' and spec=='custom_text':result=cell['value']
        elif k=='decimal' and spec=='custom_number':
            n=Decimal(cell['value'])
            with localcontext() as ctx:
                ctx.prec=96
                result=fixed(n.quantize(Decimal(1),rounding=ROUND_HALF_UP),0,True)
        else:raise FormatError('custom format disagrees with the stored value')
        return result+fmt['suffix']
    if k=='boolean':return 'TRUE' if cell['value'] else 'FALSE'
    if k=='string':return cell['value']
    if k=='decimal':
        n=Decimal(cell['value'])
        if not fmt:
            require(not cell.get('currency'),'unresolved currency')
            return fixed(n,'auto',False)
        return format_number(n,fmt)
    if k=='date' and fmt.get('kind')=='date':return calendar(cell['value'],fmt['pattern'])
    if k=='duration' and fmt.get('kind')=='duration':return duration(cell['value'],fmt)
    raise FormatError('unmodeled scalar data needs an independent table proof')


def inventory(d):
    from .read import project
    m=project(d)
    tables={}
    for oid,o in m['objects'].items():
        if o['kind']!='table':continue
        t=o['table']
        grid={}
        tables[oid]={**t,'cells':grid}
        if t.get('formula_cells'):
            from .expressions import status
            tables[oid]['calculation_check']=status(d,oid,t)
        for c in t.get('cells',[]):
            ref=address(c['row']-1,c['column']-1)
            item=grid[ref]={**c}
            item.setdefault('data_format',{'kind':'automatic'})
            try:item['predicted']=display(c)
            except (ValueError,KeyError,ArithmeticError):item['verify_in_pages']=True
    counts=None
    if tables and d.of_kind(4000):
        from .grid import engine_totals
        try:counts=engine_totals(d)
        except (ValueError,TypeError,KeyError):counts={'unmodeled':True}
    return dict(tables=tables,calculation_nodes=counts,note='Predictions use the en_US controls. Check the locale, clipping, signs and precision in a native PDF.')

