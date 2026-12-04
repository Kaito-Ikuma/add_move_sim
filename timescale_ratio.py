"""Decision and movement clocks. See outputs/timescale_ratio/results.md."""
import argparse
import csv
import json
import os
import sys
from collections import Counter
from math import exp, log
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy.optimize import brentq
from density_relaxation import CLOSURE
from field_comparison import write_csv
from nd_pilot import make_sample
from phase_prediction import decision_orbit
from transport_diagnostics import ROOT

OUT = ROOT/"outputs/timescale_ratio"
OLD = ROOT/"outputs/density/relaxation"
NDS = (1,2,3,4,8,16)
sys.path.insert(0, os.environ.get("LOCAL_GAUSSIAN_CLOSURE", str(CLOSURE)))


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def paired(update, control, pulse, orbit, limit):
    """n=0 is the completed pulse. Repeating the ordered pair certifies its future."""
    rows, seen = [], {}
    for n in range(limit+1):
        key = control, pulse
        if key in seen:
            offset = seen[key]
            cycle = [r[1] for r in rows[offset:]]
            if control == pulse:
                kind = "rejoined" if rows[0][0] != rows[0][1] else "silent"
            elif pulse in orbit:
                kind = "phase_shift"
            else:
                kind = "other_attractor"
            return rows, kind, offset, len(cycle)
        seen[key] = n
        rows.append(key)
        control, pulse = update(control), update(pulse)
    return rows, "unresolved", None, None


def binary_seed(seed, ks, amplitudes, limit):
    sample, ring = make_sample(seed)
    states, cyc = decision_orbit(ring,sample["s"],.35,4096)
    if not cyc:
        raise RuntimeError(f"baseline orbit unresolved: {seed}")
    orbit = states[cyc["transient"]:cyc["transient"]+cyc["period"]]
    cases, series = [], []
    for phase, old in enumerate(orbit):
        for k in ks:
            mode = np.cos(2*np.pi*k*np.arange(24)/24)
            for eps in amplitudes:
                pulse = tuple(ring.update(old,.35+eps*v)[i] for i,v in enumerate(mode))
                update = lambda s: ring.update(s,.35)
                pairs, kind, start, period = paired(update,update(old),pulse,orbit,limit)
                meta = dict(seed=seed,h=.35,k=k,eps=eps,period=len(orbit),phase=phase)
                trace = []
                for n,(a,b) in enumerate(pairs):
                    diff = np.subtract(b,a)
                    plus = sum(1<<i for i in np.where(diff>0)[0].tolist())
                    minus = sum(1<<i for i in np.where(diff<0)[0].tolist())
                    amp = float(diff@mode/(mode@mode))
                    trace.append(dict(**meta,n=n,A=amp,ham=np.count_nonzero(diff),
                                      plus_mask=plus,minus_mask=minus,ctrl_phase=(phase+n+1)%len(orbit),
                                      pulse_phase=orbit.index(b) if b in orbit else None))
                series.extend(trace)
                initial = trace[0]
                result = dict(**meta,kind=kind,pair_start=start,pair_period=period,
                              first_equal=next((r["n"] for r in trace if not r["ham"]),None),
                              ham0=initial["ham"],A0=initial["A"],
                              missing_reason=("silent" if not initial["ham"] else "cancellation")
                              if abs(initial["A"])<1e-14 else "")
                for nd in NDS:
                    index = nd if nd<len(trace) else start+(nd-start)%period
                    result[f"R{nd}"] = None if result["missing_reason"] else abs(trace[index]["A"]/initial["A"])
                    result[f"H{nd}"] = trace[index]["ham"]
                cases.append(result)
    return cases, series


def pilot():
    start = perf_counter()
    cases, traces = [], []
    for seed in range(101,104):
        c,s = binary_seed(seed,(0,1),(.01,.03,.05),128)
        cases.extend(c)
        traces.extend(s)
    prior = read(OLD/"binary.csv")
    for r in prior:
        c = next(x for x in cases if x["k"]==1 and
                 (x["seed"],x["phase"],x["eps"])==(int(r["seed"]),int(r["phase"]),float(r["eps"])))
        assert c["ham0"]==int(r["count"]) and abs(c["A0"]-float(r["signed_amplitude"]))<1e-14
    write_csv(OUT/"pilot_trace.csv",traces)
    write_csv(OUT/"pilot.csv",cases)
    print("seconds",perf_counter()-start,"uniform responding seeds",
          {e:len({x["seed"] for x in cases if x["eps"]==e and x["k"]==0 and x["ham0"]}) for e in (.01,.03,.05)})


def binary():
    plan=json.loads((OUT/"sampling.json").read_text())
    cache=OUT/"binary_seeds"
    cache.mkdir(exist_ok=True)
    cases, traces=[],[]
    for seed in range(plan["first"],plan["last"]+1):
        path=cache/f"{seed}.json"
        if not path.exists():
            result=binary_seed(seed,(0,),plan["amplitudes"],plan["limit"])
            tmp=path.with_suffix(".tmp")
            tmp.write_text(json.dumps(result,default=int,separators=(",",":")))
            tmp.replace(path)
        c,s=json.loads(path.read_text())
        cases.extend(c)
        traces.extend(s)
    write_csv(OUT/"binary.csv",cases)
    write_csv(OUT/"binary_trace.csv",traces)
    rates=[]
    for eps in plan["amplitudes"]:
        group=[x for x in cases if x["eps"]==eps]
        seeds={x["seed"] for x in group}
        responding={x["seed"] for x in group if x["ham0"]}
        persistent={x["seed"] for x in group if x["kind"] in ("other_attractor","phase_shift")}
        rates.append(dict(eps=eps,seeds=len(seeds),responding=len(responding),
                 response_fraction=len(responding)/len(seeds),persistent=len(persistent),
                 persistent_fraction=len(persistent)/len(seeds),phase_pairs=len(group),
                 **{name:sum(x["kind"]==name for x in group) for name in
                    ("silent","rejoined","phase_shift","other_attractor","unresolved")}))
    write_csv(OUT/"response_rates.csv",rates)


