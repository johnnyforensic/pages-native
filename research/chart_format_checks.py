# SPDX-License-Identifier: MPL-2.0
"""Independent plot-format changes measured against real Pages 16 control saves."""
from pathlib import Path
from tempfile import TemporaryDirectory
from pages_lab.archive import Document
from pages_lab.chart_format import align,describe,sample
from pages_lab.compare import native
from pages_lab.edit import edit
from pages_lab.snapshot import fingerprint
from pages_lab.util import require
from .arrange import file

BASE=Path('evidence/diagnostics/Plot.pages')
TEAL=[0.45002204179763794,0.9904654622077942,0.9161600470542908]
BLUE=[0.001130764838308096,0.30124688148498535,0.5000000596046448]
AVERAGE={'type':'average','name':'Average','show_name':True,'show_value':False}
MEAN={**AVERAGE,'name':'Mean visits','show_value':True}
CUSTOM={'type':'custom','name':'Custom','show_name':True,'show_value':True,'value':25}
LIMIT={**CUSTOM,'name':'Threshold','value':43}


def ramp(color,angle=270):
    return dict(type='linear',angle=angle,stops=[dict(position=0,color='#FFFFFF'),
                                                dict(position=1,color=color)])


def group(path,changes):
    def nested(value):
        for key in reversed(path.split('.')):value={key:value}
        return value
    return [nested(v) for v in changes]


STEPS=[
    {'border':{'visible':True}},{'show_title':True},{'legend':False},{'corner_radius':30},
    {'outside_corners':True},{'column_gap':25},{'group_gap':70},{'border':{'width':2}},
    {'background':'#FFFFFF'},{'background':TEAL},{'border':{'color':BLUE}},
    {'border':{'pattern':'medium'}},{'border':{'pattern':'dot'}},
    {'background':ramp('#000000')},{'background':ramp(TEAL)},{'background':ramp(TEAL,25)},
    *group('value_axis',[dict(show_title=True),dict(line=True),dict(maximum=50),dict(minimum=0),
                       dict(major_steps=5),dict(show_minimum=False),dict(thousands_separator=True),
                       dict(minor_grid=dict(visible=True,pattern='dot')),dict(minor_steps=2),
                       dict(major_grid=dict(pattern='medium')),dict(ticks='inside'),
                       dict(ticks='center'),dict(ticks='outside')]),
    *group('references',[[AVERAGE],[dict(AVERAGE,show_value=True)],[MEAN],[MEAN,CUSTOM],
                         [MEAN,dict(CUSTOM,value=43)],[MEAN,LIMIT]]),
    *group('category_axis',[dict(show_title=True),dict(line=False),dict(series_names=True),
                           dict(angle=315),dict(angle=90),dict(angle=0),
                           dict(series_names=False),dict(interval=2),dict(interval=1)]),
    *group('series.all.labels',[dict(visible=True),dict(decimals=2),dict(prefix='V'),dict(suffix='x'),
                               dict(auto_fit=False),dict(position='top'),dict(position='middle'),
                               dict(position='bottom')]),
    *group('series.all.trendline',[dict(type='linear'),dict(equation=True),dict(r_squared=True),
                                  dict(show_name=True),dict(name='Forecast'),dict(type='logarithmic'),
                                  dict(type='polynomial'),dict(order=3),dict(type='power'),
                                  dict(type='exponential'),dict(type='moving_average'),dict(period=3),
                                  dict(type='none')]),
    *group('series.all.error_bars',[dict(direction='both'),dict(direction='positive'),
                                    dict(direction='negative'),dict(fixed=2),dict(auto_fit=False),
                                    dict(calculation='percentage'),dict(calculation='standard_deviation'),
                                    dict(calculation='standard_error'),dict(direction='none')]),
    *group('series.all.labels',[dict(format='currency'),dict(format='percentage'),dict(format='fraction'),
                               dict(format='scientific'),dict(visible=False)])]
assert len(STEPS)==79

