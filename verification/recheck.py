"""Lossless bundles of per-condition records and repeatable pilot logging."""
from zipfile import ZipFile, ZIP_STORED
from contextlib import redirect_stdout
from .runs import *


def pilot():
    from .pilot import report
    p=begin('pilot')
    t=perf_counter()
    with (p/'pilot.json').open('w') as f,redirect_stdout(f):
        report()
    end(p,t)


def archive(mode):
    refs=read(OUT/'active.json')
    for stage in ('average','paired','size'):
        p=OUT/refs[stage]
        pack=p/'checkpoints.zip'
        if mode=='pack':
            files=sorted(p.glob('*.json.gz' if stage=='average' else 'raw/*.json.gz'))
            assert len(files)==(143 if stage=='average' else len(rows(p/'index.csv')))
            with ZipFile(pack.with_suffix('.tmp'),'w',ZIP_STORED) as z:
                for f in files:
                    z.write(f,f.relative_to(p))
            pack.with_suffix('.tmp').replace(pack)
        with ZipFile(pack) as z:
            assert z.testzip() is None
            for name in z.namelist():
                target=(p/name).resolve()
                assert target.is_relative_to(p.resolve()) and name.endswith('.json.gz')
                if mode=='restore' and not target.exists():
                    target.parent.mkdir(exist_ok=True)
                    target.write_bytes(z.read(name))
                assert target.read_bytes()==z.read(name)
            print(stage,len(z.namelist()),digest(pack))


if __name__=='__main__':
    mode=sys.argv[1]
    if mode=='pilot':
        pilot()
    elif mode in ('restore','pack'):
        archive(mode)
    else:
        raise ValueError(mode)
