"""Finite Fourier sums as predictions, nonlinear spatial iteration as measurement."""
from math import ceil, erf, exp, log, pi, sqrt
from functools import lru_cache
import mpmath as mp
import numpy as np
from scipy.special import erf as spatial_erf
from scipy.optimize import brentq
from .runs import begin, end, table, perf_counter, dump, read, rows, OUT

R=4
r=np.arange(1.,5.)
w=r**-1.2
w/=2*w.sum()
M2=float(2*w@(r*r))
zsp=sqrt(2*log(2))
mu=sqrt(2*pi)
C=sqrt(2*zsp)
h_of=lambda z:mu*erf(z/sqrt(2))-z
hsp=h_of(zsp)
targets={'e':exp(-1),'5pct':.05}
sizes=(24,48,96,192)
clocks=(1,2,3,4,8,16)
amps=(1e-5,1e-6,1e-7)


@lru_cache(None)
def mode(N,k):
    q=2*pi*k/N
    y=np.cos(q*np.arange(N))
    kernel=np.zeros(N)
    for d,v in enumerate(w,1):
        kernel[d]=kernel[-d]=v
    assert abs(kernel.sum()-1)<1e-14 and not kernel[0]
    K=1. if k==0 else float(2*w@np.cos(q*r))
    return q,y,np.fft.rfft(kernel),K


def spectrum(lam):
    if lam==0:
        return 'zero',None
    if abs(lam)>=1:
        return ('marginal' if abs(lam)==1 else 'unstable'),None
    return ('alternating' if lam<0 else 'stable'),-1/log(abs(lam))


@lru_cache(None)
def branch(delta):
    if delta is None:
        return 0.,0.,.45,.45,None
    h=hsp-delta
    fun=lambda z:h_of(z)-h
    zs=brentq(fun,zsp,6.,xtol=1e-15)
    zu=brentq(fun,-zsp,zsp,xtol=1e-15)
    assert zs>zsp>zu and 2*exp(-zu*zu/2)>1
    return -erf(zs/sqrt(2)),h,mu,1.,-erf(zu/sqrt(2))


def run(N,k,d,a,steps=None):
    u,h,m,s,unstable=branch(d)
    q,y,fft,K=mode(N,k)
    Gp=sqrt(2/pi)*m/s*exp(-.5*((m*u+h)/s)**2)
    lam=Gp*K
    tag,nq=spectrum(lam)
    gap=unstable-u if unstable is not None else None
    res=abs(erf((m*u+h)/(sqrt(2)*s))-u)
    assert Gp<1 and res<2e-15 and (gap is None or a<=.01*gap)
    x=u+a*y
    den=y@y
    arr=[]
    # Allow a few extra steps to measure the first integer crossing for finite a.
    steps=steps or max(32,ceil(3.1*nq)+5)
    peak=0.
    for j in range(steps+1):
        diff=x-u
        A=float(diff@y/den)
        if j==0:
            A0=A
        leak=float(np.sqrt(np.mean((diff-A*y)**2)))
        peak=max(peak,leak)
        arr.append((j,A,abs(A/A0),leak,float(diff.mean())))
        if j<steps:
            v=np.fft.irfft(fft*np.fft.rfft(x),n=N)
            x=spatial_erf((m*v+h)/(s*sqrt(2)))
    assert unstable is None or x.max()<unstable
    meta=dict(N=N,k=k,q=q,qR=q*R,delta=d,a=a,h=h,s=s,mu=m,u=u,unstable=unstable,
              gap=gap,res=res,a_gap=a/gap if gap else None,derivative=Gp,K=K,lam=lam,
              kind=tag,nq=nq,M2=M2,peak_leak_relative=peak/a,A0=A0)
    return meta,arr


def curve(meta,arr):
    A0=arr[0][1]
    vals=np.array([row[2] for row in arr])
    for nd in clocks:
        _,A,rho,leak,_=arr[nd]
        lam=meta['lam']
        predicted=abs(lam)**nd
        nq=meta['nq']
        cost=-log(abs(meta['K']))
        d=meta['delta']
        approx=(C*sqrt(d)+M2*meta['q']**2/2) if d else None
        measured=-log(rho)/nd if abs(A)>1e-14 else None
        row=dict(**meta,nd=nd,A=A,rho=rho,linear=predicted,error=rho-predicted,
                 signed_ratio=A/A0,tau=nq/nd,epsilon=nq/nd,rate_measured=measured,
                 rate_exact=-log(meta['derivative'])+cost,approx=approx,ceiling=exp(-nd*cost),
                 leak=leak,below_precision=abs(A)<=1e-14)
        for name,r0 in targets.items():
            j=np.flatnonzero(vals<=r0)
            row['min_'+name]=int(j[0]) if len(j) else None
            row['tested_'+name]=next((i for i in clocks if vals[i]<=r0),None)
            row['pred_'+name]=ceil(log(1/r0)*nq)
        yield row


def amplitudes(d):
    return (1e-6,3e-7,1e-7) if d==1e-7 else amps