LARGER={'10':11.1,'12':13.3,'30':33.3,'32':35.6}
LARGEST={'10':12.3,'12':14.8,'30':37,'32':39.6}
DONUT=[
    dict(inner_radius=50),dict(rotation=35),
    *group('segments.all',[dict(names=True),dict(distance=115)]),
    dict(leader_type='angled'),
    *group('segments.all',[dict(leader=dict(width=1)),dict(leader=dict(visible=False)),
                           dict(values=False),dict(values=True),dict(leader=dict(visible=True)),
                           dict(decimals=1),dict(format='number')]),
    dict(legend=False),dict(show_title=True),dict(title_position='top'),
    *group('text.sizes',[LARGER,LARGEST,LARGER]),
    *group('text.face',['HelveticaNeue-Bold','HelveticaNeue-BoldItalic','HelveticaNeue-Italic',
                        'HelveticaNeue','AvenirNext-Regular','AvenirNext-DemiBold']),
    dict(inner_radius=60),
    *group('shadow',[dict(mode='individual'),dict(mode='grouped'),dict(blur=9),
                     dict(offset=5),dict(opacity=.25),dict(angle=120)])]
assert len(DONUT)==31
MEDIAN=dict(AVERAGE,type='median',name='Median')
MINIMUM=dict(AVERAGE,type='minimum',name='Minimum')
MAXIMUM=dict(AVERAGE,type='maximum',name='Maximum')
CURVE=[
    *group('series.all.symbol',['circle','triangle','inverted_triangle','square','diamond']),
    *group('series.all',[dict(symbol_size=14),dict(line='curved'),dict(labels=dict(visible=True))]),
    *group('series.all.labels.position',['above_left','above','above_right','left','center','right',
                                         'below_left','below_right','above']),
    *group('series.all.error_bars',[dict(direction='both'),dict(calculation='percentage'),
           dict(percentage=8),dict(calculation='standard_deviation'),dict(deviations=2),
           dict(calculation='percentage')]),
    dict(shadow=dict(mode='on')),
    *group('value_axis',[dict(scale='logarithmic'),dict(decades=3),dict(scale='linear'),
           dict(thousands_separator=True),dict(negative='parentheses'),dict(decimals=2),
           dict(prefix='Q'),dict(suffix='k'),dict(major_shadow=True)]),
    *group('references',[[MEDIAN],[MEDIAN,MINIMUM],[MEDIAN,MINIMUM,MAXIMUM]])]
assert len(CURVE)==36
PIE=[
    *group('segments.all',[dict(separation=12)]),dict(rotation=35),
    *group('segments.all',[dict(names=True),dict(distance=117),dict(decimals=1)]),
    *group('segments.all.leader.right_end',['simple_arrow','filled_circle','filled_diamond','open_arrow',
               'filled_arrow','filled_square','open_square','open_circle','inverted_arrow','line']),
    *group('segments.all.leader.left_end',['simple_arrow','filled_circle']),
    *group('segments.all.leader.pattern',['medium','dot','solid']),
    dict(leader_type='angled'),*group('segments.all.leader.width',[1.5]),
    dict(legend=False),*group('shadow.mode',['individual','grouped']),
    *group('color_set',['Blue Green','Spectrum','Classic','Showroom','Blue','Green','Jade',
                        'Blue Violet','Gray','Brown','Earth Tone','Mid Century']),
    *group('preset',[2,3,4,5,6,1])]
assert len(PIE)==43
LAGOON=[0.0,0.4233494997024536,0.39786359667778015]
SNOW=[0.999916136264801,1.0,0.9998849034309387]
SKY=[0.33759230375289917,0.7577283978462219,0.9999999403953552]
SEA=[3.419328038489766e-07,0.4624592661857605,0.7291367650032043]


