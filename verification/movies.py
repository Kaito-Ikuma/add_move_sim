"""Render synchronized discrete trials from certified, saved frames only."""
from functools import lru_cache
from pathlib import Path
import subprocess
from PIL import Image,ImageDraw,ImageFont
from .runs import OUT,digest,read,dump,perf_counter

refs=read(OUT/'active.json')
path=OUT/'movies'
W,H=1600,1000
navy='#142f46'
muted='#45647b'
teal='#007b77'
rust='#bd4426'
blue='#315d9b'
yellow='#ffcc60'
gray='#e2ebf0'
colors={'I':rust,'X':blue,'M':teal,'E':teal,'.':gray,'0':navy}


@lru_cache(None)
def font(size,bold=False):
    suffix='6' if bold else '4'
    file=next(Path('/System/Library/Fonts').glob('*角* W'+suffix+'.ttc'))
    return ImageFont.truetype(str(file),size)


def index(r,t):
    if t<=r['t_end']:
        return t
    z=r['repeat']
    assert z is not None
    return z+1+(t-z-1)%(r['t_end']-z)


def state(r,t):
    j=index(r,t)
    f=r['frames']
    return f['s'][j],f['x'][j],f['actions'][j-1] if j else '0'*24


def render(groups,title,description,t,T):
    im=Image.new('RGB',(W,H),'#f4f7f9')
    draw=ImageDraw.Draw(im)
    def label(x,y,s,size=23,color=navy,bold=False,anchor='lm'):
        draw.text((x,y),s,fill=color,font=font(size,bold),anchor=anchor)
    draw.rectangle((0,0,W,137),navy)
    label(44,44,title,36,'white',True)
    label(44,99,description,23,'#d5e6ed')
    label(1555,46,f'移動試行   t = {t:02d} / {T}',31,'white',True,'rm')
    draw.rounded_rectangle((1220,90,1555,100),5,fill='#4b657a')
    if t:
        draw.rounded_rectangle((1220,90,1220+335*t/T,100),5,fill='#6ed4cd')
    y=145
    for name,lanes in groups:
        dy=196 if len(groups)==1 else 149
        draw.rounded_rectangle((28,y+8,1572,y+dy*len(lanes)+77),16,fill='white')
        label(52,y+41,name,25,navy,True)
        if len(lanes)==2:
            (sa,xa,_),(sb,xb,_)=tuple(state(row,t) for _,_,_,row in lanes)
            D=sum(i!=j for i,j in zip(sa,sb))
            pos=sum(i!=j for i,j in zip(xa,xb))
            label(1540,y+41,f'意思差 {D:2d} 人      位置・在系差 {pos:2d} 人',23,muted,True,'rm')
        y+=79
        for k,(caption,nd,ell,r) in enumerate(lanes):
            S,x,act=state(r,t)
            bottom=y+dy-20
            draw.line((50,y,1547,y),fill=gray,width=2)
            label(53,y+31,caption,24,navy,True)
            n=nd*t+ell if t else 0
            label(315,y+31,f'n = {n:3d}',23,muted)
            phase=(n-r['nc'])%r['p'] if n>=r['nc'] else '–'
            label(475,y+31,f'位相 {phase}',21,muted)
            label(655,y+31,f'意思停止 {act.count("I"):2d}',22,rust,True)
            label(875,y+31,f'排他停止 {act.count("X"):2d}',22,blue,True)
            label(1095,y+31,f'移動 {act.count("M")+act.count("E"):2d}',22,teal,True)
            label(1530,y+31,f'退出 {x.count(None):2d} / 24 人',27,navy,True,'rm')
            y0=y+69 if dy<175 else y+85
            label(51,y0,'通路',20,muted)
            for cell in range(1,65):
                left=138+(cell-1)*21.5
                draw.rectangle((left,y0-14,left+19,y0+14),'#eef3f6' if cell%8 else '#d6e0e9')
            for i,a in enumerate(x):
                if a is not None:
                    left=138+(a-1)*21.5
                    draw.rounded_rectangle((left,y0-14,left+19,y0+14),4,fill=colors[act[i]])
                    label(left+9.5,y0,f'{i+1:02d}',12,'white',True,'mm')
                    if len(lanes)==2 and xa[i]!=xb[i]:
                        draw.rectangle((left,y0+15,left+19,y0+19),fill=yellow)
            label(1532,y0,'›',34,teal,True)
            label(51,bottom-10,'意思',20,muted)
            for i,v in enumerate(S):
                px=138+i*57.3
                draw.rounded_rectangle((px,bottom-26,px+53,bottom+5),4,fill='#d9f0eb' if v=='+' else '#fbe6df')
                label(px+26,bottom-10,f'{i+1:02d}'+('+' if v=='+' else '−'),17,
                      teal if v=='+' else rust,True,'mm')
                if len(lanes)==2 and sa[i]!=sb[i]:
                    draw.rectangle((px,bottom+6,px+53,bottom+10),fill=yellow)
            y+=dy
        y+=17
    label(45,947,'数字は固定 ID。上段は移動後のセル、色はその試行の判定。下段は読んだ意思（退出後も更新）。',20,muted)
    label(45,980,'黄色の下線は同じ標本内での差。位相は各系列の周期入口を 0 とする。' if len(groups)==2 else
          'ℓ = 1 は初回移動前に意思を1回余分に更新。t = 0 は準備操作前。',20,muted)
    return im


