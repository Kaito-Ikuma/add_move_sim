"""Fixed-label decision histories and two separate routes to the exit count."""
from dataclasses import dataclass, asdict
from functools import lru_cache
from hashlib import sha256
from math import ceil, cos, fsum, gcd, pi
from random import Random
from time import perf_counter

from decisions import Disorder, SocialRing
from movement import Corridor, Person
from nd_pilot import make_sample


@dataclass(frozen=True)
class Orbit:
    states: tuple
    start: int | None
    period: int | None
    limit: int

    def __call__(self, n):
        if n < len(self.states):
            return self.states[n]
        if self.period is None:
            raise IndexError("uncertified decision orbit")
        return self.states[self.start + (n-self.start) % self.period]


def orbit(s, update, prefix=(), cap=4096, extended=16384):
    seen, states = {}, list(prefix)
    for j in range(extended+1):
        if s in seen:
            return Orbit(tuple(states), seen[s], len(states)-seen[s], cap if j <= cap else extended)
        seen[s] = len(states)
        states.append(s)
        s = update(s)
    return Orbit(tuple(states), None, None, extended)


def realize(seed, N=24, regular=False):
    if regular:
        ids = tuple(map(str, range(N)))
        ring = SocialRing.sample(ids, 4, .2, Disorder(.45, .25, 0, .45, .7, seed))
        rng = Random(seed+1000)
        initial = tuple(rng.choice((-1,1)) for _ in ids)
        x = tuple(range(2, 2*N+1, 2))
    else:
        assert N == 24
        sample, ring = make_sample(seed)
        initial, x = sample["s"], tuple(sample["positions"])
    return ring, initial, x, 2*N+16


def signs(s):
    return ''.join('+' if v > 0 else '-' for v in s)


def fields(ring, s, h):
    return [fsum([h, -phi, *(a.weight*a.j*s[a.target] for a in row)])
            for phi, row in zip(ring.phi, ring.links)]


def difference(a, b):
    diff = [v-u for u,v in zip(a,b)]
    D = sum(map(bool, diff))
    N = len(a)
    mode = [cos(2*pi*i/N) for i in range(N)]
    A = fsum(x*y for x,y in zip(mode,diff))/fsum(x*x for x in mode)
    return dict(D=D, d=D/N, dm=sum(diff)/N, A1=A,
                plus=sum(1<<i for i,x in enumerate(diff) if x>0),
                minus=sum(1<<i for i,x in enumerate(diff) if x<0))


def pulse_pair(ring, h, base, update, u, dh):
    """u is the absolute decision index consumed by the pulse."""
    old = base(u-1)
    b = ring.update(old, h+dh)
    H = fields(ring, old, h)
    Hp = fields(ring, old, h+dh)
    ties = [i for i,(x,y) in enumerate(zip(H,Hp)) if x == 0 or y == 0]
    flipped = [i for i in range(len(old)) if base(u)[i] != b[i]]
    def sign(v, prior):
        return 1 if v>0 else -1 if v<0 else prior
    predicted = [i for i,x in enumerate(H) if
                 (sign(x,old[i]) != sign(Hp[i],old[i]) if i in ties
                  else min(0,-dh)<x<max(0,-dh))]
    assert flipped == predicted
    disturbed = orbit(b, update, tuple(base(n) for n in range(u)))
    seen, trace = {}, []
    first = start = period = shift = None
    kind = "unresolved"
    for n in range(16385):
        if n+u >= len(disturbed.states) and not disturbed.period:
            break
        a,b = key = base(n+u), disturbed(n+u)
        if key in seen:
            start = seen[key]
            period = n-start
            if a == b:
                kind = "silent" if first == 0 else "rejoined"
                shift = 0
            elif b in base.states[base.start:]:
                kind = "phase_shift"
                shift = (base.states.index(b) - base.states.index(a)) % base.period
            else:
                kind = "other_attractor"
            break
        seen[key] = n
        if a == b and first is None:
            first = n
        row = difference(a,b)
        row.update(n=n, absolute=u+n)
        ref = trace[0] if trace else row
        for k in ("dm","A1"):
            row["ratio_"+k] = abs(row[k]/ref[k]) if abs(ref[k])>1e-14 else None
        trace.append(row)
    assert trace[0]["dm"] == (1 if dh>0 else -1)*2*len(flipped)/len(old)
    # Field spread from the actual changed IDs, including cancellations.
    ctrl = fields(ring,base(u),h)
    change = [fsum(a.weight*a.j*(disturbed(u)[a.target]-base(u)[a.target])
                    for a in row) for row in ring.links]
    nextD = sum(sign(x,old_s) != sign(x+y,new_s)
                for x,y,old_s,new_s in zip(ctrl,change,base(u),disturbed(u)))
    assert nextD == sum(a!=b for a,b in zip(base(u+1),disturbed(u+1)))
    meta = dict(u=u,dh=dh,phase=(u-1-base.start)%base.period if u>base.start else None,
                base_start=base.start,p=base.period,pulse_start=disturbed.start,pulse_p=disturbed.period,
                pair_start=start,pair_p=period,shift=shift,cap=4096 if n<=4096 else 16384,
                D0=len(flipped),D1=nextD,first=first,kind=kind,ties=ties,
                margin=min((abs(x) for x in H if x*dh<0),default=None),
                initial_H=H,flipped=flipped,deltaH=change,trace=trace)
    return disturbed, meta