def sea(reverse=False,angle=270,advanced=False,radial=False,midpoint=None):
    a,b=(SEA,SKY) if reverse else (SKY,SEA)
    one=dict(position=0,color=a)
    if midpoint is not None:one['midpoint']=midpoint
    return dict(type='radial' if radial else 'linear',angle=angle,advanced=advanced,
                stops=[one,dict(position=1,color=b)])


WEDGE=[
    *group('segments.all.separation',[1,2,3,4,5,6,7,8,20,19,18,0,7]),
    *group('segments.1.separation',[22,0]),
    *group('segments.1',[dict(names=True),dict(fill=LAGOON)]),
    *group('segments.1.border',[dict(visible=True),dict(color=SNOW),dict(width=3),
                    dict(pattern='medium'),dict(pattern='dot'),dict(pattern='solid')]),
    *group('segments.1.shadow',[True]),
    *group('segments.1.fill',[sea(),sea(True),sea(True,33),sea(advanced=True),
              sea(False,315,True,True),sea(False,315,True,True,.55),None,SKY])]
assert len(WEDGE)==32
SCENE=[
    *group('scene.lighting',['Soft Fill','Medium Center','Default','Medium Right','Medium Left','Glossy']),
    *group('scene',[dict(shape='cylinder'),dict(x=25),dict(y=35),dict(y=-30)]),
    dict(column_gap=20),dict(group_gap=65),
    *group('shadow',[dict(mode='none'),dict(mode='on'),dict(blur=9),dict(opacity=.35),dict(angle=150)]),
    *group('series.all.labels',[dict(visible=True),dict(position='bottom'),dict(position='top'),
                               dict(position='middle'),dict(position='outside')]),
    *group('value_axis',[dict(maximum=50),dict(major_steps=5),dict(major_grid=dict(width=2))]),
    dict(category_axis=dict(series_names=True))]
assert len(SCENE)==26
RADAR=[
    dict(grid_shape='curved'),dict(rotation=30),
    *group('series.all.appearance',['fill','stroke','both']),
    dict(border=dict(visible=True)),
    *group('series.all',[dict(symbol='circle'),dict(symbol_size=9),dict(line='curved')]),
    *group('series.all.labels',[dict(visible=True),dict(position='above_right'),dict(position='above'),
                               dict(auto_fit=False)]),
    *group('value_axis',[dict(line=True),dict(maximum=50),dict(major_steps=5),dict(show_minimum=False)]),
    *group('category_axis',[dict(distance=10),dict(angle='parallel'),dict(angle='perpendicular'),
                             dict(angle=45),dict(angle=0),dict(radial_lines=dict(width=1)),
                             dict(extend=True),dict(shadow=True),dict(ticks='inside'),
                             dict(ticks='center'),dict(ticks='outside'),dict(ticks='none'),
                             dict(shadow=False)])]
assert len(RADAR)==30
SPOKES=[
    *group('category_axis.radial_lines',[dict(pattern='medium'),dict(pattern='dot'),
                                       dict(visible=False),dict(visible=True)]),
    *group('category_axis',[dict(angle=315),dict(angle='parallel'),dict(distance=6)]),
    *group('series.all.symbol',['triangle','inverted_triangle','square','diamond','none','diamond']),
    *group('series.all.symbol_size',[11]),
    *group('series.all.labels',[dict(visible=True,format='currency'),dict(format='percentage'),
                 dict(format='fraction'),dict(format='scientific'),dict(format='number'),dict(visible=False)]),
    *group('series.all.appearance',['stroke','both','fill','both']),
    dict(grid_shape='curved'),dict(rotation=18)]
assert len(SPOKES)==26
INPUTS=Path('research/inputs')
GROUPS=[(613,'column',BASE,STEPS),(692,'donut',INPUTS/'Donut.pages',DONUT),
        (723,'line',INPUTS/'Curve.pages',CURVE),
        (759,'pie',INPUTS/'Pie.pages',PIE),(802,'pie',INPUTS/'WedgePlot.pages',WEDGE),
        (837,'3d-column',file(836),SCENE),(863,'radar',INPUTS/'Mesh.pages',RADAR),
        (893,'radar',INPUTS/'Spokes.pages',SPOKES)]