def scenarios():
    r=read(OUT/refs['audit']/'offset.json.gz')
    lanes=[(f'Nd = {nd}   ℓ = {ell}',nd,ell,r['controls'][f'{nd}_{ell}'])
           for nd,ell in [(1,0),(2,0),(2,1)]]
    yield 'clock', [('標本 102    同じ意思軌道・同じ初期位置',lanes)], '01   読む位相を変える', 'h = 0     先頭の24番と、その直後の23番が読む符号に注目。',90
    for file,title,names,caption in [
        ('rejoin','02   意思が再一致した後の一歩',
          [('rejoin_effect','10人が1試行早く退出'),('rejoin_none','退出時刻は同じ。位置差は残る')],
          '上の標本は n = 5、下は n = 6 で再一致。'),
        ('persist','03   意思差が続く二つの列',
          [('persist_effect','最前の停止者が23番から17番に変化'),('persist_none','両方とも15番が列を止める')],
          '差が続いても、出口側に届くとは限らない。')]:
        groups=[]
        for group,story in names:
            r=read(OUT/refs['evidence']/(group+'.json.gz'))
            a=r['controls']['4_0']
            b=r['tests']['first_4_0.1']['case']
            groups.append((f"標本 {r['seed']}    {story}",[('対照    Nd = 4',4,0,a),('介入    Nd = 4',4,0,b)]))
        T=max(v['t_end'] for _,lanes in groups for _,_,_,v in lanes)
        yield file,groups,title,'h = 0.35    n = 4 のみ介入側に +0.10。  '+caption,T


def main():
    start=perf_counter()
    path.mkdir(exist_ok=True)
    stats=[]
    for name,groups,title,desc,T in scenarios():
        target=path/(name+'.mp4')
        proc=subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24',
            '-s',f'{W}x{H}','-r','5','-i','-','-an','-c:v','libx264','-preset','veryfast',
            '-crf','15','-pix_fmt','yuv420p','-r','25','-movflags','+faststart',str(target)],stdin=subprocess.PIPE)
        frames=0
        for t in range(T+1):
            frame=render(groups,title,desc,t,T)
            if t==(35 if name=='clock' else 1):
                frame.save(path/(name+'.png'))
            repeat=9 if t in (0,1,T) else 3 if t in (2,17,22,23,35) else 1
            for j in range(repeat):
                proc.stdin.write(frame.tobytes())
                frames+=1
        proc.stdin.close()
        assert proc.wait()==0
        subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(target),'-f','null','-'],check=True)
        stats.append(dict(file=target.name,trials=T,seconds=frames/5,sha256=digest(target),decode='passed'))
    dump(path/'render.json',dict(inputs=refs,script=digest(Path(__file__)),movies=stats,
         ffmpeg=subprocess.check_output(['ffmpeg','-version'],text=True).splitlines()[0],seconds=perf_counter()-start))

if __name__=='__main__':
    main()
