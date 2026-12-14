# 検証仕様と資料の対応（確認標本を生成する前に作成）

GitHub main と手元の main は 26df166a67dd3abc48a80f134e4a4c077659ffe7。開始時にステージ済み・未ステージの変更と未追跡ファイルはなく、対象下に AGENTS.md なし。指定版 47dc8e698e21f1432e1b37f559ee1143295dfdbf との差は進捗報告の6ファイルのみ。README と29テストを確認、開始時全件成功。Miniforge Python 3.12.9、macOS arm64。隣接 local_gaussian_closure は c17f016407a4cc958a85a69e80511b7b7a744176。新しい計算はここで自己完結させ、隣接研究は変更しない。

添付は依頼文のみ。画像と page6_theory.tex / .pdf の同名ファイル、movement_note(1).pdf は未確認。以下の P は上位の「意思層+移動層_仮説に対しての理論検証.pdf」（12月7日、全9頁、明記された発表第6頁の三問）、M は上位の「同期型移動層追加理論/output/pdf/movement_note.pdf」（10月21日版）。P末尾のTeX内コードは未入手。プロジェクト内「進捗報告/進捗報告.tex」§1末尾（12月6日）の8.2%は予測、後日のP p.4では直接反復済み。添付画像そのものとの一致は未判定。

|区分|理論・仮定|観測量と実装|既存資料（outputs/ 以下）と今回補う点|
|---|---|---|---|
|更新則|M §2,4,6 / P (13) 固定社会ラベルに有向乱れ|decisions.ring_kernel, SocialRing.sample/update。R<N/2、自己なし、左右重み和1、Jij=μi+0.7ξij、受け手ごとμi共有、負も保持。H=0は旧符号|nd_pilot/observations.json と標本再生成を照合。局所場の端点を別検査|
|更新則|M §§9–12,16.1 / P pp.1,7 一方向|coupled.run と movement.Corridor.step。左右のない右進一セル、旧占有排他、流入なし、L+1吸収。退出後も更新|phase_prediction/checkpoints と既存テスト。位置からの帰還なしを利用して履歴を再生|
|平均意思|M (2.23–27), §7, (9.11), 付録B,E / P (1–6)|定幅 s、v=Ku、G=erf((h+μv−φ̄)/(√2s))、G′=√(2/π)μ exp(−z²/2)/s。timescale_ratio.closure は既存の有限振幅比も予測に使用|timescale_ratio/closure*.csv。改めて解析微分と非線形射影を比較し整数最小値・符号・他モードを検査|
|平均意思|M §16 / P (7–12) 非退化 B>1 の下側安定枝|timescale_ratio.spinodal、隣接 src/model.py。δ、λ、残留率、交差幅と漸近傾き|timescale_ratio/crossings,spinodal。両閾値、固定kと固定q、有限核の上限、交差なし、競合距離を追加|
|二値|P (13–16) 固定外場に戻す|timescale_ratio.binary_seed, paired。D, Δm, 初期余裕、対の再現、位相差|timescale_ratio/binary*.csv、sampling.json。既存集計と代表再実行を区別。標本内位相平均・初期過渡・次の伝播を追加|
|二値と輸送|P (17–18) 同期・追越しなし|phase_prediction.predict,verify。入口の在系者のみ、訪問集合、最前の恒久停止者、E∞|phase_prediction/existing,new_seeds。ℓ=1はP p.8の再現。新規標本で時計間の差を測定|
|介入|M §11,15,付録D、P p.7|stop_propagation.two_body と timescale_transport.transport の許可・区間記録。max(0,K−g) と解除試行を分離|stop_propagation/two_body,single_people,natural と timescale_ratio/intervals。既存の許可変更とは別に外場一更新で位置差を追い、人数・時刻・在系人時間を比較|
|サイズ|P (18)、M §16.1|size_study.geometry,sample、R=4、初期セル2i、L=2N+16、h=0.70、Nd=1|size_study/samples.csv, representative.json は最前順位中心。全停止者を復元し、出現率・条件付き順位の寄与、相関を推定|

M の G1 では V=sφ²+sμ²v²+σJ²ΣK²。x=(h+μv−φ̄)/√V とおけば G′=2ϕ(x)[μ/√V−xV′/(2V)]（ϕは標準正規密度）。G2 はさらに (μ²+sμ²)ΣKij²(1−uj²) を加え、線形化にも K² の別の畳み込みが入る。本検証で反復するのは G0。二値標本への同定はしない。

人口 N はコードの M、社会環のラベル添字は後方から0始まり。物理セルは1…L、σ=0.2、R=4。試行 t≥1 の入力は更新 n=tNd+ℓ 直後。通常ℓ=0、ℓ=1は初回に1更新追加。Δtm=1、Δtd=1/Nd。介入直後の自由更新番号は0。旧データは全表再集計と代表条件の再走に限定し、欠けている停止者群に必要な旧意思周期は再生成する。確認群の条件・打切り・解析窓は予備結果を踏まえ別途固定する。
