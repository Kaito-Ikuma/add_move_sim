"""Regenerate quantitative tables directly from immutable raw records."""
from collections import Counter, defaultdict
from math import sqrt
import numpy as np
import pandas as pd
from .runs import *


def records(stage):
    p=OUT/identity(stage)[0]
    for row in rows(p/'index.csv'):
        f=p/'raw'/(row['key']+'.json.gz')
        assert digest(f)==row['sha256']
        yield read(f)


class Bootstrap:
    def __init__(self):
        self.rng=np.random.default_rng(PLAN['statistics']['seed'])

    def weights(self,n):
        return self.rng.multinomial(n,np.full(n,1/n),size=PLAN['statistics']['resamples'])/n

    def sample(self,frame):
        return self.weights(len(frame))@np.asarray(frame,dtype=float)


def ci(values):
    return tuple(np.nanquantile(values,[.025,.975]))


def estimate(means,draws):
    data={}
    for key,value in means.items():
        data[key]=value
        data[key+'_lo'],data[key+'_hi']=ci(draws[key])
    return data


def proportion(count,n):
    z=1.95996398454
    p=count/n
    center=(p+z*z/(2*n))/(1+z*z/n)
    w=z*sqrt((p*(1-p)+z*z/(4*n))/n)/(1+z*z/n)
    return max(0,center-w),min(1,center+w)


def ratio(num,den):
    a=np.asarray(num)
    b=np.asarray(den)
    return np.divide(a,b,out=np.full(a.shape,np.nan),where=b>0)


def extract(path):
    natural, decisions, effects, ranges, certs=[],[],[],[],[]
    fingerprints={}
    for r in records('paired'):
        h,seed=r['h'],r['seed']
        assert fingerprints.setdefault(seed,r['fingerprint'])==r['fingerprint']
        key=dict(h=h,seed=seed)
        g=r['controls']
        base=g['1_0']['final']
        def certify(a,arm):
            assert a['final']==a['predicted'] and a['final'] is not None
            certs.append(dict(**key,arm=arm,limit=a['limit'],end=a['t_end'],reason=a['certificate']))
        for clock,a in g.items():
            nd,ell=map(int,clock.split('_'))
            certify(a,'clock')
            natural.append(dict(**key,nd=nd,ell=ell,rate_final=a['final']/24,vs1=a['final']-base,
                                **{k:v for k,v in a.items() if k not in ('entry','intention','exclusion','events')}))
        values=[g[f'{nd}_0']['final'] for nd in PLAN['paired']['clocks']]
        ranges.append(dict(**key,span=max(values)-min(values),changed=max(values)!=min(values),
                           offset=g['2_1']['final']-g['2_0']['final'],down=bool(np.any(np.diff(values)<0)),
                           up=bool(np.any(np.diff(values)>0)),all_counts=values))
        for pid,m in r['pairs'].items():
            assert m['kind']!='unresolved'
            if not m.get('periodic'):
                continue
            prev=m['trace']
            def residual(n):
                if n>=len(prev):
                    n=m['pair_start']+(n-m['pair_start'])%m['pair_p']
                return prev[n]
            obs={f'D{n}':residual(n)['D'] for n in PLAN['statistics']['windows']}
            reads={f'read_{nd}':residual((-m['u'])%nd)['D'] for nd in PLAN['paired']['clocks']}
            decisions.append(dict(**key,pair=pid,u=m['u'],phase=m['phase'],p=m['p'],dh=m['dh'],
                kind=m['kind'],persistent=m['kind'] in ('phase_shift','other_attractor'),
                response=m['D0']>0,first=m['first'],shift=m['shift'],flipped=m['flipped'],
                ties=len(m['ties']),margin=m['margin'],d0=m['D0']/24,
                max_field=max(map(abs,m['deltaH'])),pair_cap=m['cap'],**obs,**reads))
        for name,v in r['tests'].items():
            m=r['pairs'][v['pair']]
            a=g[f"{v['nd']}_0"]
            b=v['case']
            certify(b,'pulse')
            item=dict(**key,condition=name,**{k:z for k,z in v.items() if k not in ('case','diff_times')},
                      u=m['u'],D0=m['D0'],D1=m['D1'],first=m['first'],nc=r['nc'],
                      response=m['D0']>0,count_change=v['delta_final']!=0,
                      earlier=v['delta_W']<0,later=v['delta_W']>0,
                      positive=v['delta_final']>0,negative=v['delta_final']<0,
                      ctrl_final=a['final'],pulse_final=b['final'],ctrl_block=a['blocker'],pulse_block=b['blocker'],
                      next_D=v['read_D'][0],dt_mean=v['dt_total']/v['common'] if v['common'] else None,
                      delta_I=b['I_T']-a['I_T'],delta_X=b['X_T']-a['X_T'])
            effects.append(item)
    for name,data in [('natural',natural),('decisions',decisions),('effects',effects),('ranges',ranges)]:
        table(path/(name+'.csv'),data)
    return [pd.DataFrame(x) for x in (decisions,effects,ranges,natural,certs)]