def forecast(seq, ids, x, L, nd, ell=0):
    if seq.period is None:
        return dict(predicted=None)
    first = max(1,ceil((seq.start-ell)/nd))
    road = Corridor(L,'absorbing')
    people = tuple(Person(i,a) for i,a in zip(ids,x))
    for t in range(1,first):
        people = road.step(people,seq(t*nd+ell)).people
    phases = [(t*nd+ell-seq.start)%seq.period
              for t in range(first,first+seq.period//gcd(nd,seq.period))]
    vectors = [signs(seq(seq.start+p)) for p in phases]
    active = sorted((i for i,a in enumerate(people) if a.active),
                    key=lambda i:-people[i].position)
    ranks = [j for j,i in enumerate(active,1) if all(s[i]=='-' for s in vectors)]
    blocks = [active[j-1] for j in ranks]
    cells = [people[i].position for i in blocks]
    B, M = len(blocks), len(active)
    gaps = [b-a for a,b in zip(ranks,ranks[1:])]
    flags = [int(i in blocks) for i in active]
    def cov(lag):
        if M <= lag:
            return None
        return sum((i-B/M)*(j-B/M) for i,j in zip(flags,flags[lag:]))/(M-lag)
    return dict(nc=seq.start,p=seq.period,first_t=first,phases=phases,signs=vectors,
                pre=len(ids)-M,active=M,entry=[p.position if p.active else None for p in people],
                B=B,rate=B/M if M else None,ranks=ranks,block_ids=[ids[i] for i in blocks],
                block_cells=cells,gaps=gaps,cell_gaps=[a-b for a,b in zip(cells,cells[1:])],
                cov1=cov(1),cov2=cov(2),cov4=cov(4),rank=ranks[0] if B else None,
                blocker=ids[blocks[0]] if B else None,
                predicted=len(ids)-M+ranks[0]-1 if B else len(ids))


def sequential(ring, s, x, L, h, nd, ell=0, u=None, dh=0, T=200, frames=False,
               limit=4096, extended=16384):
    """No phase or forecast input. Memoize individual deterministic transitions only."""
    update = lru_cache(maxsize=8192)(lambda state:ring.update(state,h))
    N = len(x)
    initial = x
    active = N
    positions = [x]
    reads = [s]
    exits, intention, exclusion = [None]*N, [0]*N, [0]*N
    events, history, E = [], [], [0]
    seen = {}
    certificate, repeat = "limit", None
    n = 0
    before = None
    for t in range(1,extended+1):
        while n < nd*t+ell:
            n += 1
            if n == u:
                before = (n,t,s,x)
                s = ring.update(s,h+dh)
            else:
                s = update(s)
        # None encodes inactive. IDs are in increasing physical order, no overtaking.
        new, actions = list(x), []
        for i,a in enumerate(x):
            if a is None:
                act = '.'
            elif s[i]<0:
                intention[i] += 1
                act = 'I'
            elif i+1<N and x[i+1]==a+1:
                exclusion[i] += 1
                act = 'X'
            elif a==L:
                new[i],exits[i],act = None,t,'E'
                events.append((t,i))
                active -= 1
                assert t == L+1-initial[i]+intention[i]+exclusion[i]
            else:
                new[i],act = a+1,'M'
            actions.append(act)
        x = tuple(new)
        positions.append(x)
        reads.append(s)
        history.append(''.join(actions))
        E.append(N-active)
        key = (x,s)
        # Allow a future pulse even when the pre-intervention configuration repeats.
        if u is None or n>=u:
            if active == 0:
                certificate = "all_exited"
                break
            if key in seen:
                repeat,certificate = seen[key],"joint_repeat"
                break
            seen[key] = t
    final = E[-1] if certificate!="limit" else None
    if t<T and final is not None:
        E += [final]*(T-t)
    def index(j):
        if j<=t:
            return j
        return t if repeat is None else repeat+1+(j-repeat-1)%(t-repeat)
    # Standardized stop counts use the common observation horizon T.
    stops = {c:sum(history[index(j)-1].count(c) for j in range(1,T+1))
             for c in "IX"} if T<=len(E)-1 else {}
    if frames:
        for j in range(1,t+1):
            people = tuple(Person(pid,a or L+1,a is not None) for pid,a in zip(ring.ids,positions[j-1]))
            step = Corridor(L,"absorbing").step(people,reads[j])
            assert positions[j]==tuple(p.position if p.active else None for p in step.people)
            assert history[j-1]==''.join('E' if a.exited else
                dict(exclusion_stop='X',intention_stop='I',move='M',outside='.')[a.reason] for a in step.attempts)
    data = dict(final=final,ET=E[T] if len(E)>T else None,W=sum(N-y for y in E[:T]),
                t90=events[ceil(.9*N)-1][0] if len(events)>=ceil(.9*N) else None,
                t_all=events[-1][0] if not active else None,exit_times=exits,events=events,
                intention=intention,exclusion=exclusion,I_T=stops.get('I'),X_T=stops.get('X'),
                certificate=certificate,t_end=t,repeat=repeat,limit=limit if t<=limit else extended)
    return data, (positions,reads,history,before)


def effects(meta, a, b, ca, cb, nd):
    x,s,act,_ = ca
    y,r,actions,before = cb
    u = meta['u']
    t = ceil(u/nd)
    assert x[:t]==y[:t] and s[:t]==r[:t] and before[3]==x[t-1]
    def at(path,j):
        return path[min(j,len(path)-1)]
    def obs(j):
        return sum(i!=k for i,k in zip(at(x,j),at(y,j)))
    times = range(t,max(len(x),len(y)))
    physical = [j for j in times if obs(j)]
    common = [(i,v-z) for i,(z,v) in enumerate(zip(a['exit_times'],b['exit_times']))
              if z and v]
    resolved = a['final'] is not None and b['final'] is not None
    changes = sum(d!=0 for i,d in common)
    count = b['final']-a['final'] if resolved else None
    time_changed = bool(changes) if resolved else None
    outcome = bool(changes or count) if resolved else None
    pers = meta['kind'] in ('other_attractor','phase_shift')
    if not resolved or meta['kind']=='unresolved':
        category = 'unresolved'
    elif meta['kind']=='silent':
        category = 'silent'
    else:
        category = ('persist' if pers else 'rejoin')+('_effect' if outcome else '_none')
    # First common decision state after pulse, before any simultaneous movement.
    equal = meta['first']
    j0 = (u+equal-1)//nd if equal is not None else None
    memory = obs(j0) if j0 is not None else None
    blocked = sum({a1,b1}=={'I','X'} for a1,b1 in zip(act[t-1],actions[t-1])) if t<len(x) else 0
    return dict(group=category,delta_final=count,delta_ET=b['ET']-a['ET'],delta_W=b['W']-a['W'],
                timing=time_changed,impact=outcome,common=len(common),changed=changes,
                diff_times=common,dt_total=sum(d for i,d in common),remaining=t*nd-u,width=1/nd,
                first_position=physical[0] if physical else None,last_position=physical[-1] if physical else None,
                memory=memory,end_position=obs(max(len(x),len(y))-1),blocked=blocked,
                next_position=obs(t),blocker_change=a['blocker']!=b['blocker'])


def experiment(seed, h, clocks, pulses, amplitudes=(), N=24, regular=False,
               offsets=(), full=False, legacy=None):
    start = perf_counter()
    ring,s,x,L = realize(seed,N,regular)
    fingerprint = sha256(repr((ring,s,x,L)).encode()).hexdigest()
    normal = lru_cache(maxsize=8192)(lambda state:ring.update(state,h))
    base = orbit(s,normal)
    if not base.period:
        return dict(seed=seed,h=h,N=N,error="natural orbit unresolved",limit=base.limit)
    controls, paths, tests, pairs = {}, {}, {}, {}
    def trial(seq,nd,ell=0,u=None,dh=0):
        pred = forecast(seq,ring.ids,x,L,nd,ell)
        if legacy is not None and not full:
            assert pred['predicted']==int(legacy["exits"])
            return dict(**pred,final=int(legacy['exits']),certificate=legacy['certificate'],
                        t_end=int(legacy['trial']),limit=4096),None
        actual,c = sequential(ring,s,x,L,h,nd,ell,u,dh,frames=full)
        if actual['final'] is not None and pred['predicted'] is not None:
            assert pred['predicted']==actual['final']
        for j,state in enumerate(c[1][1:],1):
            assert seq(j*nd+ell)==state
        if u:
            assert c[3]==(u,ceil(u/nd),base(u-1),c[0][ceil(u/nd)-1])
        if full:
            actual['frames'] = dict(x=c[0],s=list(map(signs,c[1])),actions=c[2])
        return dict(**pred,**actual),c
    for nd,ell in [*((nd,0) for nd in clocks),*offsets]:
        k = f'{nd}_{ell}'
        controls[k],paths[k] = trial(base,nd,ell)
    def pair(u,dh):
        key = f'{u}_{dh}'
        if key not in pairs:
            pert,meta = pulse_pair(ring,h,base,normal,u,dh)
            pairs[key] = (pert,meta)
        return key, pairs[key]
    for phase in range(base.period):
        for dh in amplitudes:
            _,(_,meta) = pair(base.start+phase+1,dh)
            meta['periodic'] = True
    for label,nd,dh in pulses:
        u = dict(first=nd,early=1,cycle=(base.start//nd+1)*nd)[label]
        key,(seq,meta) = pair(u,dh)
        ckey = f'{nd}_0'
        a,ca = controls[ckey],paths[ckey]
        b,cb = trial(seq,nd,u=u,dh=dh)
        effect = effects(meta,a,b,ca,cb,nd)
        # At successive movement reads, save a full transient and one pair period.
        upto = (meta['pair_start'] or 0)+nd*(meta['pair_p'] or 1)+nd
        reads = [sum(i!=j for i,j in zip(base(n),seq(n)))
                 for n in range(ceil(u/nd)*nd,u+upto,nd)]
        tests[f'{label}_{nd}_{dh}'] = dict(label=label,nd=nd,pair=key,read_D=reads,
                                             decision=meta['kind'],**effect,case=b)
    assert fingerprint == sha256(repr((ring,s,x,L)).encode()).hexdigest()
    return dict(seed=seed,h=h,N=N,L=L,fingerprint=fingerprint,x=x,ids=ring.ids,
                states=list(map(signs,base.states)),nc=base.start,p=base.period,limit=base.limit,
                controls=controls,pairs={k:m for k,(_,m) in pairs.items()},tests=tests,
                seconds=perf_counter()-start)
