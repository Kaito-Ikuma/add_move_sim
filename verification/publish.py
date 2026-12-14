"""Publish the reviewed Japanese manuscript, with figure-level provenance."""
import base64
import re
from markdown_it import MarkdownIt
from .runs import *

refs=read(OUT/'active.json')
md=MarkdownIt('commonmark').enable('table')

def sources():
    items=[
        ('旧表と再現条件','audit','previous_pulses.csv status.json offset.json.gz','audit.py'),
        ('予備計算','pilot','pilot.json','pilot.py'),
        ('Q1 図1A・整数最小値・固定波数','average','residual.csv trace32.csv checkpoints.zip','average.py'),
        ('Q1 図1B・2閾値の交差','average','cross.csv fits.csv','average.py'),
        ('Q1 図1C・D・競合距離・精度','average','competition.csv residual.csv precision.csv fits.csv','average.py'),
        ('Q1 最小整数の不一致全件','evidence','integer_check.csv','evidence.py'),
        ('Q2 図2・分類・余裕と持続','analysis','decisions.csv pulse_summary.csv survival.csv lifetime.csv propagation.csv linearity.csv','analyze.py'),
        ('Q2 階段状応答・相殺・増加','evidence','staircase.csv cancellation.csv firsts.csv nonmonotone.csv','evidence.py'),
        ('Q3 図3A・動画1','audit','offset.json.gz legacy_102.json.gz','audit.py'),
        ('Q3 図3B・6時計の差','analysis','natural.csv ranges.csv clock_summary.csv clock_differences.csv span.csv vs1.csv','analyze.py'),
        ('Q4 図4A・B・介入比較と経路','analysis','effects.csv categories.csv paths.csv impact.csv contrasts.csv delta_final.csv','analyze.py'),
        ('Q4 図4C・D・動画2','evidence','examples.csv rejoin_effect.json.gz rejoin_none.json.gz','evidence.py'),
        ('Q4 動画3・悪化例','evidence','examples.csv persist_effect.json.gz persist_none.json.gz negative.json.gz','evidence.py'),
        ('Q5 図5・寄与と間隔','analysis','blockers.csv size_summary.csv decomposition.csv gaps.csv correlations.csv','analyze.py'),
        ('Q2–4 標本別入力・意思対・逐次移動','paired','index.csv checkpoints.zip','runs.py'),
        ('Q5 旧標本の補完・新規計算','size','index.csv checkpoints.zip','runs.py'),
        ('検算・探索上限','analysis','checks.csv status.json','analyze.py'),
    ]
    lines=['# 図表から数値と計算に戻る','',
      '各実行IDから設定、コードのハッシュ、依存版または直前の入力IDに進める。主設定は [plan.json](../../verification/plan.json)。標本別の入力・対の時系列・移動履歴は表末尾のチェックポイントに収録。生データは [engine.py](../../verification/engine.py) で作成した。展開方法と列定義は [再現手順](../../verification/README.md) にある。','',
      '|対象|実行ID・設定|一次表・補助表・軌道|実行コード|','|---|---|---|---|']
    records=[]
    for label,stage,names,script in items:
        rid=refs[stage]
        files=' ・ '.join(f'[{n}]({rid}/{n})' for n in names.split())
        lines.append(f'|{label}|[{rid}]({rid}/manifest.json)|{files}|[{script}](../../verification/{script})|')
        for n in names.split():
            records.append(dict(item=label,run_id=rid,file=rid+'/'+n,sha256=digest(OUT/rid/n),
                           manifest=rid+'/manifest.json',source='verification/'+script))
    lines+=['','## 図・動画・既存表','',
        '図は [figures.py](../../verification/figures.py)、動画は [movies.py](../../verification/movies.py)。図2Bの曲線は decisions.csv の first から整数時刻ごとに復元した。縦軸は標本ごとの残存位相率を全標本で平均し、同じ重みで求めた初期応答率で割った値。動画の表示時刻を延長する部分は完全状態の反復証明を使った。','',
        ' ・ '.join(f'[図{i} PNG](figures/q{i}.png) [SVG](figures/q{i}.svg)' for i in range(1,6)),'',
        '[動画1](movies/clock.mp4) ・ [動画2](movies/rejoin.mp4) ・ [動画3](movies/persist.mp4) ・ [復号検査](movies/render.json) ・ [テスト記録](tests.log) ・ [ハッシュ一覧](sources.csv)','',
        '旧表は [残留とパルス](../timescale_ratio/results.md)、[位相](../phase_prediction/results.md)、[停止区間](../stop_propagation/results.md)、[人数](../size_study/results.md)。読み込んだ既存ファイルの版は audit 実行の manifest.json を参照。','',
        '## 計測','',
        '|実行|所要秒|ピーク常駐 MiB|状態|','|---|---:|---:|---|']
    for rid in refs.values():
        info=read(OUT/rid/'status.json')
        lines.append(f"|{rid}|{info['wall_this_invocation']:.3f}|{info['peak_rss']/2**20:.1f}|{info['status']}|")
    lines+=['','主群の実行回数は768標本×2外場。サイズ系列は旧256件と追加1,536件。繰り返しの測定や図生成は実行時間に合算していない。旧条件の退出を全件再計算したという意味ではない。']
    (OUT/'sources.md').write_text('\n'.join(lines)+'\n')
    table(OUT/'sources.csv',records)


