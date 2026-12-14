"""Recount the published endpoints from events and signed masks, without the estimators."""
from collections import Counter, defaultdict
from math import isclose
from statistics import mean
from html.parser import HTMLParser
import base64
from .runs import OUT, ROOT, read, rows, digest, dump, identity, Path


class Media(HTMLParser):
    def __init__(self):
        super().__init__()
        self.files=[]

    def handle_starttag(self,tag,attrs):
        if tag in ('img','video'):
            self.files.append(base64.b64decode(dict(attrs)['src'].split(',')[1],validate=True))


def main():
    refs=read(OUT/'active.json')
    p={key:OUT/value for key,value in refs.items()}
    for stage in ('paired','size','audit','average','pilot'):
        assert refs[stage]==identity(stage)[0]
    for row in rows(OUT/'sources.csv'):
        assert digest(OUT/row['file'])==row['sha256']
    for name,value in read(OUT/'publication.json')['files'].items():
        assert digest(ROOT/name)==value
    media=Media()
    media.feed((OUT/'report.html').read_text())
    expected=[*(OUT/'figures').glob('*.png'),*(OUT/'movies').glob('*.mp4')]
    assert len(media.files)==len(expected)==8 and all(f.read_bytes() in media.files for f in expected)
    allchecks={}
    r=rows(p['average']/'residual.csv')
    mismatch=Counter()
    for v in r:
        if int(v['nd'])!=16:
            continue
        meta,tr=read(p['average']/f"trace_{int(v['id']):03}.json.gz")
        assert isclose(abs(tr[16][1]/tr[0][1]),float(v['rho']))
        for key,cut in [('e',0.36787944117144233),('5pct',.05)]:
            j=next(n for n,a,*_ in tr if abs(a/tr[0][1])<=cut)
            assert j==int(v['min_'+key])
            mismatch[key]+=int(j!=int(v['pred_'+key]))
    assert mismatch=={'e':4,'5pct':5}
    assert all(row['scalar60digits']==row['spatial64'] for row in rows(p['evidence']/'integer_check.csv'))
    allchecks['integer_mismatches']=mismatch
    counts=Counter()
    paired=Counter()
    means=defaultdict(list)
    index=rows(p['paired']/'index.csv')
    for row in index:
        src=p['paired']/('raw/'+row['key']+'.json.gz')
        assert digest(src)==row['sha256']
        data=read(src)
        h=data['h']
        clocks=[v for k,v in data['controls'].items() if k.endswith('_0')]
        assert len(clocks)==6
        counts[str(h)]+=len({len(v['events']) for v in clocks})>1
        if h!=.35:
            continue
        responses=permanent=0
        for result in data['pairs'].values():
            if result['dh']!=.05 or not result.get('periodic'):
                continue
            D=[(t['plus']|t['minus']).bit_count() for t in result['trace']]
            assert D==[t['D'] for t in result['trace']]
            responses+=bool(D[0])
            permanent+=all(D)
        means['response'].append(responses/data['p'])
        means['permanent'].append(permanent/data['p'])
        paired['responding_pairs']+=responses
        paired['permanent_pairs']+=permanent
        test=data['tests']['first_4_0.1']
        a,b=data['controls']['4_0'],test['case']
        xa,xb=[{i:t for t,i in v['events']} for v in (a,b)]
        diff=len(xb)-len(xa)
        dt=any(xa[i]!=xb[i] for i in xa.keys() & xb.keys())
        w=sum(max(0,200-t) for t in xa.values())-sum(max(0,200-t) for t in xb.values())
        assert diff==test['delta_final'] and dt==test['timing'] and w==test['delta_W']
        paired['delta_people']+=diff
        paired['delta_W']+=w
        paired['timing']+=dt
        paired['count']+=bool(diff)
        paired['either']+=bool(dt or diff)
        paired['respond']+=bool(data['pairs']['4_0.1']['trace'][0]['D'])
        paired['common']+=len(xa.keys() & xb.keys())
        paired['changes']+=sum(xa[i]!=xb[i] for i in xa.keys()&xb.keys())
    assert counts=={'0.35':93,'0.7':24}
    assert paired==dict(responding_pairs=499,permanent_pairs=228,delta_people=200,delta_W=-33483,
                        timing=23,count=46,either=67,respond=417,common=6126,changes=151),paired
    allchecks.update(clock_changed=counts,paired=paired,persistent_given_response=mean(means['permanent'])/mean(means['response']))
    f=defaultdict(list)
    for row in rows(p['size']/'index.csv'):
        src=p['size']/('raw/'+row['key']+'.json.gz')
        assert digest(src)==row['sha256']
        r=read(src)
        N=r['N']
        j=0
        for i in reversed(range(N)):
            if all(sign[i]=='-' for sign in r['states'][r['nc']:]):
                break
            j+=1
        assert j==r['controls']['1_0']['final']
        if r['source']=='fresh':
            f[N].append(j/N)
    output={}
    for N,v in f.items():
        assert len(v)==384
        output[N]=[mean(v),v.count(1)/len(v),mean(u for u in v if u<1)]
    x,y=output[24],output[192]
    occurrence=(x[1]-y[1])*(1-(x[2]+y[2])/2)
    location=(x[2]-y[2])*(1-(x[1]+y[1])/2)
    assert round(occurrence,6)==.352633 and round(location,6)==.161880
    allchecks.update(size=output,occurrence=occurrence,location=location,embedded_media=len(media.files))
    dump(OUT/'validation.json',dict(refs=refs,validator=digest(Path(__file__)),checks=allchecks,status='passed'))
    print(allchecks)


if __name__=='__main__':
    main()