def closure():
    from src.kernel import build_powerlaw_kernel
    from src.model import gaussian_map_step
    from src.observables import relaxation_time
    kernel=np.fft.rfft(build_powerlaw_kernel(24,4,.2))
    traces, rows=[],[]
    for old in read(OLD/"closure.csv"):
        k, eps=int(old["k"]),float(old["eps"])
        mode=np.cos(2*np.pi*k*np.arange(24)/24)
        u=eps*mode
        amps=[]
        for n in range(33):
            a=float(u@mode/(mode@mode))
            amps.append(a)
            traces.append(dict(k=k,eps=eps,n=n,A=a))
            u=gaussian_map_step(u,kernel,.45,0,0,.45)
        pred=float(old["ratio"])
        assert abs(amps[1]/amps[0]-pred)<1e-12
        assert min(amps)>1e-14
        fit=-1/np.polyfit(range(33),np.log(np.abs(amps)),1)[0]
        for nd in NDS:
            rows.append(dict(k=k,eps=eps,Nd=nd,A0=amps[0],A=amps[nd],R=abs(amps[nd]/amps[0]),
                             lambda_saved=pred,R_pred=pred**nd,n_fit=fit,epsilon_fit=fit/nd,
                             n_pred=float(relaxation_time(np.array([pred]))[0])))
    write_csv(OUT/"closure_trace.csv",traces)
    write_csv(OUT/"closure.csv",rows)


def spinodal():
    from src.fixed_point import numerical_spinodal,continue_uniform
    from src.model import uniform_map,uniform_map_derivative,mu_from_parameters,gaussian_map_step
    from src.kernel import build_powerlaw_kernel
    mu=mu_from_parameters(2,1)
    sp=numerical_spinodal(2,1,0,mu)
    kernel=build_powerlaw_kernel(24,4,.2)
    assert abs(sum(kernel)-1)<1e-14
    rows,cross,traces=[],[],[]
    def measure(delta,nd,eps):
        h=sp.h-delta
        u=continue_uniform(np.array([h]),mu,0,1,tolerance=1e-15)[0]
        params=dict(mu=mu,phi_bar=0,h=h,sigma_eff=1)
        lam=float(uniform_map_derivative(u,**params))
        residual=abs(float(uniform_map(u,**params))-u)
        assert 0<lam<1 and residual<1e-14 and u<sp.u
        x=u+eps
        trajectory=[x-u]
        for _ in range(nd):
            x=float(uniform_map(x,**params))
            trajectory.append(x-u)
        if nd==16:
            y=np.full(24,u+eps)
            for _ in range(nd):
                y=gaussian_map_step(y,np.fft.rfft(kernel),**params)
            assert max(abs(y-x))<1e-13
        r=abs(trajectory[-1]/trajectory[0])
        row=dict(Nd=nd,delta=delta,hsp=sp.h,h=h,u=u,residual=residual,lam=lam,eps=eps,
                 A0=trajectory[0],A=trajectory[-1],R=r,R_pred=lam**nd,
                 branch_switched=x>sp.u and x>u+eps,
                 n_fit=-1/np.polyfit(range(nd+1),np.log(np.maximum(np.abs(trajectory),1e-300)),1)[0]
                 if min(map(abs,trajectory))>1e-14 else None)
        traces.extend(dict(Nd=nd,delta=delta,eps=eps,n=n,A=a) for n,a in enumerate(trajectory))
        rows.append(row)
        return row
    for nd in (16,4,8,32,64):
        for eps in (1e-5,1e-6,1e-7):
            grid=np.geomspace(1e-5,.2,24)
            measured=[measure(d,nd,eps) for d in grid]
            low,high=next((a,b) for a,b in zip(measured,measured[1:]) if a["R"]>exp(-1)>b["R"])
            for _ in range(13):
                m=measure((low["delta"]*high["delta"])**.5,nd,eps)
                if m["R"]>exp(-1):
                    low=m
                else:
                    high=m
            def theory(d):
                h=sp.h-d
                u=continue_uniform(np.array([h]),mu,0,1)[0]
                return -nd*log(uniform_map_derivative(u,mu,0,h,1))-1
            pred=brentq(theory,grid[0],grid[-1])
            cross.append(dict(Nd=nd,eps=eps,lo=low["delta"],hi=high["delta"],Rlo=low["R"],
                              Rhi=high["R"],delta_lambda=pred))
    write_csv(OUT/"spinodal.csv",rows)
    write_csv(OUT/"crossings.csv",cross)
    write_csv(OUT/"spinodal_trace.csv",traces)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("stage",choices=("pilot","closure","spinodal","binary","transport","render"))
    stage=p.parse_args().stage
    OUT.mkdir(exist_ok=True)
    if stage in ("transport","render"):
        import timescale_transport
        getattr(timescale_transport,stage)()
    else:
        globals()[stage]()