def pulses(path,b,boot):
    out,km,lifetime=[],[],[]
    for dh,g in b.groupby('dh'):
        y=g.copy()
        for k in ('rejoined','phase_shift','other_attractor','silent','unresolved'):
            y[k]=(y.kind==k).astype(int)
        names=['d0','response','persistent','silent','rejoined','phase_shift','other_attractor','unresolved']
        t_cols=[]
        for n in PLAN['statistics']['windows']:
            col='alive'+str(n)
            y[col]=(y['D'+str(n)]>0).astype(int)
            t_cols.append(col)
        z=y.groupby('seed')[names+t_cols].mean()
        means=z.mean()
        samples=pd.DataFrame(boot.sample(z),columns=z.columns)
        cond=means.persistent/means.response
        lo,hi=ci(samples.persistent/samples.response)
        out.append(dict(dh=dh,n=len(z),pairs=len(y),response_pairs=g.response.sum(),
                        persistent_pairs=g.persistent.sum(),any_response=(z.response>0).sum(),
                        any_persistent=(z.persistent>0).sum(),ties=y.ties.sum(),
                        conditional=cond,cond_lo=lo,cond_hi=hi,
                        **{'pairs_'+name:y[name].sum() for name in names[3:]},
                        **estimate(means[names],samples)))
        for n,col in zip(PLAN['statistics']['windows'],t_cols):
            l,u=ci(samples[col]/samples.response)
            km.append(dict(dh=dh,n=n,survival=means[col]/means.response,lo=l,hi=u,
                            alive_pairs=y[col].sum(),response_pairs=g.response.sum(),
                            phase_rate=y[col].sum()/g.response.sum()))
        for j,count in g[g.response].fillna({'first':-1}).groupby('first').size().items():
            lifetime.append(dict(dh=dh,updates=int(j) if j>=0 else 'persistent',pairs=count))
    table(path/'pulse_summary.csv',out)
    table(path/'survival.csv',km)
    table(path/'lifetime.csv',lifetime)
    one=b.query('dh==.05 and D0==1')
    table(path/'propagation.csv',[dict(D1=k,pairs=len(v),seeds=v.seed.nunique(),persistent=v.persistent.sum(),
        mean_peak=v.max_field.mean(),example=int(v.iloc[0].seed)) for k,v in one.groupby('D1')])
    # Same seeds and starting phases, one bootstrap weight per disorder.
    x=b.groupby(['seed','dh']).d0.mean().unstack()
    s=boot.sample(x)
    lines=[]
    for stop in [2,3,4]:
        d=x.columns.to_numpy()[:stop]
        weights=d/(d@d)
        slopes=s[:,:stop]@weights
        slope=x.mean().values[:stop]@weights
        residual=x.mean().values[:stop]-slope*d
        lo,hi=ci(slopes)
        lines.append(dict(max_dh=d[-1],slope=slope,lo=lo,hi=hi,max_abs=max(abs(residual))))
    table(path/'linearity.csv',lines)


def clocks(path,ranges,nat,boot):
    summary=[]
    for h,g in ranges.groupby('h'):
        offset=(g.offset!=0).astype(int)
        z=pd.DataFrame(dict(changed=g.changed,span=g.span,offset=offset,up=g.up,down=g.down,
                            mixed=g.up&g.down))
        means=z.mean()
        sample=pd.DataFrame(boot.sample(z),columns=z.columns)
        summary.append(dict(h=h,n=len(g),count=g.changed.sum(),mean_when_changed=g[g.changed].span.mean(),
                            **estimate(means,sample)))
    table(path/'clock_summary.csv',summary)
    ranges.groupby(['h','span']).size().reset_index(name='count').to_csv(path/'span.csv',index=False)
    nat.groupby(['h','nd','ell','vs1']).size().reset_index(name='count').to_csv(path/'vs1.csv',index=False)
    paired=[]
    for (h,nd,ell),g in nat.groupby(['h','nd','ell']):
        base=nat[(nat.h==h)&(nat.nd==1)&(nat.ell==0)].set_index('seed')
        vals=g.set_index('seed')
        assert (vals.index==base.index).all()
        z=vals[['final','ET','W','I_T','X_T']]-base[['final','ET','W','I_T','X_T']]
        paired.append(dict(h=h,nd=nd,ell=ell,n=len(g),**estimate(z.mean(),pd.DataFrame(boot.sample(z),columns=z.columns))))
    table(path/'clock_differences.csv',paired)


