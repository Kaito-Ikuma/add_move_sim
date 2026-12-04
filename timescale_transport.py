"""Trial-aligned comparison and figures drawn exclusively from saved tables."""
import json
from collections import Counter
from math import exp
import numpy as np
from density_study import placement
from field_comparison import case_id, write_csv
from movement import Person,Corridor
from nd_pilot import make_sample
from phase_prediction import decision_orbit,predict
from stop_propagation import two_body
from timescale_ratio import OUT,ROOT,read


def intervals(flags):
    start=None
    for i,yes in enumerate([*flags,False]):
        if yes and start is None:
            start=i
        if not yes and start is not None:
            yield start,i
            start=None


def transport():
    records=read(ROOT/"outputs/phase_prediction/existing.csv")
    binary=read(OUT/"binary.csv")
    curves=json.loads((ROOT/"outputs/field_comparison/series.json").read_text())
    density=json.loads((ROOT/"outputs/density/series.json").read_text())
    assert len(records)+len(read(ROOT/"outputs/phase_prediction/new_seeds.csv"))==220
    pure_saved=read(ROOT/"outputs/density/pure_people.csv")
    assert len(density)==135
    summary,events,history,individuals=[],[],[],[]
    for r in records:
        seed,h,nd=int(r["seed"]),float(r["h"]),int(r["nd"])
        if not (h==.35 or (seed==102 and h==0)) or nd not in (1,2,4):
            continue
        sample,ring=make_sample(seed)
        states,cycle=decision_orbit(ring,sample["s"],h,4096)
        for span in ([0,96,48,32] if seed==102 and h==.35 and nd==1 else [0]):
            initial=(placement(ring.ids,span) if span else
                     tuple(Person(pid,x) for pid,x in zip(ring.ids,sample["positions"])))
            road=Corridor(112 if span else 64,"absorbing")
            pred=predict(road,initial,states,cycle,nd)
            assert pred["predicted_final"]==int(r["verified_final"])
            key=(f"density-{seed}-h{h:.2f}-nd{nd}-span{span}" if span else case_id(seed,h,nd))
            ref=(density if span else curves)[key]
            people=initial
            attempts=[]
            pure=initial
            pure_counts=Counter()
            pure_times={}
            for t in range(1,201):
                n=t*nd
                idx=n if n<cycle["transient"] else cycle["transient"]+(n-cycle["transient"])%cycle["period"]
                step=road.step(people,states[idx])
                people=step.people
                attempts.append(step.attempts)
                ctrl=road.step(pure,(1,)*24)
                pure=ctrl.people
                pure_counts.update(ctrl.counts)
                pure_times.update({a.id:t for a in ctrl.attempts if a.exited})
                exits=sum(not p.active for p in people)
                assert exits==ref["arrivals"][t] and all(v==ref[k][t] for k,v in step.counts.items())
                history.append(dict(run=key,t=t,n=n,phase=idx-cycle["transient"] if idx>=cycle["transient"] else None,
                                    exits=exits,pure_exits=sum(not p.active for p in pure),**step.counts))
            if span:
                saved=[x for x in pure_saved if float(x["rho"])==24/span]
                assert all(p.position==int(x["initial"]) and pure_times[p.id]==int(x["exit_t"])
                           for p,x in zip(initial,saved,strict=True))
                assert pure_counts["exclusion_stop"]==sum(int(x["exclusion_stop"]) for x in saved)
            for j,p in enumerate(initial):
                a=[v[j] for v in attempts]
                first=next((i for i,x in enumerate(a,1) if x.reason=="move"),None)
                individuals.append(dict(run=key,id=p.id,initial=p.position,distance=road.length+1-p.position,
                      first_step=first,exit=next((i for i,x in enumerate(a,1) if x.exited),None),
                      pure_exit=pure_times[p.id]))
            for j in range(23):
                pairs=[(v[j],v[j+1]) for v in attempts]
                flags=[a.active_before and b.active_before and a.s==1 and b.s==-1 for a,b in pairs]
                for start,end in intervals(flags):
                    a,b=pairs[start]
                    gap=b.old_position-a.old_position-1
                    k=end-start
                    blocks=sum(x.reason=="exclusion_stop" for x,_ in pairs[start:end])
                    assert blocks==max(0,k-gap)
                    after=pairs[end] if end<len(pairs) else None
                    cause=("window" if after is None else "exit" if not all(x.active_before for x in after)
                           else "sign_change")
                    release=after and after[1].active_before and after[1].s==1
                    post=(int(after[0].reason=="exclusion_stop") if release else None)
                    events.append(dict(run=key,rear=a.id,front=b.id,start=start+1,K=k,g=gap,
                        first_adjacent_pretrial=start+gap+1 if k>gap else None,contact_trials=blocks,
                        blocks=blocks,post_release_block=post,end_reason=cause))
            longest=max((end-start for j in range(24) for start,end in intervals(
                           [v[j].reason=="intention_stop" for v in attempts])),default=0)
            group=[x for x in binary if int(x["seed"])==seed and h==float(x["h"])
                   and float(x["eps"])==.05]
            # Pre-pulse phase is the state immediately before the sampled periodic update.
            pre=[(ph-1)%cycle["period"] for ph in pred["phases"]]
            matched=[x for x in group if int(x["phase"]) in pre]
            summary.append(dict(run=key,seed=seed,h=h,Nd=nd,span=span,period=cycle["period"],
                 phases=" ".join(map(str,pred["phases"])),pre_phases=" ".join(map(str,pre)),
                 response_classes=" ".join(x["kind"] for x in matched) or "unmatched",
                 mean_H_at_Nd=np.mean([int(x[f"H{nd}"]) for x in matched]) if matched else None,
                 mean_R_at_Nd=np.mean([float(x[f"R{nd}"]) for x in matched if x[f"R{nd}"]])
                 if any(x[f"R{nd}"] for x in matched) else None,
                 longest_intention=longest,intention=sum(ref["intention_stop"]),blocks=sum(ref["exclusion_stop"]),
                 pure_blocks=pure_counts["exclusion_stop"],first_exit=r["first_exit_t"] if not span else
                 next((t for t,n in enumerate(ref["arrivals"]) if n),None),
                 exits200=ref["arrivals"][-1],final=pred["predicted_final"],blocker=pred["blocker_id"]))
    contacts=[dict(run=x["run"],rear=x["rear"],front=x["front"],start=x["first_adjacent_pretrial"],
                   g=0,K=x["contact_trials"],blocks=x["blocks"],post_release_block=x["post_release_block"],
                   end_reason=x["end_reason"]) for x in events if x["contact_trials"]]
    write_csv(OUT/"contacts.csv",contacts)
    assert two_body(2,2)[1]==(2,3,3,1)
    for name,data in (("transport",summary),("intervals",events),("moves",history),("people",individuals)):
        write_csv(OUT/f"{name}.csv",data)


