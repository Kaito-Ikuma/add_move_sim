"""Atomic checkpoints per realization and field. Run from the repository root."""
import csv, gzip, hashlib, importlib.metadata, json, os, platform, resource, subprocess, sys
from pathlib import Path
from time import perf_counter
from datetime import datetime, timezone
from .engine import experiment

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'outputs/verification'
SRC=ROOT/'verification'
PLAN=json.loads((SRC/'plan.json').read_text())

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path,obj):
    tmp=path.with_suffix('.tmp')
    data=json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
    tmp.write_bytes(gzip.compress(data,compresslevel=4,mtime=0) if path.suffix=='.gz' else data)
    tmp.replace(path)


def read(path):
    return json.loads(gzip.decompress(path.read_bytes()) if path.suffix=='.gz' else path.read_bytes())


def rows(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def table(path,records):
    data=list(records)
    keys=dict.fromkeys(k for row in data for k in row)
    tmp=path.with_suffix('.tmp')
    with tmp.open('w',newline='') as f:
        out=csv.DictWriter(f,fieldnames=keys)
        out.writeheader()
        for row in data:
            out.writerow({k:json.dumps(v,separators=(',',':')) if isinstance(v,(list,dict,tuple)) else v
                          for k,v in row.items()})
    tmp.replace(path)


def identity(stage):
    files=[SRC/'plan.json',SRC/'runs.py',SRC/'engine.py',
           *(ROOT/p for p in ('decisions.py','movement.py','coupled.py','nd_pilot.py','trajectory.py'))]
    if stage in ('average','audit','pilot'):
        files.append(SRC/(stage+'.py'))
    if stage in ('audit','size'):
        files.append(ROOT/'outputs/size_study/samples.csv')
    if stage=='audit':
        files.extend([ROOT/'stop_propagation.py',ROOT/'phase_prediction.py'])
        for d in ('phase_prediction','timescale_ratio','stop_propagation','size_study','nd_pilot'):
            files.extend(f for f in (ROOT/'outputs'/d).rglob('*') if f.suffix in ('.csv','.json'))
    hashes={str(f.relative_to(ROOT)):digest(f) for f in files}
    deps={k:importlib.metadata.version(k) for k in ['numpy','scipy','mpmath','matplotlib','pandas','Pillow']}
    meta=dict(baseline=PLAN['baseline'],files=hashes,plan=PLAN,stage=stage,
              python=sys.version,platform=platform.platform(),deps=deps)
    key=hashlib.sha256(json.dumps(meta,sort_keys=True).encode()).hexdigest()[:12]
    return stage+'-'+key, meta


def begin(stage):
    rid,meta=identity(stage)
    path=OUT/rid
    path.mkdir(parents=True,exist_ok=True)
    if not (path/'manifest.json').exists():
        dump(path/'manifest.json',dict(run_id=rid,**meta,head=subprocess.check_output(
            ['git','rev-parse','HEAD'],text=True).strip(),started=datetime.now(timezone.utc).isoformat()))
    return path


def end(path,started,**stats):
    dump(path/'status.json',dict(run_id=path.name,finished=datetime.now(timezone.utc).isoformat(),
         wall_this_invocation=perf_counter()-started,peak_rss=resource.getrusage(0).ru_maxrss,
         status='complete',**stats))


def conditions(stage):
    if stage=='paired':
        cfg=PLAN[stage]
        for seed in range(cfg['first'],cfg['first']+cfg['n']):
            for h in cfg['fields']:
                main=h==cfg['primary_field']
                yield f'{seed}_{h}',dict(seed=seed,h=h,clocks=cfg['clocks'],
                    pulses=[cfg['primary'],*cfg['secondary']] if main else cfg['other_field'],
                    amplitudes=cfg['periodic_dh'] if main else [],offsets=[cfg['offset']])
    elif stage=='size':
        cfg=PLAN[stage]
        old=rows(ROOT/'outputs/size_study/samples.csv')
        for N,first in zip(cfg['N'],cfg['first']):
            hist={int(r['seed']):r for r in old if int(r['M'])==N}
            assert sorted(hist)==list(range(cfg['old'][0],cfg['old'][1]+1))
            for seed in [*hist,*range(first,first+cfg['n'])]:
                yield f'{N}_{seed}',dict(seed=seed,h=cfg['h'],N=N,regular=True,
                    pulses=[],clocks=[cfg['nd']],legacy=hist.get(seed),full=seed==2001)
    else:
        raise ValueError(stage)


def batch(stage):
    started=perf_counter()
    path=begin(stage)
    summary=[]
    raw=path/'raw'
    raw.mkdir(exist_ok=True)
    tasks=list(conditions(stage))
    for j,(name,kw) in enumerate(tasks,1):
        target=raw/(name+'.json.gz')
        if target.exists():
            r=read(target)
            assert r['run_id']==path.name
        else:
            r=experiment(**kw)
            r.update(run_id=path.name,source='legacy' if kw.get('legacy') else 'fresh')
            dump(target,r)
        if 'error' in r:
            raise RuntimeError((name,r['error']))
        summary.append(dict(key=name,seed=r['seed'],N=r['N'],h=r['h'],source=r['source'],
                            seconds=r['seconds'],nc=r['nc'],p=r['p'],limit=r['limit'],
                            fingerprint=r['fingerprint'],sha256=digest(target)))
        if j%100==0:
            dump(path/'progress.json',dict(done=j,total=len(tasks),status='running'))
    table(path/'index.csv',summary)
    dump(path/'progress.json',dict(done=len(tasks),total=len(tasks),status='complete'))
    end(path,started,realizations=len(tasks),compute=sum(x['seconds'] for x in summary))
    print(path.name,read(path/'status.json'))

if __name__=='__main__':
    for arg in sys.argv[1:]:
        batch(arg)
