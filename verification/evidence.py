"""Small independent precision checks, raw-to-table audit and illustrative replays."""
from collections import Counter,defaultdict
from math import log,sqrt
import numpy as np
import pandas as pd
import mpmath as mp
from .runs import *
from .analyze import records,ci
from .engine import signs


def discrepancy(path,average):
    cases=pd.read_csv(average/'residual.csv')
    cases=cases[cases.nd==16]
    results=[]
    with mp.workdps(60):
        mu=mp.sqrt(2*mp.pi)
        zsp=mp.sqrt(2*mp.log(2))
        hfun=lambda z:mu*mp.erf(z/mp.sqrt(2))-z
        for row in cases.itertuples():
            if row.min_e==row.pred_e and row.min_5pct==row.pred_5pct:
                continue
            assert row.k==0
            d=mp.mpf(str(row.delta))
            h=hfun(zsp)-d
            z=mp.findroot(lambda z:hfun(z)-h,zsp+mp.sqrt(d))
            u=-mp.erf(z/mp.sqrt(2))
            a=mp.mpf(str(row.a))
            x=u+a
            ratios=[1]
            for j in range(row.min_5pct+5):
                x=mp.erf((mu*x+h)/mp.sqrt(2))
                ratios.append((x-u)/a)
            for tag,cut in [('e',mp.exp(-1)),('5pct',mp.mpf('0.05'))]:
                lin=getattr(row,'pred_'+tag)
                fp=getattr(row,'min_'+tag)
                if lin==fp:
                    continue
                j=next(n for n,v in enumerate(ratios) if v<=cut)
                results.append(dict(id=row.id,target=tag,delta=row.delta,a=row.a,
                    linear=lin,spatial64=fp,scalar60digits=j,at_linear=float(ratios[lin]),
                    before=float(ratios[j-1]),at_cross=float(ratios[j]),threshold=float(cut)))
    table(path/'integer_check.csv',results)


def examples(path,refs):
    f=pd.read_csv(OUT/refs['analysis']/'effects.csv')
    f=f.query("h==.35 and condition=='first_4_0.1'")
    rows_out=[]
    for group in ['rejoin_effect','rejoin_none','persist_effect','persist_none','negative']:
        cohort=f[f.group==group] if group!='negative' else f[f.negative]
        seed=int(cohort.seed.min())
        saved=read(OUT/refs['paired']/f'raw/{seed}_0.35.json.gz')
        r=experiment(seed,.35,[4],[('first',4,.1)],full=True)
        assert saved['fingerprint']==r['fingerprint']
        test=r['tests']['first_4_0.1']
        a,b=r['controls']['4_0'],test['case']
        for new,old in [(a,saved['controls']['4_0']),(b,saved['tests']['first_4_0.1']['case'])]:
            restore=json.loads(json.dumps(new))
            restore.pop('frames')
            assert old==restore
        m=r['pairs']['4_0.1']
        dump(path/(group+'.json.gz'),r)
        rows_out.append(dict(group=group,seed=seed,D0=m['D0'],flips=m['flipped'],first=m['first'],
            phase_shift=m['shift'],block_a=a['blocker'],block_b=b['blocker'],Ea=a['final'],Eb=b['final'],
            W=test['delta_W'],exits_a=a['events'],exits_b=b['events'],memory=test['memory'],
            different_at_end=test['end_position'],changes=[(i,v) for i,v in test['diff_times'] if v]))
    table(path/'examples.csv',rows_out)


def audit(path):
    out=Counter()
    cancel,nonmono,stair=[],[],[]
    firsts=[]
    for r in records('paired'):
        for m in r['pairs'].values():
            out['distinct_pairs']+=1
            out['pair_extended']+=int(m['cap']>4096)
            out['unresolved_pair']+=int(m['kind']=='unresolved')
            out['pair_latest']=max(out['pair_latest'],len(m['trace']))
            out['ties']+=len(m['ties'])
            if m.get('periodic') and m['dh']==.05:
                trace=m['trace']
                ds=[v['D'] for v in trace]
                for j,row in enumerate(trace):
                    if row['D'] and not row['dm']:
                        cancel.append(dict(seed=r['seed'],phase=m['phase'],**row))
                if any(b>a for a,b in zip(ds,ds[1:])):
                    nonmono.append(dict(seed=r['seed'],phase=m['phase'],Ds=ds))
                if m['D0']==1 and r['seed'] in (10013,10021,10032):
                    firsts.append(dict(seed=r['seed'],phase=m['phase'],flipped=m['flipped'],
                        margin=m['margin'],D1=m['D1'],deltaH=m['deltaH'],kind=m['kind'],first=m['first']))
        for a in [*r['controls'].values(),*(e['case'] for e in r['tests'].values())]:
            assert sum(min(v or 200,200) for v in a['exit_times'])==a['W']
            assert a['ET']==sum(t<=200 for t,i in a['events'])
            assert a['pre']==sum(t<a['first_t'] for t,i in a['events'])
            out['window_checks']+=1
            out['earlier_exits']+=int(a['pre']>0)
            out['ET_diff']+=int(a['ET']!=a['final'])
            out['natural_or_pulse_limit']+=int(a['t_end']>=4096)
        if r['h']==.35:
            for m in r['pairs'].values():
                if m.get('periodic') and m['phase']==0:
                    stair.append(dict(seed=r['seed'],dh=m['dh'],flipped=m['flipped'],D0=m['D0'],margin=m['margin']))
    out.update(dict(cancellation_rows=len(cancel),increasing_traces=len(nonmono)))
    table(path/'cancellation.csv',cancel)
    table(path/'nonmonotone.csv',nonmono)
    table(path/'firsts.csv',firsts)
    table(path/'staircase.csv',stair)
    return out


def main():
    start=perf_counter()
    refs=read(OUT/'active.json')
    refs.pop('evidence',None)
    key=hashlib.sha256((json.dumps(refs)+digest(Path(__file__))).encode()).hexdigest()[:12]
    p=OUT/('evidence-'+key)
    p.mkdir(exist_ok=True)
    dump(p/'manifest.json',dict(run_id=p.name,inputs=refs,sha256=digest(Path(__file__))))
    discrepancy(p,OUT/refs['average'])
    examples(p,refs)
    checks=audit(p)
    end(p,start,checks=checks)
    dump(OUT/'active.json',dict(**refs,evidence=p.name))
    print(read(p/'status.json'))

if __name__=='__main__':
    main()