def impact(path,f,boot):
    summary,counts,links=[],[],[]
    classes=['silent','rejoin_none','rejoin_effect','persist_none','persist_effect','unresolved']
    for (h,condition),g in f.groupby(['h','condition']):
        y=g.copy()
        for label in classes:
            y[label]=(g.group==label).astype(int)
        names=['response','impact','count_change','timing','delta_final','delta_W','delta_ET',
               'common','dt_total','positive','negative','earlier','later']+classes
        z=y[names]
        samples=pd.DataFrame(boot.sample(z),columns=names)
        means=z.mean()
        lo,hi=ci(samples.impact/samples.response)
        item=dict(h=h,condition=condition,n=len(z),n_response=g.response.sum(),
                  n_impact=g.impact.sum(),n_final=g.count_change.sum(),n_time=g.timing.sum(),
                  n_both=(g.timing&g.count_change).sum(),common_persons=g.common.sum(),
                  changed_persons=g.changed.sum(),dt_common=g.dt_total.sum()/g.common.sum(),
                  dt_sample=g.dt_mean.mean(),matched_samples=g.dt_mean.count(),
                  conditional=means.impact/means.response,cond_lo=lo,cond_hi=hi,
                  **estimate(means,samples))
        item['dt_common_lo'],item['dt_common_hi']=ci(samples.dt_total/samples.common)
        zdt=g.dt_mean.dropna().to_frame()
        item['dt_sample_lo'],item['dt_sample_hi']=ci(boot.sample(zdt)[:,0])
        summary.append(item)
        for label in classes:
            v=g[g.group==label]
            a,b=proportion(len(v),len(g))
            counts.append(dict(h=h,condition=condition,group=label,count=len(v),n=len(g),
                frac=len(v)/len(g),wilson_lo=a,wilson_hi=b,responders=g.response.sum(),
                frac_respond=len(v)/g.response.sum() if label!='silent' else None,
                count_change=v.count_change.sum(),timing=v.timing.sum(),memory=(v.memory>0).sum(),
                final_position=(v.end_position>0).sum(),mean_W=v.delta_W.mean()))
        tests={'responded':g.response,'gone_before_read':g.response&(g.next_D==0),
               'read_masked':(g.next_D>0)&(g.next_position==0)&(g.blocked>0),
               'read_position':g.next_position>0,'rejoin_memory':g.memory>0,
               'blocker_change':g.blocker_change,'unchanged_blocker':~g.blocker_change,
               'transient':g.u<=g.nc,'periodic':g.u>g.nc,'count_up':g.positive,'count_down':g.negative}
        for label,select in tests.items():
            v=g[select]
            links.append(dict(h=h,condition=condition,path=label,n=len(v),response=v.response.sum(),
                impact=v.impact.sum(),count_change=v.count_change.sum(),timing=v.timing.sum(),
                ever_position=v.first_position.count(),memory=(v.memory>0).sum(),remain=(v.end_position>0).sum()))
    table(path/'impact.csv',summary)
    table(path/'categories.csv',counts)
    table(path/'paths.csv',links)
    f.groupby(['h','condition','delta_final']).size().reset_index(name='n').to_csv(path/'delta_final.csv',index=False)
    contrasts=[]
    main=f.query("h==.35 and condition=='first_4_0.1'").set_index('seed')
    for (h,name),g in f.groupby(['h','condition']):
        if h==.35 and name=='first_4_0.1':
            continue
        cols=['response','impact','count_change','timing','delta_final','delta_W']
        z=g.set_index('seed')[cols].astype(float)-main[cols].astype(float)
        contrasts.append(dict(h=h,condition=name,n=len(z),**estimate(z.mean(),pd.DataFrame(boot.sample(z),columns=cols))))
    table(path/'contrasts.csv',contrasts)


