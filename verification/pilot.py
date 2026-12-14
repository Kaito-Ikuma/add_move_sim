"""Exploratory cohorts and timing. Never pooled with confirmation."""
from collections import Counter
import json, resource, sys
from time import perf_counter
from pathlib import Path
from .engine import experiment

def report():
    results=[]
    for h in (0.,.35,.7,1.05):
        t=perf_counter()
        counts=Counter()
        for seed in range(4100,4132):
            r=experiment(seed,h,[1,2,3,4,8,16],
                [('first',4,d) for d in (.05,.1,-.1)]+[('early',4,.1),('cycle',4,.1),('first',1,.1)])
            counts['clock_changed']+=len({a['final'] for a in r['controls'].values()})>1
            for k,v in r['tests'].items():
                counts[k+'_'+v['group']]+=1
        results.append(dict(h=h,seconds=perf_counter()-t,counts=counts,rss=resource.getrusage(0).ru_maxrss))
    for N in (24,48,96,192):
        r=experiment(4200+N,.7,[1],[],N=N,regular=True)
        results.append(dict(N=N,seconds=r['seconds'],rss=resource.getrusage(0).ru_maxrss,
                            period=r['p'],stop=r['controls']['1_0']['certificate']))
    print(json.dumps(results,indent=2))
if __name__=='__main__':
    report()
