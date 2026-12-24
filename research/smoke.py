# SPDX-License-Identifier: MPL-2.0
"""Small synthetic integration fixtures. Run with a fresh scratch name prefix."""
from pathlib import Path
import sys
from pages_lab.create import create
from pages_lab.archive import Document
from pages_lab.check import structural

def flow(table=True):
    spec={'styles':{'Garden':{'size':36,'font':'Georgia','color':'#0f5354','space_after':8}},
          'header':{'left':'GREENHOUSE'},'footer':{'right':'{page} / {pages}'},
          'sections':[{'blocks':[{'text':'The night garden','style':'Garden'},
                                  {'runs':['Pale ',{'text':'wings','bold':True}, ' overhead',
                                           {'note':'Observed on a clear day.'},'.']},
                                  {'image':'moth','caption':'Luna moth','alt':'Moth in flight.'},
                                  {'runs':['Read ',{'text':'more','link':'https://example.org/plots'}]}]},
                      {'columns':2,'blocks':[{'text':'Keep count','list':'numbered'},
                                             {'text':'Collect notes','list':'numbered'},
                                             {'break_before':'column','text':'Begin again.'}]}],
          'objects':[{'kind':'ellipse','box':[510,90,35,35],'fill':'#008080'},
                     {'kind':'textbox','text':'Well, well.','box':[340,72,140,36]}]}
    if table:
        spec['sections'][0]['blocks'].append({
            'table':[['Specimen','Length','Count','Found'],['Moth',1.7,8,True],
                     ['Moth',-1.5,3,False],['Bloom',1,None,False],['Bloom',3,4,True]],
            'caption':'Table 1. Chart of events.'})
    return spec

def layout():
    return {'mode':'layout','orientation':'landscape','paper':'A4',
            'sections':[{'background':'#ACE3E3'},{}],
            'objects':[{'kind':'image','box':[320,100,420,252],'asset':'moth'},
                       {'kind':'textbox','page':2,'box':[100,100,400,50],'text':'Luna moth','style':'Title'}]}

if __name__=='__main__':
    for name,spec in [('Flow',flow(False)),('Table',flow()),('Layout',layout())]:
        path=Path('scratch')/(sys.argv[1]+name+'.pages')
        print(path,create(spec,path,{'moth':'examples/Moth.png'}))

