"""Matched interventions in the synchronous absorbing corridor."""
import argparse
import csv
import json
from dataclasses import asdict
from itertools import count

from density_study import LENGTH, SPANS, person_counts, placement
from field_comparison import write_csv
from movement import Corridor, Person, REASONS
from trajectory import read_run
from transport_diagnostics import ROOT

OUT = ROOT / "outputs/stop_propagation"
IDS = tuple(f"P{i:02}" for i in range(1, 25))


def simulate(people, length, permissions, source, horizon=None):
    corridor = Corridor(length, "absorbing")
    log = {"format_version": 1, "settings": {"length": length, "boundary": "absorbing",
           "intention_source": source}, "initial": [asdict(p) for p in people], "trials": []}
    for t in count(1):
        step = corridor.step(people, permissions(t))
        people = step.people
        log["trials"].append({"time": t, "people": [asdict(a) for a in step.attempts]})
        if t == horizon or (horizon is None and not any(p.active for p in people)):
            return log


def forced(span, targets, duration):
    return simulate(placement(IDS, span), LENGTH,
                    lambda t: tuple(-1 if t <= duration and p in targets else 1 for p in IDS),
                    "外部指定の有限停止")


def theoretical(gap, duration):
    caught = duration >= gap
    return (gap if caught else None, gap+1 if caught else None,
            duration+1 if duration else None, max(0, duration+1-gap))


def two_body(gap, duration):
    log = simulate((Person("rear", 1), Person("front", gap+2)), 32,
                   lambda t: (1, -1 if t <= duration else 1), "二人系")
    adjacent = 0 if gap == 0 else None
    blocked = restart = None
    total = 0
    for trial in log["trials"]:
        rear, front = trial["people"]
        t = trial["time"]
        if (adjacent is None and front["active_after"] and
                front["new_position"] - rear["new_position"] == 1):
            adjacent = t
        if rear["reason"] == "exclusion_stop":
            blocked = blocked or t
            total += 1
        if duration and restart is None and front["reason"] == "move":
            restart = t
    return log, (adjacent, blocked, restart, total)


def trajectory_figure(path, logs, cutoff=None):
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(len(logs), 1, squeeze=False, figsize=(10, 3.4*len(logs)),
                             layout="constrained", sharex=True)
    for ax, (label, log) in zip(axes[:,0], logs.items()):
        tracks = {p["id"]: [(0,p["position"])] for p in log["initial"]}
        marks = {key: [] for key in ("intention_stop", "exclusion_stop", "exit")}
        for tr in log["trials"][:cutoff]:
            for r in tr["people"]:
                if r["active_before"]:
                    point = tr["time"], r["new_position"]
                    tracks[r["id"]].append(point)
                    key = "exit" if r["exited"] else r["reason"]
                    if key in marks:
                        marks[key].append(point)
        for points in tracks.values():
            ax.step(*zip(*points), where="post", color="#667b85", lw=0.9)
        for key, style, color in (("intention_stop","o","#ac442f"),("exclusion_stop","x","#255a9c"),
                                  ("exit","^","#007756")):
            points = marks[key]
            ax.scatter([p[0] for p in points], [p[1] for p in points],
                       marker=style, color=color, s=16, label=key.replace("_"," "))
        ax.set(title=label, ylabel="Physical cell")
        ax.legend(loc="upper left", ncol=3, fontsize=8)
    axes[-1,0].set_xlabel("Movement trial")
    fig.savefig(path)
    plt.close(fig)


def pairs():
    rows = []
    for g in range(7):
        for d in range(9):
            _, actual = two_body(g,d)
            expected = theoretical(g,d)
            row = {"gap":g, "duration":d, "match":actual == expected}
            for name, a, e in zip(("adjacent_t","first_block","restart","total_blocks"),actual,expected):
                row["observed_"+name], row["expected_"+name] = a,e
            rows.append(row)
    write_csv(OUT/"two_body.csv",rows)
    assert all(r["match"] for r in rows)
    trajectory_figure(OUT/"two_body.svg", {f"Initial gap {g}, stop duration {d}":two_body(g,d)[0]
                      for g,d in ((0,0),(2,2),(2,4))}, 10)