def crossing(N,k,nd,name,a):
    r0=targets[name]
    K=mode(N,k)[-1]
    budget=log(1/r0)/nd+log(abs(K))
    common=dict(N=N,k=k,nd=nd,target=name,r0=r0,a=a,ceiling=abs(K)**nd,
                allowed_rate=budget)
    def measure(d):
        meta,tr=run(N,k,d,a,nd)
        return tr[-1][2]
    if budget<=0:
        return dict(**common,exists=False,near_delta=1e-6,near_measured=measure(1e-6))
    exact=hsp-h_of(sqrt(zsp*zsp+2*budget))
    # Bracket from a broad field interval. Never set a time series from lambda.
    lo,hi=(1e-6 if a==1e-5 else 1e-7),.5
    rl,rh=measure(lo),measure(hi)
    assert rl>r0>rh,(N,k,nd,name,lo,hi,rl,rh)
    for _ in range(24):
        mid=sqrt(lo*hi)
        v=measure(mid)
        if v>r0:
            lo,rl=mid,v
        else:
            hi,rh=mid,v
    return dict(**common,exists=True,exact=exact,asym=(budget/C)**2,lo=lo,hi=hi,
                rlo=rl,rhi=rh,mid=sqrt(lo*hi),width=hi-lo,dev=sqrt(lo*hi)/exact-1)


def competition(N):
    q,_,_,K=mode(N,1)
    D=-log(K)
    long=M2*q*q/2
    exact=hsp-h_of(sqrt(zsp*zsp+2*D))
    def rates(d):
        uniform=run(N,0,d,1e-7,4)[1]
        spatial=run(N,1,d,1e-7,4)[1]
        decay0=-log(uniform[4][2])/4
        return decay0,-log(spatial[4][2])/4-decay0
    measured=brentq(lambda d:np.subtract(*rates(d)),1e-7,.2,xtol=1e-13)
    return dict(N=N,qR=q*R,K=K,M2=M2,C=C,kcost=D,long=long,kerror=long/D-1,
                n_sat=1/D,r_sat_16=K**16,asym=(long/C)**2,exact=exact,measured=measured,
                d0=rates(measured)[0],dq=rates(measured)[1],scaled=measured*N**4)


def precision():
    with mp.workdps(60):
        m=mp.sqrt(2*mp.pi)
        root=mp.sqrt(2*mp.log(2))
        hfun=lambda z:m*mp.erf(z/mp.sqrt(2))-z
        for delta in [1e-5,1e-7]:
            h=hfun(root)-mp.mpf(str(delta))
            z=mp.findroot(lambda z:hfun(z)-h,root+mp.sqrt(delta))
            u=-mp.erf(z/mp.sqrt(2))
            for a in amplitudes(delta):
                b=mp.mpf(str(a))
                x=u+b
                n=ceil(log(20)/float((z*z-root*root)/2))
                tr=run(24,0,delta,a,n)[1]
                for j in range(1,n+1):
                    x=mp.erf((m*x+h)/mp.sqrt(2))
                    if j in (16,n):
                        high=float((x-u)/b)
                        yield dict(delta=delta,a=a,n=j,high=high,spatial=tr[j][2],
                                   diff=tr[j][2]-high)


def calculate():
    start=perf_counter()
    path=begin('average')
    conditions=[(24,k,None,a) for k in (0,1,12) for a in (.01,.003,.001)]
    for d in (1e-2,1e-3,1e-4,1e-5,1e-6,1e-7):
        modes=[(24,0)]+[(N,1) for N in sizes]
        if d==1e-5:
            modes.extend((N,N//24) for N in sizes[1:])
        conditions.extend((N,k,d,a) for N,k in modes for a in amplitudes(d))
    curves=[]
    trace=[]
    for i,args in enumerate(conditions):
        file=path/f'trace_{i:03}.json.gz'
        if not file.exists():
            meta,arr=run(*args)
            dump(file,[dict(id=i,**meta),arr])
        meta,arr=read(file)
        curves.extend(curve(meta,arr))
        trace.extend(dict(id=i,n=j,A=A,rho=rho,leak=leak,mean=m) for j,A,rho,leak,m in arr if j<=32)
    table(path/'residual.csv',curves)
    table(path/'trace32.csv',trace)
    crosses=[]
    for k,N in [(0,24),*((1,N) for N in sizes)]:
        for nd in (4,8,16,32,64,128,256):
            f=path/f'cross_{N}_{k}_{nd}.json.gz'
            if not f.exists():
                dump(f,[crossing(N,k,nd,name,a) for name in targets
                        for a in (amps if k==0 or nd==16 else (1e-7,))])
            crosses.extend(read(f))
    table(path/'cross.csv',crosses)
    comp=list(map(competition,sizes))
    table(path/'competition.csv',comp)
    table(path/'precision.csv',precision())
    fits=[]
    def fit(label,points):
        x,y=zip(*sorted(points))
        fits.append(dict(quantity=label,x_min=min(x),x_max=max(x),points=len(x),
                         slope=np.polyfit(np.log(x),np.log(y),1)[0]))
    for cutoff in (1e-2,1e-4,1e-5):
        g=[v for v in curves if v['delta'] and v['delta']<=cutoff and v['a']==1e-7
           and v['nd']==16 and v['k']==0]
        fit('n0 measured',[(v['delta'],1/v['rate_measured']) for v in g])
        fit('n0 derivative',[(v['delta'],v['nq']) for v in g])
    for left in (4,16,64):
        for name in targets:
            fit('cross '+name,[(v['nd'],v['mid']) for v in crosses if v['k']==0 and
                              v['target']==name and v['a']==1e-7 and v['nd']>=left])
    for left in (24,48,96):
        fit('competition',[(v['N'],v['measured']) for v in comp if v['N']>=left])
    table(path/'fits.csv',fits)
    end(path,start,hsp=hsp,trajectories=len(conditions),cross_cases=len(crosses))
    print(path.name,read(path/'status.json'))

if __name__=='__main__':
    calculate()