def verify_step(output,base,dest,props,kind):
    with Document(base) as d:
        r,=d.of_kind(5021)
        oid=r.oid
        prior=describe(d,r.body.sub(10000),kind)
        old=sample(prior,props)
        grid=r.body.sub(10000).get(7)
    op={'op':'chart_format','object':oid,'from':old,'to':props}
    spec=dict(operations=[op],source_sha256=fingerprint(base)['sha256'])
    result=edit(base,spec,output)
    require(result['replay'] and not result['warnings'],'invalid chart operation')
    with Document(output) as a,Document(dest) as b:
        new=len(props.get('references',[]))-len(old.get('references',[]))
        moves=align(a,b,oid,new)
        require(a.body(oid).sub(10000).get(7)==b.body(oid).sub(10000).get(7)==grid,
                'embedded chart grid changed')
        got=native(a,b,ops=[op])
        require(got['ok'] and got['verified_chart_roles'],str(got['differences'][:5]))
    return dict(properties=list(props),native_match=True,grid_including_ids=True,role_sequence=True,
                active_records=True,renumbered=len(moves))


def checks(first=0,last=9999):
    results={}
    with TemporaryDirectory(prefix='pages-plot-') as tmp:
        for start,kind,base,steps in GROUPS:
            if start+len(steps)<=first or start>last:continue
            from pages_lab.create import check_spec
            from pages_lab.util import load
            with Document(base) as d:
                if base.parent==file(start).parent:
                    from pages_lab.check import structural
                    require(not structural(d)['warnings'],'unverified chart input')
                else:check_spec(d,load(base.with_suffix('.json')))
            for i,target in enumerate(steps,start):
                if not first<=i<=last:continue
                try:
                    results[str(i)]=verify_step(Path(tmp)/f'{i}.pages',base if i==start else file(i-1),
                                                file(i),target,kind)
                except Exception as e:
                    e.add_note(f'Chart format control {i}')
                    raise
    return results


if __name__=='__main__':print(len(checks()),'independent native chart changes matched')


def reference_proof(document,directory,scale,top,observed):
    """Match the three lines to independent grid statistics and Pages inspector readings."""
    from statistics import median
    from pages_lab.charts import read_data
    from pages_lab.chart_format import references
    from pages_lab.proof import raster
    from pages_lab.read import frame_of
    with Document(document) as d:
        r,=d.of_kind(5021)
        q=r.body.sub(10000)
        x,y,w,h=frame_of(r.body.sub(1))
        values=sum(read_data(q.sub(7))['values'],[])
        labels=[d.body(row.rid(1),5031).sub(10000).string(5) for row in references(q)]
    stats=[median(values),min(values),max(values)]
    require(stats==observed and labels==['Median','Minimum','Maximum'],'native reference values differ')
    picture=raster(directory/'page-001.png').convert('L')
    a,b=round((x+8)*scale),round((x+w-8)*scale)
    ix=picture.load()
    window={}
    for name,v in zip(labels,stats):
        target=(y+h*(1-v/top))*scale
        around=range(round(target)-2*scale,round(target)+2*scale+1)
        pixels,row=max((sum(ix[col,r]<100 for col in range(a,b)),r) for r in around)
        require(pixels>.86*(b-a) and abs(row+.5-target)<=1.5*scale,
                'rendered chart reference line missing or misplaced')
        window[name]=dict(value=v,expected=target/scale,found=(row+.5)/scale,coverage=pixels/(b-a))
    return window