def save_log(path, log):
    path.write_text(json.dumps(log, ensure_ascii=False, separators=(",",":"))+"\n")


def load(path):
    return json.loads(path.read_text())


def counts(log):
    totals = [{key: sum(r["reason"] == key for r in t["people"]) for key in REASONS}
              for t in log["trials"]]
    return person_counts({**log, "initial": {"people": log["initial"]},
                          "trials": [{"t": r["time"], "people": r["people"]} for r in log["trials"]]}, totals)


def changes(base, case, targets, name):
    """Compare positions after each trial, using the exit cell after absorption."""
    old, new = counts(base), counts(case)
    pos0 = [p["initial"] for p in old]
    pos1 = pos0.copy()
    first = {}
    masked = {}
    first_block = {}
    max_t = max(len(base["trials"]),len(case["trials"]))
    for i in range(max_t):
        def rows(log):
            return log["trials"][i]["people"] if i<len(log["trials"]) else ()
        ref, alt = rows(base), rows(case)
        occupied = {r["old_position"]:r["id"] for r in alt if r["active_before"]}
        for j,p in enumerate(old):
            pid = p["id"]
            if ref and ref[j]["active_before"]:
                pos0[j] = ref[j]["new_position"]
            if alt and alt[j]["active_before"]:
                pos1[j] = alt[j]["new_position"]
                if alt[j]["reason"]=="exclusion_stop" and ref and ref[j]["reason"]=="move":
                    first_block.setdefault(pid,(i+1,occupied[alt[j]["old_position"]+1]))
                if (pid in targets and alt[j]["reason"]=="intention_stop" and ref
                        and ref[j]["reason"]=="exclusion_stop" and pos0[j]==pos1[j]):
                    masked.setdefault(pid,[]).append(i+1)
            if pos1[j]!=pos0[j]:
                first.setdefault(pid,i+1)
    output=[]
    for a,b in zip(old,new,strict=True):
        pid=a["id"]
        delta=None if None in (a["exit_t"],b["exit_t"]) else b["exit_t"]-a["exit_t"]
        ds=b["intention_stop"]-a["intention_stop"]
        de=b["exclusion_stop"]-a["exclusion_stop"]
        if delta is not None:
            assert delta==ds+de and a["move"]==b["move"]
        block, blocker=first_block.get(pid,(None,None))
        output.append(dict(run_id=name,id=pid,initial=a["initial"],base_exit=a["exit_t"],
                           case_exit=b["exit_t"],delta_exit=delta,delta_intention=ds,delta_exclusion=de,
                           base_intention=a["intention_stop"],base_exclusion=a["exclusion_stop"],
                           case_intention=b["intention_stop"],case_exclusion=b["exclusion_stop"],
                           base_final=a["final_cell"],case_final=b["final_cell"],
                           first_position_difference=first.get(pid),first_extra_block=block,
                           blocking_id=blocker,masked_trials=" ".join(map(str,masked.get(pid,[])))))
    return output


def summary(span,targets,d,details):
    followers=[r for r in details if r["id"]<max(targets) and r["id"] not in targets]
    delayed=[r for r in followers if r["delta_exit"]>0]
    first=min((r["first_position_difference"] for r in followers if r["first_position_difference"]),
              default=None)
    ranks=[IDS.index(pid)+1 for pid in targets]
    return dict(run_id=details[0]["run_id"],rho=24/span,targets=" ".join(targets),duration=d,
                cells=" ".join(str(r["initial"]) for r in details if r["id"] in targets),
                ahead=" ".join(str(24-k) for k in ranks),behind=" ".join(str(k-1) for k in ranks),
                mean_rank=sum(ranks)/len(ranks),frontmost_rank=max(ranks),
                first_follower_t=first,first_followers=" ".join(r["id"] for r in followers
                    if first and r["first_position_difference"]==first),
                delayed_ids=" ".join(r["id"] for r in delayed),delayed_count=len(delayed),
                follower_delay=sum(r["delta_exit"] for r in followers),
                all_delay=sum(r["delta_exit"] for r in details),
                mean_delay=sum(r["delta_exit"] for r in details)/24,
                clearance_delta=max(r["case_exit"] for r in details)-max(r["base_exit"] for r in details))


