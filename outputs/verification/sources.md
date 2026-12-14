# 図表から数値と計算に戻る

各実行IDから設定、コードのハッシュ、依存版または直前の入力IDに進める。主設定は [plan.json](../../verification/plan.json)。標本別の入力・対の時系列・移動履歴は表末尾のチェックポイントに収録。生データは [engine.py](../../verification/engine.py) で作成した。展開方法と列定義は [再現手順](../../verification/README.md) にある。

|対象|実行ID・設定|一次表・補助表・軌道|実行コード|
|---|---|---|---|
|旧表と再現条件|[audit-4ce084b37a79](audit-4ce084b37a79/manifest.json)|[previous_pulses.csv](audit-4ce084b37a79/previous_pulses.csv) ・ [status.json](audit-4ce084b37a79/status.json) ・ [offset.json.gz](audit-4ce084b37a79/offset.json.gz)|[audit.py](../../verification/audit.py)|
|予備計算|[pilot-31fe6657815b](pilot-31fe6657815b/manifest.json)|[pilot.json](pilot-31fe6657815b/pilot.json)|[pilot.py](../../verification/pilot.py)|
|Q1 図1A・整数最小値・固定波数|[average-c6decc0e9693](average-c6decc0e9693/manifest.json)|[residual.csv](average-c6decc0e9693/residual.csv) ・ [trace32.csv](average-c6decc0e9693/trace32.csv) ・ [checkpoints.zip](average-c6decc0e9693/checkpoints.zip)|[average.py](../../verification/average.py)|
|Q1 図1B・2閾値の交差|[average-c6decc0e9693](average-c6decc0e9693/manifest.json)|[cross.csv](average-c6decc0e9693/cross.csv) ・ [fits.csv](average-c6decc0e9693/fits.csv)|[average.py](../../verification/average.py)|
|Q1 図1C・D・競合距離・精度|[average-c6decc0e9693](average-c6decc0e9693/manifest.json)|[competition.csv](average-c6decc0e9693/competition.csv) ・ [residual.csv](average-c6decc0e9693/residual.csv) ・ [precision.csv](average-c6decc0e9693/precision.csv) ・ [fits.csv](average-c6decc0e9693/fits.csv)|[average.py](../../verification/average.py)|
|Q1 最小整数の不一致全件|[evidence-5e776c18801f](evidence-5e776c18801f/manifest.json)|[integer_check.csv](evidence-5e776c18801f/integer_check.csv)|[evidence.py](../../verification/evidence.py)|
|Q2 図2・分類・余裕と持続|[analysis-5e17b23a8970](analysis-5e17b23a8970/manifest.json)|[decisions.csv](analysis-5e17b23a8970/decisions.csv) ・ [pulse_summary.csv](analysis-5e17b23a8970/pulse_summary.csv) ・ [survival.csv](analysis-5e17b23a8970/survival.csv) ・ [lifetime.csv](analysis-5e17b23a8970/lifetime.csv) ・ [propagation.csv](analysis-5e17b23a8970/propagation.csv) ・ [linearity.csv](analysis-5e17b23a8970/linearity.csv)|[analyze.py](../../verification/analyze.py)|
|Q2 階段状応答・相殺・増加|[evidence-5e776c18801f](evidence-5e776c18801f/manifest.json)|[staircase.csv](evidence-5e776c18801f/staircase.csv) ・ [cancellation.csv](evidence-5e776c18801f/cancellation.csv) ・ [firsts.csv](evidence-5e776c18801f/firsts.csv) ・ [nonmonotone.csv](evidence-5e776c18801f/nonmonotone.csv)|[evidence.py](../../verification/evidence.py)|
|Q3 図3A・動画1|[audit-4ce084b37a79](audit-4ce084b37a79/manifest.json)|[offset.json.gz](audit-4ce084b37a79/offset.json.gz) ・ [legacy_102.json.gz](audit-4ce084b37a79/legacy_102.json.gz)|[audit.py](../../verification/audit.py)|
|Q3 図3B・6時計の差|[analysis-5e17b23a8970](analysis-5e17b23a8970/manifest.json)|[natural.csv](analysis-5e17b23a8970/natural.csv) ・ [ranges.csv](analysis-5e17b23a8970/ranges.csv) ・ [clock_summary.csv](analysis-5e17b23a8970/clock_summary.csv) ・ [clock_differences.csv](analysis-5e17b23a8970/clock_differences.csv) ・ [span.csv](analysis-5e17b23a8970/span.csv) ・ [vs1.csv](analysis-5e17b23a8970/vs1.csv)|[analyze.py](../../verification/analyze.py)|
|Q4 図4A・B・介入比較と経路|[analysis-5e17b23a8970](analysis-5e17b23a8970/manifest.json)|[effects.csv](analysis-5e17b23a8970/effects.csv) ・ [categories.csv](analysis-5e17b23a8970/categories.csv) ・ [paths.csv](analysis-5e17b23a8970/paths.csv) ・ [impact.csv](analysis-5e17b23a8970/impact.csv) ・ [contrasts.csv](analysis-5e17b23a8970/contrasts.csv) ・ [delta_final.csv](analysis-5e17b23a8970/delta_final.csv)|[analyze.py](../../verification/analyze.py)|
|Q4 図4C・D・動画2|[evidence-5e776c18801f](evidence-5e776c18801f/manifest.json)|[examples.csv](evidence-5e776c18801f/examples.csv) ・ [rejoin_effect.json.gz](evidence-5e776c18801f/rejoin_effect.json.gz) ・ [rejoin_none.json.gz](evidence-5e776c18801f/rejoin_none.json.gz)|[evidence.py](../../verification/evidence.py)|
|Q4 動画3・悪化例|[evidence-5e776c18801f](evidence-5e776c18801f/manifest.json)|[examples.csv](evidence-5e776c18801f/examples.csv) ・ [persist_effect.json.gz](evidence-5e776c18801f/persist_effect.json.gz) ・ [persist_none.json.gz](evidence-5e776c18801f/persist_none.json.gz) ・ [negative.json.gz](evidence-5e776c18801f/negative.json.gz)|[evidence.py](../../verification/evidence.py)|
|Q5 図5・寄与と間隔|[analysis-5e17b23a8970](analysis-5e17b23a8970/manifest.json)|[blockers.csv](analysis-5e17b23a8970/blockers.csv) ・ [size_summary.csv](analysis-5e17b23a8970/size_summary.csv) ・ [decomposition.csv](analysis-5e17b23a8970/decomposition.csv) ・ [gaps.csv](analysis-5e17b23a8970/gaps.csv) ・ [correlations.csv](analysis-5e17b23a8970/correlations.csv)|[analyze.py](../../verification/analyze.py)|
|Q2–4 標本別入力・意思対・逐次移動|[paired-03fca4ce14fe](paired-03fca4ce14fe/manifest.json)|[index.csv](paired-03fca4ce14fe/index.csv) ・ [checkpoints.zip](paired-03fca4ce14fe/checkpoints.zip)|[runs.py](../../verification/runs.py)|
|Q5 旧標本の補完・新規計算|[size-8713c902ea90](size-8713c902ea90/manifest.json)|[index.csv](size-8713c902ea90/index.csv) ・ [checkpoints.zip](size-8713c902ea90/checkpoints.zip)|[runs.py](../../verification/runs.py)|
|検算・探索上限|[analysis-5e17b23a8970](analysis-5e17b23a8970/manifest.json)|[checks.csv](analysis-5e17b23a8970/checks.csv) ・ [status.json](analysis-5e17b23a8970/status.json)|[analyze.py](../../verification/analyze.py)|