def render():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd
    def df(name):
        return pd.read_csv(OUT/f"{name}.csv")
    def save(fig,name):
        fig.tight_layout()
        fig.savefig(OUT/f"{name}.svg")
        plt.close(fig)
    fig,ax=plt.subplots()
    for k,g in df("closure_trace").query("eps==.001").groupby("k"):
        ax.semilogy(g.n,g.A/g.A.iloc[0],label=f"k={k}")
        points=g[g.n.isin([1,2,3,4,8,16])]
        ax.scatter(points.n,points.A/g.A.iloc[0])
    ax.axhline(exp(-1),ls="--",color="grey")
    ax.axhline(.05,ls=":",color="grey")
    ax.set(xlabel="Decision updates since release",ylabel="Amplitude / initial amplitude")
    ax.legend()
    save(fig,"clock")
    fig,ax=plt.subplots()
    for nd,g in df("spinodal").query("eps==1e-7").groupby("Nd"):
        g=g.sort_values("delta")
        ax.semilogx(g.delta,g.R,label=f"Nd={nd}")
    ax.axhline(exp(-1),ls="--",color="black")
    ax.set(xlabel="Distance below spinodal",ylabel="Measured residual")
    ax.legend()
    save(fig,"slowdown")
    fig,ax=plt.subplots()
    g=df("crossings").query("eps==1e-7").sort_values("Nd")
    mid=(g.lo*g.hi)**.5
    ax.loglog(g.Nd,mid,"o",label="Measured crossing")
    ax.loglog(g.Nd,g.delta_lambda,"+",ms=12,label="Local derivative")
    ax.loglog(g.Nd,mid.iloc[-1]*(64/g.Nd)**2,"--",label="Slope −2, anchored at 64")
    ax.set(xlabel="Decision updates per trial",ylabel="Crossing distance")
    ax.legend()
    save(fig,"scaling")
    b=df("binary")
    fig,axes=plt.subplots(1,2,figsize=(10,4))
    counts=b.groupby(["eps","kind"]).size().unstack(fill_value=0)
    counts.plot.bar(stacked=True,ax=axes[0],rot=0)
    axes[0].set(xlabel="Pulse amplitude",ylabel="Number of phase pairs")
    tr=df("binary_trace")
    for kind,g in b[b.kind!="silent"].groupby("kind"):
        row=g.sort_values("first_equal",ascending=False).iloc[0]
        data=tr[(tr.seed==row.seed)&(tr.eps==row.eps)&(tr.phase==row.phase)]
        y=data.ham.to_list()
        y=[y[n] if n<len(y) else y[int(row.pair_start+(n-row.pair_start)%row.pair_period)] for n in range(17)]
        axes[1].step(range(17),y,where="post",label=f"{kind}, seed {int(row.seed)}")
    axes[1].set(xlabel="Free updates after pulse",ylabel="Mismatched IDs")
    axes[1].legend(fontsize=8)
    save(fig,"binary_response")
    fig,axes=plt.subplots(1,2,figsize=(9,4),sharey=True)
    data=df("moves")
    for ax,h in zip(axes,(0,.35)):
        for nd in (1,2,4):
            g=data[data.run==case_id(102,h,nd)]
            ax.step(g.t,g.exits,where="post",label=f"Nd={nd}")
        ax.set(title=f"seed 102, h={h}",xlabel="Movement trial",xlim=(0,100))
        ax.legend()
    axes[0].set_ylabel("Cumulative exits")
    save(fig,"transport_phase")