def controls(span):
    return load(OUT/f"control_span{span}.json")


def singles():
    import matplotlib.pyplot as plt
    all_rows, persons=[],[]
    fig,axes=plt.subplots(1,3,figsize=(11,3.6),layout="constrained",sharey=True)
    for span,ax in zip(SPANS,axes):
        base=forced(span,(),0)
        save_log(OUT/f"control_span{span}.json",base)
        with (ROOT/"outputs/density/pure_people.csv").open() as stream:
            saved=[r for r in csv.DictReader(stream) if float(r["rho"])==24/span]
        for p,r in zip(counts(base),saved,strict=True):
            assert p["id"]==r["id"] and all(p[k]==int(r[k]) for k in ("initial","exit_t",*REASONS))
        for pid in ("P24","P12","P01"):
            group=[]
            for d in (1,4,12):
                case=forced(span,(pid,),d)
                details=changes(base,case,(pid,),f"span{span}-{pid}-{d}")
                persons.extend(details)
                result=summary(span,(pid,),d,details)
                group.append(result)
                all_rows.append(result)
            ax.plot([1,4,12],[r["follower_delay"] for r in group],marker="o",label=pid)
        ax.set(title=f"Density {24/span:.2f}",xlabel="Forced stop duration",xticks=[1,4,12])
        ax.legend()
    axes[0].set_ylabel("Sum of follower exit delays (person-trials)")
    fig.savefig(OUT/"single_delay.svg")
    plt.close(fig)
    write_csv(OUT/"single_cases.csv",all_rows)
    write_csv(OUT/"single_people.csv",persons)


def groups():
    with (OUT/"single_people.csv").open() as stream:
        previously = list(csv.DictReader(stream))
    results, persons, extra = [], [], []
    for span in (48,32):
        base=controls(span)
        for d in (4,12):
            solo={}
            for pid in ("P08","P11","P12","P13","P16"):
                if pid=="P12":
                    solo[pid]={r["id"]:int(r["delta_exit"]) for r in previously
                               if r["run_id"]==f"span{span}-{pid}-{d}"}
                else:
                    details=changes(base,forced(span,(pid,),d),(pid,),f"span{span}-{pid}-{d}")
                    extra.extend(details)
                    solo[pid]={r["id"]:r["delta_exit"] for r in details}
            for label,targets in (("adjacent",("P11","P12","P13")),("spaced",("P08","P12","P16"))):
                case=forced(span,targets,d)
                name=f"span{span}-{label}-{d}"
                details=changes(base,case,targets,name)
                assert sum(r["case_intention"] for r in details)==3*d
                for r in details:
                    r["sum_single_delays"]=sum(solo[p][r["id"]] for p in targets)
                    r["interaction"]=r["delta_exit"]-r["sum_single_delays"]
                persons.extend(details)
                row=summary(span,targets,d,details)
                row.update(single_sum=sum(r["sum_single_delays"] for r in details),
                           interaction=sum(r["interaction"] for r in details))
                results.append(row)
                if span==48 and d==12:
                    save_log(OUT/f"{label}.json",case)
    write_csv(OUT/"group_cases.csv",results)
    write_csv(OUT/"group_people.csv",persons)
    write_csv(OUT/"additional_single_people.csv",extra)