def sizes(path,boot):
    raw=[]
    for r in records('size'):
        a=r['controls']['1_0']
        assert a['final']==a['predicted']
        if a['pre']!=0:
            raise ValueError('Adjust iid comparison for varying entry populations')
        raw.append(dict(source=r['source'],N=r['N'],seed=r['seed'],fraction=a['final']/r['N'],
                   **{k:v for k,v in a.items() if k not in ('frames','intention','exclusion','exit_times','events')}))
    table(path/'blockers.csv',raw)
    frame=pd.DataFrame(raw)
    summaries,parts,gaps,lagrows=[],[],[],[]
    for source,g in frame.groupby('source'):
        estimates={}
        for N,y in g.groupby('N'):
            N=int(N)
            n=len(y)
            flags=np.zeros((n,N))
            for i,ranks in enumerate(y.ranks):
                flags[i,np.array(ranks,dtype=int)-1]=1
            y0=y[y.B>0]
            w=boot.weights(n)
            # Pooled lag probabilities with equal numbers of rank pairs per sample.
            moments=pd.DataFrame(dict(P0=(y.B==0),F=y.fraction,
                    p=y.B/N,mean_B=y.B,top=(y['rank']<=N/4),prefix=y.pre/N,
                    random_order=(N-y.B)/(N*(1+y.B)),close=y.gaps.map(lambda z:sum(d==1 for d in z)),
                    ngaps=y.gaps.map(len),gap_sum=y.gaps.map(sum)))
            for lag in [1,2,4,8]:
                moments[f'joint{lag}']=(flags[:,lag:]*flags[:,:-lag]).mean(axis=1)
            vals=pd.DataFrame(np.vstack([moments.mean(),w@moments.to_numpy(dtype=float)]),columns=moments.columns)
            vals['m']=ratio(vals.F-vals.P0,1-vals.P0)
            vals['iid_P0']=(1-vals.p)**N
            vals['iid_F']=(1-vals.p)*(1-vals.iid_P0)/(N*vals.p)
            vals['iid_diff']=vals.F-vals.iid_F
            vals['order_diff']=vals.F-vals.random_order
            vals['gap_mean']=ratio(vals.gap_sum,vals.ngaps)
            vals['adjacent']=ratio(vals.close,vals.ngaps)
            for lag in [1,2,4,8]:
                vals[f'corr{lag}']=(vals[f'joint{lag}']-vals.p**2)/(vals.p*(1-vals.p))
            estimates[N]=vals
            summaries.append(dict(source=source,N=N,n=n,without=(y.B==0).sum(),with_B=len(y0),
                rank_median=y0['rank'].median(),rank_mean=y0['rank'].mean(),max_pre=y.pre.max(),
                **estimate(vals.iloc[0],vals.iloc[1:])))
            for lag in [1,2,4,8]:
                col=vals[f'corr{lag}']
                lo,hi=ci(col[1:])
                lagrows.append(dict(source=source,N=N,lag=lag,corr=col.iloc[0],lo=lo,hi=hi))
            counter=Counter(d for z in y.gaps for d in z)
            p=vals.p.iloc[0]
            pred=[(N-d)*p*p*(1-p)**(d-1) for d in range(1,N)]
            for d,value in enumerate(pred,1):
                gaps.append(dict(source=source,N=N,d=d,count=counter[d],
                    fraction=counter[d]/counter.total(),iid=value/sum(pred)))
        for a,b in [(24,48),(48,96),(96,192),(24,192)]:
            x,y=estimates[a],estimates[b]
            diff=pd.DataFrame(dict(total=x.F-y.F,occurrence=(x.P0-y.P0)*(1-(x.m+y.m)/2),
                location=(x.m-y.m)*(1-(x.P0+y.P0)/2),
                first_occurrence=(x.P0-y.P0)*(1-x.m),last_occurrence=(x.P0-y.P0)*(1-y.m)))
            assert (abs(diff.total-diff.occurrence-diff.location).dropna()<1e-12).all()
            parts.append(dict(source=source,smaller=a,larger=b,**estimate(diff.iloc[0],diff.iloc[1:])))
    for name,data in [('size_summary',summaries),('decomposition',parts),('gaps',gaps),('correlations',lagrows)]:
        table(path/(name+'.csv'),data)
    return frame


def main():
    t=perf_counter()
    refs={stage:identity(stage)[0] for stage in ['pilot','audit','average','paired','size']}
    key=hashlib.sha256((json.dumps(refs)+digest(Path(__file__))).encode()).hexdigest()[:12]
    path=OUT/('analysis-'+key)
    path.mkdir(exist_ok=True)
    dump(path/'manifest.json',dict(run_id=path.name,inputs=refs,sha256=digest(Path(__file__)),plan=PLAN))
    boot=Bootstrap()
    b,f,r,n,c=extract(path)
    pulses(path,b,boot)
    clocks(path,r,n,boot)
    impact(path,f,boot)
    z=sizes(path,boot)
    diagnostics=[]
    for arm,g in [*c.groupby('arm'),*z.groupby('source')]:
        diagnostics.append(dict(arm=arm,comparisons=len(g),unresolved=(g.reason=='limit').sum() if 'reason' in g else
             (g.certificate=='limit').sum(),extended=(g.limit>4096).sum(),
             latest=g.end.max() if 'end' in g else g.t_end.max()))
    table(path/'checks.csv',diagnostics)
    end(path,t,periodic_pairs=len(b),clock_conditions=len(n),pulse_conditions=len(f),sizes=len(z))
    dump(OUT/'active.json',dict(**refs,analysis=path.name))
    print(read(path/'status.json'))

if __name__=='__main__':
    main()
