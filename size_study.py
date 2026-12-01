"""Audit matched interventions and measure fixed-disorder size dependence."""
import argparse
import csv
import json
import resource
import subprocess
import sys
from pathlib import Path
from random import Random
from statistics import mean, stdev, median
from time import perf_counter

from decisions import Disorder, SocialRing
from field_comparison import write_csv
from movement import Corridor, Person
from phase_prediction import decision_orbit, predict, verify
import stop_propagation as stop

OUT = stop.ROOT / "outputs/size_study"
SIZES = (24, 48, 96, 192)
PILOT = Path.home() / ".codex/.chatgpt-projects/g-p-68edb835b1708191a7d83262f8f9e931/output/transport_report_1126/size/pilot.csv"


def read(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def audit():
    import matplotlib.pyplot as plt
    pairs = read(stop.OUT / "two_body.csv")
    assert {(int(r["gap"]), int(r["duration"])) for r in pairs} == {
        (g, d) for g in range(7) for d in range(9)}
    for r in pairs:
        g, d = int(r["gap"]), int(r["duration"])
        observed = tuple(int(r[k]) if r[k] else None for k in
                         ("observed_adjacent_t", "observed_first_block", "observed_restart", "observed_total_blocks"))
        assert stop.theoretical(g, d) == observed == stop.two_body(g, d)[1]
    people = read(stop.OUT / "single_people.csv")
    cases = read(stop.OUT / "single_cases.csv")
    assert len(cases) == 27 and len(people) == 648
    reclassified = []
    for row in cases:
        span = int(24 / float(row["rho"]))
        target = row["targets"]
        idx = stop.IDS.index(target)
        duration = int(row["duration"])
        base = stop.controls(span)
        case = stop.forced(span, (target,), duration)
        detail = stop.changes(base, case, (target,), row["run_id"])
        saved = [r for r in people if r["run_id"] == row["run_id"]]
        for a, b in zip(detail, saved, strict=True):
            assert all(str(v) == b[k] if v is not None else b[k] == "" for k, v in a.items())
        summary = stop.summary(span, (target,), duration, detail)
        assert all(str(v) == row[k] if v is not None else row[k] == "" for k,v in summary.items())
        row["target_delay"] = detail[idx]["delta_exit"]
        for t in range(duration):
            a, b = (log["trials"][t]["people"][idx] for log in (base, case))
            if a["reason"] == "exclusion_stop":
                assert b["reason"] == "intention_stop"
                reclassified.append(dict(run_id=row["run_id"], id=target, trial=t+1,
                                         control_cell=a["old_position"], case_cell=b["old_position"],
                                         same_cell=a["old_position"] == b["old_position"]))
        if span == 48 and target == "P12" and duration == 4:
            fig, ax = plt.subplots(figsize=(7, 4), layout="constrained")
            for j in (9, 10, 11, 12):
                color = f"C{j-9}"
                for log, style in ((base, "--"), (case, "-")):
                    y = [log["initial"][j]["position"]] + [tr["people"][j]["new_position"]
                          for tr in log["trials"][:8]]
                    ax.plot(range(9), y, style, color=color, marker="." if style=="-" else None,
                            label=stop.IDS[j] if style == "-" else None)
            event = detail[10]["first_extra_block"]
            cell = case["trials"][event-1]["people"][10]["new_position"]
            ax.scatter(event, cell, s=85, facecolors="none", edgecolors="black", zorder=4)
            ax.annotate(f"P11 first blocked (trial {event})", (event, cell), (3, 69),
                        arrowprops=dict(arrowstyle="->"))
            ax.set(xlabel="Movement trial (post-update)", ylabel="Cell",
                   title="P12 stops on trials 1–4   |   solid: intervention, dashed: control")
            ax.legend(ncol=4)
            fig.savefig(OUT/"first_follower.svg")
            plt.close(fig)
    write_csv(OUT/"single_cases.csv", cases)
    write_csv(OUT/"reclassified_trials.csv", reclassified)


def geometry(m):
    return Corridor(2*m+16, "absorbing"), tuple(Person(str(i), 2*(i+1)) for i in range(m))


def forced_size(m):
    road, initial = geometry(m)
    center = m//2-1
    runs = []
    for d in (0, 12):
        people = initial
        times = [None]*m
        for t in range(1, 4097):
            step = road.step(people, tuple(-1 if i == center and t <= d else 1 for i in range(m)))
            people = step.people
            for i, a in enumerate(step.attempts):
                if a.exited:
                    times[i] = t
            if all(x is not None for x in times):
                break
        assert None not in times
        runs.append(times)
    base, case = runs
    delta = [b-a for a,b in zip(base,case)]
    followers = delta[:center]
    return dict(M=m, center_from_rear=center+1, followers=center, target_delay=delta[center],
                delayed=sum(x>0 for x in followers), sum_delay=sum(followers),
                fraction_delayed=mean(x>0 for x in followers), mean_delay=mean(followers),
                base_clearance=max(base), case_clearance=max(case), clearance_delta=max(case)-max(base))


def sample(m, seed, save_trace=False):
    road, people = geometry(m)
    ring = SocialRing.sample(tuple(p.id for p in people), 4, .2, Disorder(.45,.25,0,.45,.7,seed))
    rng = Random(seed+1000)
    initial = tuple(rng.choice((-1,1)) for _ in people)
    states, cycle = decision_orbit(ring, initial, .7, 4096)
    p = predict(road, people, states, cycle, 1)
    actual, _ = verify(road, people, initial, lambda s: ring.update(s,.7), 1, 4096, 0)
    rank = None
    if p and p["blocker_id"] is not None:
        rank = 1 + sum(x > p["blocker_cell"] for x in p["prefix_positions"].values())
        assert p["predicted_final"] == p["prefix_exits"] + rank - 1
    pred, direct = p.get("predicted_final"), actual["verified_final"]
    if pred is not None and direct is not None:
        assert pred == direct
    if save_trace:
        frames = []
        state = initial
        for t in range(actual["certificate_t"]+1):
            frames.append(dict(trial=t, intentions=state,
                               cells=[a.position if a.active else None for a in people]))
            if t < actual["certificate_t"]:
                state = ring.update(state,.7)
                people = road.step(people,state).people
        assert sum(not a.active for a in people) == direct
        (OUT/"representative.json").write_text(json.dumps(dict(M=m, seed=seed, ids=ring.ids,
            exit_cell=road.length+1, frames=frames), separators=(",",":"))+"\n")
    return dict(M=m, seed=seed, first_periodic_trial=p.get("first_periodic_t"),
                period=p.get("period_n"), prefix_exits=p.get("prefix_exits"),
                blocker_id=p.get("blocker_id"), blocker_exit_rank=rank, predicted=pred,
                exits=direct, certificate=actual["certificate"], trial=actual["certificate_t"],
                repeat_from=actual["repeat_from_t"])


def benchmark():
    rows = []
    for m in SIZES:
        out = subprocess.check_output([sys.executable, __file__, "measure", str(m)], text=True)
        rows.append(json.loads(out))
    write_csv(OUT/"benchmark.csv", rows)


def batch(extra):
    path = OUT/"samples.csv"
    records = {(int(r["M"]),int(r["seed"])): r for r in read(path)} if path.exists() else {}
    reference = {(int(r["M"]),int(r["seed"])):r for r in read(PILOT)}
    for m in SIZES:
        for seed in range(2033 if extra else 2001, 2065 if extra else 2033):
            key = m, seed
            if key not in records:
                records[key] = sample(m,seed)
            r = records[key]
            if seed <= 2032:
                old = reference[key]
                assert str(r["exits"]) == old["eventual_exits"] and str(r["trial"]) == old["verification_step"]
            tmp = path.with_suffix(".tmp")
            write_csv(tmp, [records[k] for k in sorted(records)])
            tmp.replace(path)


def summarize():
    import matplotlib.pyplot as plt
    samples = read(OUT/"samples.csv")
    sample(192, 2001, save_trace=True)
    summaries = []
    fig, axes = plt.subplots(2, 2, figsize=(10,7), layout="constrained")
    for m, ax in zip(SIZES, axes.flat):
        for lo, hi in ((2001,2032),(2033,2064),(2001,2064)):
            rows = [r for r in samples if int(r["M"])==m and lo<=int(r["seed"])<=hi]
            if len(rows) != hi-lo+1:
                continue
            rates = [int(r["exits"])/m for r in rows if r["exits"]]
            ranks = [int(r["blocker_exit_rank"]) for r in rows if r["blocker_exit_rank"]]
            full = sum(r["predicted"]==r["exits"]==str(m) for r in rows)
            summaries.append(dict(M=m,first_seed=lo,last_seed=hi,n=len(rows),mean_exit=mean(rates) if rates else None,
                se=stdev(rates)/len(rates)**.5 if len(rates)>1 else None,
                no_blocker_full=full,full_fraction=full/len(rows),rank_n=len(ranks),
                median_rank=median(ranks) if ranks else None,zero_exit=rates.count(0),
                prefix_exit_samples=sum(int(r["prefix_exits"] or 0)>0 for r in rows),
                unknown_prediction=sum(not r["predicted"] for r in rows),
                unknown_direct=len(rows)-len(rates)))
            if hi-lo == 31:
                label=f"{lo}–{hi}"
                values=sorted(ranks)
                if values:
                    ax.step([0,*values,m], [0,*[i/len(rows) for i in range(1,len(values)+1)],
                            len(values)/len(rows)],where="post",label=f"{label}  (full {full}/{len(rows)})")
        ax.set(title=f"M = {m}",xlabel="First permanent blocker rank from exit",
               ylabel="Fraction of all samples at or below rank",xlim=(0,m),ylim=(0,1.02))
        ax.legend(fontsize=8)
    fig.savefig(OUT/"blocker_distribution.svg")
    plt.close(fig)
    write_csv(OUT/"statistics.csv", summaries)
    rows = read(OUT/"forced_size.csv")
    fig, axes = plt.subplots(1,2,figsize=(9,3.6),layout="constrained")
    for ax, key, label in zip(axes, ("sum_delay","mean_delay"), ("Total follower delay (person-trials)",
                                                         "Mean delay per follower (trials)")):
        ax.plot(SIZES,[float(r[key]) for r in rows],"o-")
        ax.set(xlabel="Population",ylabel=label,xticks=SIZES,ylim=(0,None))
    fig.savefig(OUT/"forced_size.svg")
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage",choices=["audit","benchmark","measure","forced","original","extra","summarize"])
    parser.add_argument("m",nargs="?",type=int)
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    if args.stage == "measure":
        start = perf_counter()
        r = sample(args.m,2001)
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        print(json.dumps(dict(M=args.m,seed=2001, seconds=perf_counter()-start,
              peak_process_MiB=peak/(2**20 if sys.platform=="darwin" else 1024),trial=r["trial"])))
    elif args.stage == "forced":
        write_csv(OUT/"forced_size.csv",[forced_size(m) for m in SIZES])
    elif args.stage in ("original","extra"):
        batch(args.stage=="extra")
    else:
        {"audit":audit,"benchmark":benchmark,"summarize":summarize}[args.stage]()