css="""
:root{color:#142f46;font-family:"Hiragino Sans","Noto Sans JP",sans-serif;line-height:1.85}
body{max-width:1024px;margin:0 auto;padding:30px 5% 90px}
h1{font-size:2.25em;letter-spacing:.02em;margin:.6em 0 .15em}
h1+p{color:#557280;font-size:.92em;margin:0 0 2em}
h2{margin:2.2em 0 .8em;border-top:2px solid #117875;padding-top:.55em;line-height:1.4}
h3{color:#08736f;margin:1.7em 0 .5em}
a{color:#036d77;text-underline-offset:.2em}
table{width:100%;border-collapse:collapse;font-size:.88em;line-height:1.6;margin:1.3em 0;font-variant-numeric:tabular-nums}
th{background:#173550;color:white}th,td{padding:.58em .72em}
tr:nth-child(even){background:#eff6f7}
td{border-bottom:1px solid #c9d9dd}
img,video{display:block;width:100%;height:auto;margin:1.3em auto}
li{margin-bottom:.65em}
strong{color:#064e54}
nav{display:flex;flex-wrap:wrap;gap:1.4em;font-size:.95em;padding:.6em 0;border-bottom:1px solid #bacdd2}
details{margin-top:1em}summary{font-weight:600;color:#08736f;cursor:pointer}
@media(max-width:700px){body{font-size:15px}h1{font-size:1.55em}h2{font-size:1.26em}table{display:block;overflow-x:auto;white-space:nowrap}}
@page{size:A4;margin:17mm 16mm 17mm;
 @top-left{content:"意思決定と一次元排他移動     /     数値検証";font-size:8pt;color:#466175}
 @top-right{content:"2026.12.15";font-size:8pt;color:#466175}
 @bottom-right{content:counter(page) "    /    " counter(pages);font-size:8pt;color:#466175}}
@media print{
 body{padding:0;margin:0;max-width:none;font:9.25pt/1.54 "Noto Sans JP",sans-serif}
 h1{font-size:21pt;margin:0 0 2mm}h1+p{margin:0 0 4mm}
 nav,video,details{display:none} h2{font-size:15pt;margin:5mm 0 3mm}
 h3{font-size:11.5pt;margin:3mm 0 1.5mm}
 p{margin:2.2mm 0}ul{padding-left:5mm;margin:2mm 0}li{margin-bottom:1.2mm}
 table{font-size:8.1pt;line-height:1.37;margin:3mm 0}
 th,td{padding:1.1mm 1.25mm} td{border:0}tr,table,li{break-inside:avoid}
 th{font-weight:500} h2,h3{break-after:avoid}h2[id]{break-before:page;margin-top:0}
 img{margin:1mm auto;width:94%}
 .tight{font:8.95pt/1.45 "Noto Sans JP",sans-serif}
 .tight table{font-size:7.9pt;margin:2mm 0}
 .tight h3{margin:2mm 0 1mm}.tight p{margin:1.75mm 0}
 .tight img{width:92%}p{orphans:2;widows:2}
 .newpage{break-before:page} a{text-decoration:none}
}
"""
def dataurl(name):
    raw=(OUT/name).read_bytes()
    mime='image/png' if name.endswith('png') else 'video/mp4'
    return 'data:'+mime+';base64,'+base64.b64encode(raw).decode()