def fitted_line(document,extracted):
    """Use independent least squares, then test the values Pages printed."""
    from statistics import linear_regression,fmean
    from pages_lab.charts import read_data
    with Document(document) as d:
        r,=d.of_kind(5021)
        values,=read_data(r.body.sub(10000,7))['values']
    weeks=list(range(1,len(values)+1))
    m,c=linear_regression(weeks,values)
    err=sum((y-(m*x+c))**2 for x,y in zip(weeks,values))
    total=sum((y-fmean(values))**2 for y in values)
    score=1-err/total
    equation=f'y = {m:.4f}x + {c:g}'
    label=f'R² = {score:.4f}'
    require(equation in extracted and label in extracted,'rendered linear fit differs from data')
    return dict(slope=m,intercept=c,r_squared=score,equation=equation,displayed=label)


def logarithmic(document,directory,scale):
    """Find the hollow circle perimeter and center for each observation."""
    from math import log10,hypot
    from pages_lab.charts import read_data
    from pages_lab.read import frame_of
    from pages_lab.proof import raster
    with Document(document) as d:
        r,=d.of_kind(5021)
        x,y,w,h=frame_of(r.body.sub(1))
        grid=read_data(r.body.sub(10000,7))
        axis=describe(d,r.body.sub(10000),'line')['value_axis']
        require(axis['scale']=='logarithmic' and axis['decades']==3,'wrong scale or range')
    pic=raster(directory/'page-001.png').convert('RGB').load()
    hits=[]
    for s,values in enumerate(grid['values']):
        for j,value in enumerate(values):
            cx=(x+w*j/(len(values)-1))*scale
            cy=(y+h*(1-log10(value)/3))*scale
            ring=[]
            center=[]
            for col in range(round(cx)-6*scale,round(cx)+6*scale+1):
                for row in range(round(cy)-6*scale,round(cy)+6*scale+1):
                    radius=hypot(col+.5-cx,row+.5-cy)/scale
                    r,g,b=pic[col,row]
                    if 3<=radius<=5:
                        ring.append(b-r>120 and b-g>45 if not s else g-r>75 and g-b>110)
                    elif radius<1.25:center.append(min(r,g,b)>220)
            require(sum(ring)>=.9*len(ring) and sum(center)>=.8*len(center),
                    f'misplaced marker at ({cx/scale:g}, {cy/scale:g}) for {value}')
            hits.append(dict(series=s+1,category=j+1,value=value,x=cx/scale,y=cy/scale,
                             ring_coverage=sum(ring)/len(ring),center_coverage=sum(center)/len(center)))
    return hits



def depth_checks():
    """Measure the depth independently of geometry/fit changes made by Pages.

    Normalizing the depth in native units gives the displayed slider value.
    The 3D auto-fit layout also adjusts two dimensions and the drawing frame.
    It is tested separately, never counted as an exact scene replay.
    """
    from pages_lab.chart_format import Plot
    from pages_lab.read import frame_of
    from pages_lab.create import check_spec
    from pages_lab.util import load
    base=INPUTS/'ColumnDepth.pages'
    with Document(base) as d:check_spec(d,load(base.with_suffix('.json')))
    out={}
    for i,value in enumerate([25,50,15],834):
        with Document(base if i==834 else file(i-1)) as a,Document(file(i)) as b:
            u,=a.of_kind(5021)
            v,=b.of_kind(5021)
            q,w=[r.body.sub(10000) for r in (u,v)]
            original=a.body(q.rid(10),5023).sub(10000)
            changed=b.body(w.rid(10),5023).sub(10000)
            previous=original.sub(7)
            current=changed.sub(7)
            require(original.put(7,current).raw==changed.raw and current.get(4)==previous.get(4),
                    'unrelated scene settings changed')
            require(u.oid==v.oid and q.put(10,w.get(10)).raw==w.raw,
                    'grid or other settings changed')
            frame=frame_of(v.body.sub(1))
            require(frame[:2]==frame_of(u.body.sub(1))[:2],'plot origin shifted')
            read=Plot(b.objects.get,w,'3d-column').describe()['scene']
            require(abs(read['depth']-value)<.0001,'depth does not match Pages slider')
            out[str(i)]=dict(observed=value,read=read['depth'],frame=frame,
                            measured_autofit=True,exact_frame_replay=False)
    return out

