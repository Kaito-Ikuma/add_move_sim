# 追加数値検証を再現する

報告は [日本語本文](../outputs/verification/results.md)、採用版は [active.json](../outputs/verification/active.json)。実行場所は add_move_sim 直下。別の作業コピーで掲載版の生データだけを利用する場合は、まず `python -B -m verification.recheck restore` でチェックポイントを展開する。既存の出力や隣接ライブラリに書き込まない。実行中は Python の assert を有効にする。Miniforge Python 3.12.9、NumPy 2.2.4、SciPy 1.15.2、mpmath 1.3.0、pandas 2.2.3、Matplotlib 3.10.1、Pillow 11.1.0、markdown-it-py 3.0.0、FFmpeg 7.1.1。描画は macOS のヒラギノ角ゴシックを使用。

## 実行順

```sh
export PATH=/opt/homebrew/Caskroom/miniforge/base/bin:$PATH
export MPLCONFIGDIR=/private/tmp/mpl_addmove_verify
python -B -m unittest discover -v
python -B -m verification.audit
python -B -m verification.recheck pilot
python -B -m verification.average
python -B -m verification.runs paired
python -B -m verification.runs size
python -B -m verification.analyze
python -B -m verification.evidence
python -B -m verification.figures
python -B -m verification.movies
python -B -m verification.recheck pack
python -B -m verification.publish
python -B -m verification.validate
```

PDFも再生成する場合は publish の行を `DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib python -B -m verification.publish --pdf` に置き換える。WeasyPrint 65.0、Homebrew のPangoとNoto Sans JPを使用。validate は書き出し後に符号マスク・退出イベント・全位相から掲載値を独立に数え、HTMLに埋め込んだ媒体の一致とファイルのハッシュを検査する。検査値は今回の採用版の回帰テストに限る。

予備の標準出力は pilot-*/pilot.json に保存した。採用した事前設定は plan.json に固定。別設定用の汎用パラメータ探索器ではなく、固定した計画を再実行するコードである。標本数や条件を変える場合は解析・図の条件指定と本文にも反映する。

- runs は設定・基準版・実際のソースファイルのSHA-256・実行環境をキーにした別ディレクトリに書く。署名が同じなら完了済みの標本×外場（サイズ系列は人数×標本）を読み、欠けたものだけを埋める。標本内では生成済みの乱れ・配置・履歴と開始更新が同じパルスを共用する。書込み単位は原子的に置換する。途中で止まった場合は同じコマンドを再実行する。average は軌道と交差の組ごとに再開する。index.csv の sha256 で破損を調べる。
- 集計を作り直す際は analyze から、元CSV等を維持して図や動画だけを直す際は figures または movies から実行する。描画用のCSVと代表軌道は active.json から読む。publish は本文とCSVの対応、図、動画の参照を点検し、HTMLと索引を作る。HTMLの図・動画は埋め込み。外部資料とリンク先のファイルは元の配置で開く。
- 分析結果は主に analysis-*/、整数境界の60桁検算・代表軌道・不一致例は evidence-*/。集計の乱数は標本単位の多項分布による再抽出。各実行の manifest.json は設定・入力の同一性、status.json は終了理由、時間と計算規模を記録する。RSSはmacOSのプロセス最大常駐バイト数で段階別の増分ではない。開始・終了はUTC。
- 掲載用に `python -B -m verification.recheck pack` が個別チェックポイントを同じ実行ディレクトリの checkpoints.zip にも集約する。版管理から除くのは個別展開分だけである。別の作業コピーでは `python -B -m verification.recheck restore` で採用版の展開分を復元する。展開先に異なる内容があれば停止する。既存ファイルを消さない。

## 生データの読み方

```python
from verification.runs import OUT, read
ids = read(OUT / "active.json")
sample = read(OUT / ids["paired"] / "raw/10173_0.35.json.gz")
ctrl = sample["controls"]["4_0"]
pulse = sample["tests"]["first_4_0.1"]
case = pulse["case"]
print(ctrl["events"], case["events"], pulse["diff_times"])
print(sample["pairs"][pulse["pair"]]["trace"])
```

- paired は `raw/{seed}_{h}.json.gz`。size は `raw/{N}_{seed}.json.gz`。再生成は engine.realize。乱れ用 Random(seed) と初期化用 Random(seed+1000)。fingerprint は全有向辺・しきい値・初期意思・セル・L を含む。同じ種番号をサイズ間で対応させない。旧サイズの source=legacy では、seed 2001以外の移動結果は旧表である。
- states は絶対更新0から周期末まで、nc と p で反復。符号列、初期セル x、各配列は ids 順。対番号 u_dh は介入する絶対更新と振幅。trace.n は自由更新、absolute は絶対更新。plus と minus はそれぞれ介入側だけが正・負のIDを立てた整数マスク。最下位ビットはP01、regular では文字列0。flipped と events のID添字は0始まり。A1 は k=1 の符号付き射影。ratio は絶対比、初期射影の絶対値が10⁻¹⁴以下なら null。trace 末尾後は pair_start から pair_p 行を反復。shift は介入側の位相から対照を引いて p を法とした値。read_D は実際の初回読取から対の周期を含む整数列。
- controls は Nd_ℓ、tests は開始規則_Nd_Δh。入口情報は pre、entry、active、phases、signs、出口側からの ranks（1始まり）、block_ids、block_cells、gaps（順位差）、cell_gaps（セル差）。cov1等は標本内平均で中心化した共分散。相関表は全体の停止者率で中心化した別の統計量。exit_times の null は未退出。events は [試行, ID添字]、E(t) は試行≤t のイベント数。ET は200時点、final は確定値。intention、exclusion は終了までの個別累計、I_T と X_T は200試行までの総数。t_end と repeat は認証時刻と反復始点。None の位置は在系フラグ偽。非退出者を退出時刻の平均に入れない。
- 代表軌道の frames は初期を含む移動後位置 x、読取意思 s、各試行の actions。I は意思停止、X は排他、M は移動、E は退出を伴う移動、点は既退出。certification後の表示は反復区間の再生。動画の共通時間は移動試行。初期や注目試行の静止時間を延ばした。
- average の trace_NNN.json.gz は [メタ情報, 行列]、各行は [n, 符号付きA, 残留率, 漏れのRMS, 平均偏差]。id は residual.csv と共通。cross.csv の exists=False は線形交差がない場合、空欄は未定義。below_precision は射影の丸め注意域。線形の時間は n_q 更新、τ と ε の値は Δtₘ=1 で等しい。