def document(pdf=False):
    body=md.render((OUT/'results.md').read_text())
    for i in range(1,6):
        body=body.replace(f'<h2>Q{i}',f'<h2 id="q{i}">Q{i}')
    body=body.replace('<h2>修士','<h2 id="discussion">修士')
    if not pdf:
        body=re.sub('src="(figures/q[1-5].png)"',lambda m:'src="'+dataurl(m[1])+'"',body)
        for name in ('clock','rejoin','persist'):
            end='</a>'
            ix=body.index(end,body.index(f'href="movies/{name}.mp4"'))+len(end)
            movie=f'<video preload="none" controls playsinline poster="{dataurl("movies/"+name+".png")}" src="{dataurl("movies/"+name+".mp4")}"></video>'
            body=body[:ix]+movie+body[ix:]
        body=body.replace('</video>　／　','</video>')
    else:
        body=body.replace('<p><img src="figures/q1.png"', '<p class="newpage"><img src="figures/q1.png"')
        body=body.replace('<p><img src="figures/q4.png"', '<p class="newpage"><img src="figures/q4.png"')
        for k in range(1,4):
            body=body.replace(f'<h2 id="q{k}">',f'<section class="tight"><h2 id="q{k}">')
            body=body.replace(f'<h2 id="q{k+1}">',f'</section><h2 id="q{k+1}">')
        body=body.replace('<h3>代表例と解釈','<h3 class="newpage">代表例と解釈')
        j=body.index('<h2 id="q5"')
        pos=body.index('<table>',body.index('figures/q5.png',j))
        body=body[:pos]+'<h3 class="newpage">出現と位置の寄与</h3>'+body[pos:]
    nav=''.join(f'<a href="#q{i}">Q{i} {s}</a>' for i,s in enumerate(('残留','再一致','時計','介入','人数'),1))
    return '<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>どの意思の差が退出に残るか</title><style>'+css+'</style><body><nav>'+nav+'<a href="#discussion">考察</a></nav>'+body+'</body></html>'


def main():
    sources()
    for file in ['sources.md','results.md','audit.md']:
        for href in re.findall(r'\]\(([^)]+)\)',(OUT/file).read_text()):
            assert (OUT/href).exists(),href
    for key in refs:
        assert read(OUT/refs[key]/'status.json')['status']=='complete'
    for folder in ('movies','figures'):
        assert read(OUT/folder/'render.json')['inputs']==refs
    html=document()
    assert html.count('<video ')==3 and html.count('<img ')==5 and html.count('<table>')==12
    (OUT/'report.html').write_text(html)
    if '--pdf' in sys.argv:
        import weasyprint
        weasyprint.HTML(string=document(True),base_url=str(OUT)+'/').write_pdf(OUT/'report.pdf')
    dump(OUT/'publication.json',dict(inputs=refs,files={str(p.relative_to(ROOT)):digest(p)
         for p in [*SRC.glob('*.py'),*OUT.glob('*.md'),*OUT.glob('report.*'),OUT/'tests.log',
                    *OUT.glob('*/checkpoints.zip'),*OUT.glob('figures/*'),*OUT.glob('movies/*')]}))

if __name__=='__main__':
    main()
