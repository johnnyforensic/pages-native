# SPDX-License-Identifier: MPL-2.0
"""Replay measured Arrange menu operations against successive independent native captures."""
from pages_lab.compare import compare
from pages_lab.graph import CONTROLS
from pages_lab.archive import Document
from pages_lab.read import project
from pages_lab.util import require

def file(n):
    src,=CONTROLS.glob(str(n)+'-*.pages')
    return src

def plan(src,method,order):
    with Document(src) as d:
        m=project(d)
        ids=[m['fixed_pages'][1][int(k)] for k in order]
        return {'op':'arrange','page':1,'method':method,'objects':ids,
                'from':[m['objects'][k]['box'] for k in ids]}

def checks():
    result={}
    for n,method,order in [(229,'vertical','2013'),(230,'right','0123'),(231,'middle','0123'),
        (232,'left','0123'),(233,'top','0123'),(234,'bottom','0123'),(235,'horizontal','2103'),
        (236,'line','2103'),(249,'vertical','3102'),(250,'line','0123'),
        (251,'center','3'),(252,'middle','3'),(253,'right','3'),(254,'top','3'),(255,'left','3'),
        (256,'line','3012'),(257,'bottom','0'),(258,'line','0312')]:
        src=file(n-1)
        op=plan(src,method,order)
        check=compare(src,file(n),{'operations':[op]},native_save=True)
        require(check['ok'],f'Arrange mismatch for {n} {method}: {check["differences"][:3]}')
        result[n]=dict(operation=op,compared=check['checked'])
    for i,op in [
        (220,{'op':'move','object':1732742,'from':[72,108],'to':[82,108]}),
        (222,{'op':'move','object':1732876,'from':[72,108],'to':[72,118]}),
        (223,{'op':'frame','object':1732876,'from':[72,118,300,254],'to':[72,118,318,254]}),
        (225,{'op':'ungroup','page':1,'object':1733098,'children':[1733101,1733114,1733100]})]:
        check=compare(file(i),file(i+1),dict(operations=[op]),native_save=True)
        require(check['ok'],f'Group mismatch for {i+1}')
        result[i+1]=dict(operation=op,compared=check['checked'])
    for i,j,op in [
 (237,238,{'op':'wrap','from':{'fit':'contour'},'to':{'fit':'rectangle'}}),
 (238,239,{'op':'wrap','from':{'spacing':12},'to':{'spacing':13}}),
 (239,240,{'op':'wrap','from':{'mode':'around'},'to':{'mode':'above-below'}}),
 (240,241,{'op':'wrap','from':{'mode':'above-below','fit':'rectangle'},'to':{'mode':'automatic','fit':'contour'}}),
 (241,242,{'op':'attach','at':322,'before':' folded flower.','offset':[156,14],'page':1}),
 (242,241,{'op':'detach','at':322,'to':[228,184],'page':1}),
 (242,243,{'op':'anchor_offset','from':[156,14],'to':[166,14]}),
 (243,244,{'op':'wrap','from':{'mode':'automatic'},'to':{'mode':'around'}}),
 (244,245,{'op':'placement','from':'around','to':'inline'}),
 (245,246,{'op':'placement','from':'inline','to':'around'})
]:
        op['object']=1732655
        check=compare(file(i),file(j),dict(operations=[op]),native_save=True)
        require(check['ok'],f'Wrap mismatch for {i} to {j}')
        result[j]=dict(operation=op,compared=check['checked'])
    return result

if __name__=='__main__':print(len(checks()),'native object placements checked')

