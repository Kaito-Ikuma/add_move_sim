"""All panels read saved CSV. No model calls."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter, LogLocator, MaxNLocator
from matplotlib.patches import Patch
import pandas as pd
import numpy as np
from .runs import OUT, read, dump, digest, Path, perf_counter

refs=read(OUT/'active.json')
DIR=OUT/'figures'
navy,teal,rust,blue,gray,ochre='#16324a','#007c78','#c44827','#3267ab','#738496','#c68a22'
colors=[teal,blue,rust,ochre]
plt.rcParams.update({'font.family':['Hiragino Sans','DejaVu Sans'],'font.size':11,
 'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,'axes.spines.bottom':False,
 'axes.axisbelow':True,'axes.grid':True,'axes.grid.axis':'y','grid.color':'#dbe4e9',
 'text.color':navy,'axes.labelcolor':navy,'xtick.color':navy,'ytick.color':navy,
 'xtick.major.size':0,'ytick.major.size':0,'xtick.major.pad':7,'ytick.major.pad':6,
 'axes.titleweight':600,'axes.labelpad':7,'legend.frameon':False,'legend.fontsize':10,
 'axes.titlesize':13,'axes.titlepad':14,'axes.titlelocation':'left','svg.fonttype':'path',
 'axes.unicode_minus':False,'lines.linewidth':2.2})
def df(name,stage='analysis'):
    return pd.read_csv(OUT/refs[stage]/(name+'.csv'))

def layout(label,title,subtitle,rows=1):
    fig,axes=plt.subplots(rows,2,figsize=(13,5.65 if rows==1 else 9.2))
    fig.subplots_adjust(top=.715 if rows==1 else .815,left=.081,right=.965,
                        bottom=.155 if rows==1 else .102,wspace=.29,hspace=.56)
    fig.text(.04,.933 if rows==1 else .955,label,fontsize=15,color=teal,weight=700)
    fig.text(.119,.933 if rows==1 else .955,title,fontsize=18,weight=600)
    fig.text(.04,.854 if rows==1 else .903,subtitle,color='#455c70',fontsize=11)
    return fig,axes.ravel()

def save(fig,name):
    for ext in ('png','svg'):
        fig.savefig(DIR/f'{name}.{ext}',dpi=170,facecolor='white')
    plt.close(fig)

def percent(ax,lim=1.02):
    ax.set_ylim(0,lim)
    ax.yaxis.set_major_formatter(PercentFormatter(1,decimals=0))


def average():
    fig,(a,b,c,d)=layout('Q1','平均意思の残り方は波長で変わる',
        '定幅 Gaussian 近似の非線形反復　｜　R = 4、σ = 0.2。A は B < 1、B–D は B = 2。A は同一軌道で読取時刻を変更。',2)
    rec=df('residual','average')
    tr=df('trace32','average')
    for idx,col,name in [(2,teal,'一様'),(5,blue,'最長波長')]:
        sub=tr[(tr.id==idx)&(tr.n<=18)]
        a.plot(sub.n,sub.rho,color=col,label=name)
        pts=sub[sub.n.isin([1,2,3,4,8,16])]
        a.scatter(pts.n,pts.rho,c=col,s=27)
    for cut,txt in [(np.exp(-1),'1/e'),(.05,'5%')]:
        a.axhline(cut,color=gray,lw=1,ls='--')
        a.text(17.8,cut+.025,txt,color=gray,ha='right',fontsize=10)
    percent(a)
    a.set(xlabel='意思更新数 n',xlim=(0,18),xticks=range(0,19,3))
    a.set_title('A    初期振幅に対する残留率（24人）')
    a.legend()
    cr=df('cross','average').query("k==0 and a==1e-7")
    for name,label,col in [('e','1/e',teal),('5pct','5%',rust)]:
        g=cr[cr.target==name]
        b.loglog(g.nd,g.exact,color=col,label=label+'  線形厳密値')
        b.scatter(g.nd,g.mid,color='white',edgecolor=col,lw=1.8,zorder=5,s=36)
        b.loglog(g.nd,g.asym,ls=':',color=col,lw=1.5)
    b.set(xlabel='移動までの更新数 Nd',xticks=g.nd,xticklabels=g.nd.astype(str))
    b.set_title('B    一様モードの交差距離 δ（点は実測）')
    b.legend()
    b.text(.03,.07,'点線は漸近式',transform=b.transAxes,fontsize=10)
    g=rec.query("k==1 and a==1e-7 and nd==16").dropna(subset=['delta'])
    for col,(N,x) in zip(colors,g.groupby('N')):
        c.semilogx(x.delta,x.rho,'o-',c=col,label=f'{N} 人',ms=5)
        c.plot([2e-8,1e-7],[x.ceiling.iloc[0]]*2,ls=':',color=col)
    c.set(xlabel='折返点までの外場距離 δ')
    percent(c)
    c.set_title('C    最長波長の16更新後残留率（点線は上限）')
    c.legend(ncol=2,loc='upper right',fontsize=9)
    comp=df('competition','average')
    d.loglog(comp.N,comp.asym,'--',color=rust,label='長波長近似（傾き −4）')
    d.loglog(comp.N,comp.exact,color=navy,label='核の有限和')
    d.scatter(comp.N,comp.measured,edgecolor=teal,facecolor='white',lw=2,zorder=4,label='4更新からの実測')
    d.set(xlabel='人口 N',xticks=comp.N,xticklabels=comp.N.astype(str))
    d.minorticks_off()
    d.set_title('D    外場と波数の減衰が等しくなる距離 δ')
    d.legend()
    save(fig,'q1')


def decisions():
    fig,(a,b)=layout('Q2','一更新の刺激後、再一致する組と差が続く組に分かれる',
        'N = 24、h = 0.35、768 標本。各標本の周期位相を等重みで平均。帯は標本再抽出による95%区間。')
    g=df('pulse_summary')
    base=np.zeros(len(g))
    for tag,col,txt in [('rejoined',teal,'再一致'),('phase_shift',ochre,'位相ずれ'),
                        ('other_attractor',rust,'別周期'),('silent','#dce5ea','無応答')]:
        a.bar(range(len(g)),g[tag],bottom=base,color=col,width=.66,label=txt)
        base+=g[tag]
    a.set(xticks=range(len(g)),xticklabels=[f'{x:.2f}' for x in g.dh],xlabel='一更新の外場差 Δh')
    a.set_title('A    全開始位相の分類')
    a.legend(ncol=2,loc='upper right',fontsize=9,frameon=True,facecolor='white',framealpha=1,edgecolor='white')
    percent(a)
    # Use the actual discrete reunion times between the prespecified checkpoints.
    obs=df('decisions').query('dh==.05')
    idx=np.arange(17)
    y=np.array([(obs['first'].fillna(np.inf)>v).groupby(obs.seed).mean().values for v in idx]).T
    y0=y[:,0]
    weights=np.random.default_rng(312151).multinomial(len(y),np.ones(len(y))/len(y),size=4000)
    samples=(weights@y)/(weights@y0)[:,None]
    lo,hi=np.quantile(samples,[.025,.975],axis=0)

    b.set_title('B    応答後も差のある割合（Δh = 0.05）')
    b.step(idx,y.mean(0)/y0.mean(),where='post',color=teal,label='標本等重み')
    b.fill_between(idx,lo,hi,step='post',color=teal,alpha=.17)
    b.step(idx,[(obs['first'].fillna(np.inf)>v).sum()/obs.response.sum() for v in idx],
           where='post',ls='--',color=blue,label='位相対等重み')
    b.legend()
    percent(b)
    b.set(xticks=[0,1,2,4,8,12,16],xlabel='パルス直後からの自由更新数 n')
    save(fig,'q2')


def clock():
    fig,(a,b)=layout('Q3','読み取る位相が違うと、列を止める人が変わる',
        '左は標本102、h = 0。右は未使用768標本、h = 0.35。通常の6時計で最終人数が異なった93標本を拡大。')
    v=read(OUT/refs['audit']/'offset.json.gz')
    for k,col in zip(['1_0','2_1','2_0'],colors):
        row=v['controls'][k]
        nd,ell=k.split('_')
        ts=[0]+[t for t,i in row['events']]+[100]
        a.step(ts,[0]+list(range(1,len(ts)-1))+[row['final']],where='post',color=col,
               label=f'Nd={nd}, ℓ={ell}   位相 '+','.join(map(str,row['phases']))+'   '+row['blocker'])
    a.set(xlabel='移動試行 t',yticks=[0,1,4,8,12,16],xlim=(0,100),ylim=(-.6,17))
    a.set_title('A    累積退出人数と最前の停止者')
    a.legend(loc='upper left',fontsize=10)
    g=df('span').query('h==.35 and span>0')
    b.bar(g.span,g['count'],color=blue)
    b.set(xlabel='最大と最小の最終退出人数の差（人）',xticks=[1,4,8,12,16,20,24],xlim=(0,25))
    b.set_title('B    人数差ごとの標本数（差ゼロは675標本）')
    save(fig,'q3')


def impact():
    fig,(a,b,c,d)=layout('Q4','意思の再一致後にも、先に進んだ一歩が残る',
        'A・B は各768標本、h = 0.35。線分は対応を保った95%区間。C・D は Nd = 4、初回の移動直前に Δh = +0.10。',2)
    labels=['初回直前  +0.10','3更新前  +0.10','周期上  +0.10','初回直前  +0.05','初回直前  −0.10']
    keys=['first_4_0.1','early_4_0.1','cycle_4_0.1','first_4_0.05','first_4_-0.1']
    g=df('impact').query('h==.35').set_index('condition').loc[keys]
    for ax,metric,col in [(a,'impact',teal),(b,'delta_W',blue)]:
        val=g[metric]
        ax.errorbar(val,np.arange(5),xerr=[val-g[metric+'_lo'],g[metric+'_hi']-val],fmt='o',color=col,capsize=4)
        ax.set(yticks=np.arange(5),yticklabels=labels if ax==a else ['']*5,ylim=(4.55,-.55))
    a.xaxis.set_major_formatter(PercentFormatter(1,decimals=0))
    a.set_xlim(0,.18)
    a.set_title('A    人数または時刻が変わる確率')
    b.axvline(0,color=gray,lw=1.1)
    b.set_title('B    累積在系人時間の平均差（人・試行）')
    b.set_xlabel('介入 − 対照、200試行まで')
    demo=read(OUT/refs['evidence']/'rejoin_effect.json.gz')
    x=demo['controls']['4_0'];y=demo['tests']['first_4_0.1']['case']
    diff=[sum(i!=j for i,j in zip(u,v)) for u,v in zip(x['frames']['x'],y['frames']['x'])]
    c.step(np.arange(len(diff)),diff,where='post',color=blue,label='位置か在系状態が違う人数')
    c.scatter([1],[1],s=68,color=rust,label='意思差は初回読取のみ',zorder=3)
    c.set(xlabel='移動試行 t',xlim=(0,50),ylim=(-.5,max(diff)+1.6))
    c.set_title('C    標本10173　次の意思更新で再一致')
    c.legend(loc='upper right',fontsize=9)
    delta=np.subtract(y['exit_times'],x['exit_times'])
    d.bar(np.arange(1,25),delta,color=teal)
    d.set(ylim=(-1.2,.15),xticks=[1,6,12,14,18,23],yticks=[-1,0],xlabel='後方からの個人番号')
    d.axhline(0,color=gray,lw=1)
    d.set_title('D    同じ標本での退出時刻差（試行）')
    d.text(1,-.5,'10人が1試行ずつ\n早く退出',weight=600)
    fig.subplots_adjust(left=.148,wspace=.20)
    save(fig,'q4')


def size():
    fig,(a,b)=layout('Q5','人数が増えると、停止者が一人もいない列が減る',
        '固定 R = 4、h = 0.70、Nd = 1、各384標本。初期セルは 2, 4, …, 2N。右の横軸は列全体に対する出口側からの順位。')
    z=df('size_summary').query("source=='fresh'")
    x=np.arange(4)
    for col,k,label in [(teal,'F','平均最終退出率'),(blue,'P0','停止者なし'),(rust,'m','停止者ありの平均退出率')]:
        a.errorbar(x,z[k],yerr=[z[k]-z[k+'_lo'],z[k+'_hi']-z[k]],color=col,fmt='o-',capsize=4,label=label)
    a.plot(x,z.iid_F,ls=':',color=navy,label='独立配置の平均退出率')
    a.set(xticks=x,xticklabels=z.N,xlabel='人口 N')
    percent(a,1.04)
    a.legend(fontsize=9,ncol=2,loc='upper right')
    a.set_title('A    退出率の分解と95%区間')
    data=df('blockers').query("source=='fresh'")
    for col,(N,g) in zip(colors,data.groupby('N')):
        first=np.sort(g['rank'].dropna().values/N)
        b.step([0,*first,1],[0,*list(np.arange(1,len(first)+1)/len(g)),len(first)/len(g)],
               where='post',color=col,label=f'{N} 人')
    b.set(xlim=(0,1),xlabel='列の出口側からの相対順位')
    b.xaxis.set_major_formatter(PercentFormatter(1,decimals=0))
    b.axvline(.25,ls='--',color=gray,lw=1.3)
    b.set_title('B    その順位までに停止者がいる標本の割合')
    percent(b)
    b.legend(loc='lower right',fontsize=10)
    save(fig,'q5')

if __name__=='__main__':
    start=perf_counter()
    DIR.mkdir(exist_ok=True)
    for func in [average,decisions,clock,impact,size]:
        func()
    dump(DIR/'render.json',dict(inputs=refs,script=digest(Path(__file__)),seconds=perf_counter()-start))
