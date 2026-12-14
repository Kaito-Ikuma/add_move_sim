"""Source tables vs representative direct recurrences, with no writes to old folders."""
from collections import Counter
from math import erf,sqrt,cos,pi,fsum,exp,log
from .runs import *
from .engine import make_sample
from stop_propagation import two_body
from trajectory import read_run


def audit():
    started=perf_counter()
    path=begin('audit')
    old=ROOT/'outputs'
    data=old/'timescale_ratio'
    checks={}
    for d in read(old/'nd_pilot/observations.json')['samples']:
        assert d==json.loads(json.dumps(make_sample(d['seed'])[0]))
    checks['initial_realizations']=3
    base=rows(data/'closure.csv')
    w=[r**-1.2 for r in range(1,5)]
    for row in base:
        a=float(row['eps'])
        c=[cos(2*pi*int(row['k'])*i/24) for i in range(24)]
        y=[a*v for v in c]
        for _ in range(int(row['Nd'])):
            y=[erf(fsum(v*(y[i-r]+y[(i+r)%24]) for r,v in enumerate(w,1))/(2*sum(w)*sqrt(2))) for i in range(24)]
        measured=fsum(u*v for u,v in zip(y,c))/fsum(u*u for u in c)/a
        assert abs(measured-float(row['R']))<3e-12
    checks['closure_readouts']=len(base)
    z=sqrt(2*log(2))
    h=lambda t:sqrt(2*pi)*erf(t/sqrt(2))-t
    for row in rows(data/'crossings.csv'):
        assert abs(h(z)-h(sqrt(z*z+2/int(row['Nd'])))-float(row['delta_lambda']))<1e-10
        assert float(row['Rlo'])>exp(-1)>float(row['Rhi'])
    checked=0
    binary=rows(data/'binary.csv')
    rates=[]
    for row in rows(data/'response_rates.csv'):
        g=[r for r in binary if r['eps']==row['eps']]
        rate=Counter(r['kind'] for r in g)
        rate['responding']=len({r['seed'] for r in g if int(r['ham0'])})
        rate['persistent']=len({r['seed'] for r in g if r['kind'] in ('phase_shift','other_attractor')})
        assert all(rate[k]==int(row[k]) for k in rate)
        rates.append(dict(dh=row['eps'],pairs=len(g),**rate))
    table(path/'previous_pulses.csv',rates)
    for seed in (101,102,103,104,164):
        r=experiment(seed,.35,[1,2,3,4,8,16],[],[.01,.03,.05,.1],full=True)
        dump(path/f'legacy_{seed}.json.gz',r)
        for a in binary:
            if int(a['seed'])==seed:
                m=r['pairs'][f"{r['nc']+1+int(a['phase'])}_{float(a['eps'])}"]
                assert int(a['ham0'])==m['D0'] and a['kind']==m['kind']
                assert int(a['pair_period'])==m['pair_p'] and int(a['pair_start'])==m['pair_start']
                checked+=1
    checks['legacy_pairs_reanalysed']=len(binary)
    checks['legacy_pairs_rerun']=checked
    traces=rows(data/'binary_trace.csv')
    checks['legacy_zero_mean_with_difference']=sum(int(r['ham'])>0 and abs(float(r['A']))<1e-14 for r in traces)
    phase=old/'phase_prediction'
    saved=rows(phase/'existing.csv')+rows(phase/'new_seeds.csv')
    for c in saved:
        q=read(phase/f"checkpoints/seed_{c['seed']}.json")[c['run_id']]
        assert q['predicted_final']==q['verified_final']==int(c['verified_final'])
        assert q['phase_count']==len(set(q['phases']))
    checks['phase_records']=len(saved)
    fresh=experiment(102,0.,[1,2,3,4,8,16],[],offsets=[(2,1)],full=True)
    dump(path/'offset.json.gz',fresh)
    assert [fresh['controls'][k]['final'] for k in ('1_0','2_0','2_1')]==[16,0,1]
    checkpoints=read(phase/'checkpoints/seed_102.json')
    for h,r in [(0.,fresh),(.35,read(path/'legacy_102.json.gz'))]:
        for nd in [1,2,3,4,8]:
            oldrow=checkpoints[f'field-102-h{h:.2f}-nd{nd}']
            new=r['controls'][f'{nd}_0']
            assert oldrow['verified_final']==new['final'] and oldrow['phases']==new['phases']
            assert oldrow['blocker_id']==new['blocker']
    checks['phase_rerun_and_offset']=11
    folder=old/'stop_propagation'
    for name in ('adjacent','spaced'):
        frames=read_run(folder/(name+'.json'))
        assert frames[-1].cumulative_exits==24
    intervals=rows(data/'intervals.csv')
    for row in intervals:
        assert int(row['blocks'])==max(0,int(row['K'])-int(row['g']))
    checks['intervals']=len(intervals)
    checks['release_blocks']=sum(int(row['post_release_block'] or 0) for row in intervals)
    people=rows(folder/'single_people.csv')
    for row in people:
        assert int(row['delta_exit'])==int(row['delta_intention'])+int(row['delta_exclusion'])
    checks['exit_identities']=len(people)
    for g,k in ((2,2),(2,4),(0,0)):
        assert two_body(g,k)[1][-1]==max(0,k+1-g)
    r=experiment(2001,.7,[1],[],N=192,regular=True,full=True)
    test=r['controls']['1_0']['frames']
    rep=read(old/'size_study/representative.json')['frames']
    for j,x in enumerate(rep):
        assert x['cells']==list(test['x'][j])
        assert test['s'][j]==''.join('+' if v==1 else '-' for v in x['intentions'])
    checks['representative_frames']=len(rep)
    end(path,started,checks=checks)
    print(path.name,checks)

if __name__=='__main__':
    audit()