## 図・動画・既存表

図は [figures.py](../../verification/figures.py)、動画は [movies.py](../../verification/movies.py)。図2Bの曲線は decisions.csv の first から整数時刻ごとに復元した。縦軸は標本ごとの残存位相率を全標本で平均し、同じ重みで求めた初期応答率で割った値。動画の表示時刻を延長する部分は完全状態の反復証明を使った。

[図1 PNG](figures/q1.png) [SVG](figures/q1.svg) ・ [図2 PNG](figures/q2.png) [SVG](figures/q2.svg) ・ [図3 PNG](figures/q3.png) [SVG](figures/q3.svg) ・ [図4 PNG](figures/q4.png) [SVG](figures/q4.svg) ・ [図5 PNG](figures/q5.png) [SVG](figures/q5.svg)

[動画1](movies/clock.mp4) ・ [動画2](movies/rejoin.mp4) ・ [動画3](movies/persist.mp4) ・ [復号検査](movies/render.json) ・ [テスト記録](tests.log) ・ [ハッシュ一覧](sources.csv)

旧表は [残留とパルス](../timescale_ratio/results.md)、[位相](../phase_prediction/results.md)、[停止区間](../stop_propagation/results.md)、[人数](../size_study/results.md)。読み込んだ既存ファイルの版は audit 実行の manifest.json を参照。

## 計測

|実行|所要秒|ピーク常駐 MiB|状態|
|---|---:|---:|---|
|pilot-31fe6657815b|0.899|26.9|complete|
|audit-4ce084b37a79|0.352|30.4|complete|
|average-c6decc0e9693|3.879|86.5|complete|
|paired-03fca4ce14fe|11.104|28.5|complete|
|size-8713c902ea90|9.820|32.0|complete|
|analysis-5e17b23a8970|7.669|214.5|complete|
|evidence-5e776c18801f|1.110|114.5|complete|

主群の実行回数は768標本×2外場。サイズ系列は旧256件と追加1,536件。繰り返しの測定や図生成は実行時間に合算していない。旧条件の退出を全件再計算したという意味ではない。