def render():
    from transport_replay import write_html
    logs={name:load(OUT/f"{name}.json") for name in ("adjacent","spaced")}
    trajectory_figure(OUT/"three_people.svg",logs)
    panels=[]
    horizon=max(len(log["trials"]) for log in logs.values())
    for label,log in logs.items():
        restored=read_run(OUT/f"{label}.json")
        frames=[]
        for t in range(horizon+1):
            frame=restored[min(t,len(restored)-1)]
            rows=log["trials"][t-1]["people"] if 0<t<len(restored) else []
            frames.append(dict(n=t,t=t,phase="movement" if t else "initial",
                               intentions=[r["s"] for r in rows] if rows else [1]*24,
                               positions=frame.positions,counts=frame.counts if t<len(restored)
                               else dict.fromkeys(REASONS,0),cumulative_exits=frame.cumulative_exits,
                               exit_ids=[r["id"] for r in rows if r["exited"]]))
        panels.append(dict(run_id=f"span48-{label}-12",length=LENGTH,ids=IDS,frames=frames))
    write_html(OUT/"compare.html",panels,None,None,title="連続3人と離れた3人の停止",
               subtitle="密度0.50 ｜ 第1–12試行は外部指定の停止 ｜ 左 P11・12・13 ／ 右 P08・12・16")


def natural():
    from transport_diagnostics import restore_sample, load_pilot
    source=ROOT/"outputs/transport_replay/field-102-h0.00-nd1.json"
    log=load(source)
    truth=[tuple(r["s"] for r in tr["people"]) for tr in log["trials"]]
    ring=restore_sample(load_pilot()["samples"][1])
    social=list(ring.evolve(log["initial"]["s"],[0]*len(truth)))[1:]
    assert social==truth==[tuple(d["s"]) for d in log["decisions"]]
    # Earliest two-trial stop, then highest rank with an active follower.
    choices=[]
    for i,tr in enumerate(log["trials"][:-1]):
        for j,(a,b) in enumerate(zip(tr["people"],log["trials"][i+1]["people"])):
            if (a["reason"]==b["reason"]=="intention_stop" and
                    any(r["active_before"] for r in tr["people"][:j])):
                choices.append((i,-j))
    i,neg=min(choices)
    j=-neg
    altered=list(truth)
    for k in (i,i+1):
        values=list(truth[k])
        values[j]=1
        altered[k]=tuple(values)
    assert [(t+1,k) for t,(a,b) in enumerate(zip(truth,altered))
            for k in range(len(a)) if a[k]!=b[k]]==[(i+1,j),(i+2,j)]
    initial=tuple(Person(**p) for p in log["initial"]["people"])
    base,case=[simulate(initial,log["settings"]["length"],lambda t:seq[t-1],label,len(seq))
               for seq,label in ((truth,"固定乱れの保存意思"),(altered,"同じ社会履歴・移動許可だけ変更"))]
    assert all(a["people"]==b["people"] for a,b in zip(base["trials"],log["trials"],strict=True))
    target=IDS[j]
    details=changes(base,case,(target,),"natural-release")
    write_csv(OUT/"natural_people.csv",details)
    report={"run_id":log["run_id"],"id":target,"window":[i+1,i+2],"decision_updates_checked":len(social),
            "changed_position_ids":[r["id"] for r in details if r["first_position_difference"]],
            "changed_exit_ids":[r["id"] for r in details if r["base_exit"]!=r["case_exit"]],
            "first_changed_follower_t":min((r["first_position_difference"] for r in details
                if r["id"]<target and r["first_position_difference"]),default=None),
            "follower_exit_delta":sum(r["delta_exit"] or 0 for r in details if r["id"]<target),
            "base_unreached":sum(r["base_exit"] is None for r in details),
            "case_unreached":sum(r["case_exit"] is None for r in details),
            "target_trials":[case["trials"][k]["people"][j] for k in (i,i+1)]}
    save_log(OUT/"natural.json",report)
    print(report)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    stages={"pairs":pairs,"singles":singles,"groups":groups,"render":render,"natural":natural}
    parser.add_argument("stage",choices=stages)
    OUT.mkdir(exist_ok=True,parents=True)
    stages[parser.parse_args().stage]()
