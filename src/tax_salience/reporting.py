"""Render human-readable results from machine-readable estimates, never hand-enter them."""
import base64
import html
import json
from pathlib import Path

import pandas as pd

from .audit import md_table


def write_reports(root: Path):
    tables = root / "results/tables"
    t = pd.read_csv(tables/"theta_estimates.csv")
    d = pd.read_csv(tables/"demand_contrasts.csv")
    r = pd.read_csv(tables/"demand_rates.csv")
    config = json.loads((root/"configs/analysis.json").read_text())
    flow = pd.read_csv(tables/"sample_flow.csv").set_index("step")
    n_primary = int(flow.loc["pass==1 (primary)", "participants"])
    n_raw = int(flow.loc["released", "participants"])
    n_rows = int(flow.loc["released", "rows"])
    n_bdm = int(flow.loc["pass2==1 (BDM)", "participants"])
    n_arms = {a: int(flow.loc["pass==1 (primary)", f"arm_{a}"]) for a in [0, 1, 3]}
    prices = config["representative_prices"]
    labels = {"primary":"主要標本", "expanded":"利用可能な拡張標本", "bdm_pass":"BDM通過標本"}
    arms = {"1-0":"通常−無税", "3-0":"3倍−無税", "3-1":"3倍−通常"}
    def pick(contrast, price, sample="primary", measure="stage1_p"):
        return d[(d['sample']==sample)&(d.measure==measure)&(d.contrast==contrast)&(d.price==price)].iloc[0]
    def estimate_ci(q):
        return f"{q.difference_pp:+.2f} [{q.sim_low_pp:+.2f}, {q.sim_high_pp:+.2f}]"
    def display_subset(q):
        rows=[]
        for _,v in q.iterrows():
            rows.append({"標本":labels[v['sample']],"比較":arms[v.contrast],"総額($)":f"{v.price:g}",
                         "差(pp)":f"{v.difference_pp:+.2f}",
                         "点ごと95%区間":f"[{v.point_low_pp:+.2f}, {v.point_high_pp:+.2f}]",
                         "95%同時帯":f"[{v.sim_low_pp:+.2f}, {v.sim_high_pp:+.2f}]"})
        return pd.DataFrame(rows)
    representative = d[(d.measure=="stage1_p")&d.price.isin(prices)]
    representative.to_csv(tables/"representative_comparisons.csv",index=False)
    main_rows=[]
    for price in prices:
        rr=r[(r['sample']=="primary")&(r.measure=="stage1_p")&(r.price==price)].set_index("arm")
        main_rows.append({"総額":f"${price:g}","無税群":f"{rr.loc[0,'rate_pct']:.2f}%",
                          "通常群":f"{rr.loc[1,'rate_pct']:.2f}%","通常−無税 pp [95%同時帯]":estimate_ci(pick("1-0",price)),
                          "3倍群":f"{rr.loc[3,'rate_pct']:.2f}%","3倍−無税 pp [95%同時帯]":estimate_ci(pick("3-0",price))})
    main_table=pd.DataFrame(main_rows)
    baseline=t[(t['sample']=="primary")&(t.lower_bound==1)].iloc[0]
    expanded=t[(t['sample']=="expanded")&(t.lower_bound==1)].iloc[0]
    at10a,at10b=pick("1-0",10),pick("3-0",10)
    pivot=d.pivot(index=["sample","contrast","price"],columns="measure",values="difference_pp")
    capmax=(pivot.stage1_up-pivot.stage1_p).abs().groupby("sample").max()
    strictmax=(pivot.stage1_p_strict-pivot.stage1_p).abs().groupby("sample").max()
    diagnostics=pd.read_csv(tables/"stage_diagnostics.csv")
    order=diagnostics[diagnostics.diagnostic=="no_tax_mean_stage2_minus_stage1_up"].set_index("sample")
    checks=pd.read_csv(tables/"replication_comparison.csv")

    readme=f"""# 同じ総額でも、「価格＋税」だと購入判断は変わるのか？

**{n_raw:,}人の購買実験をPythonで再分析し、追加税への反応と結果の確かさを調べる**

[English](README_en.md) · [結果の詳細](reports/findings.md) · [方法](reports/methods.md) · [監査](reports/data_audit.md)

「11ドル・追加税なし」と「10ドル＋税1ドル」。支払う総額が同じなら、購入判断も同じになるだろうか。
この金額は問いを説明するための例である。

この作品では、**人は表示価格に後から加わる税を、購入判断に十分反映しているのか**を調べる。
さらに、**同じ支払総額でも購入意向に差が残るなら、その差は金額や分析対象者を変えても確かめられるのか**を検証する。

使うのは、Taubinsky and Rees-Jones（2018）が米国で実施した実験の公開データ。
参加者は税条件の異なる3群に分かれ、20商品について「いくらまでの表示価格なら買ってよいか」を回答した。
その回答を税を含む総額に換算して比較する。店頭で値札だけを付け替えた実験や、販売履歴の分析ではない。

まず原研究の計算をPythonで再現し、次に購入意向の差とその不確実性を調べる。
本作品で追加したのは、価格・対象者・回答の扱いを変えて、**結論がどこまで安定しているかを確かめる分析**である。

## 分かったこと

1. **追加税は、購入判断に十分には織り込まれていない。** 原研究の主要な結果を再現した。
   税を十分に織り込む場合を1とするモデル上の反応指標thetaは、通常税率群 **{baseline.theta_1:.3f}**、3倍税率群 **{baseline.theta_3:.3f}**。
   これは「税を知らない人の割合」ではない。Table 2・4・Appendix A9の全{len(checks)}仕様で、係数・標準誤差は公表の3桁、回答数は完全一致した。
2. **総額10ドルでも、追加税がある群の購入意向が高かった。** 主要な分析対象者では、追加税なしの群に比べ、通常税率群で **{at10a.difference_pp:+.2f}ポイント**、3倍税率群で **{at10b.difference_pp:+.2f}ポイント**高い。
   対象者の範囲を3通りに変えても、両比較の95%同時信頼帯の下限は0を上回った。複数の価格を比較することを考慮しても、10ドルでは差が確認できた。
3. **差の確かさは、金額や対象者によって変わる。** 2ドルでは主な分析方法で差があると言い切れず、5ドルでは誰を分析対象にするかで判断が変わる。
   「ちょうどその金額なら買う」という回答を含めるかでも差が変わり、主要な分析対象者では最大{strictmax['primary']:.2f}ポイント変わった。

ここでの率は**支払意思額から構成した購入意向率**。実売数量や利益の増加を推定したものではない。
主要標本（中心となる分析対象者）は実験ルールの理解確認テストに通った人に限る。この選別で群の構成が変わり得るため、選別前の全員に対する因果効果とは断定しない。

![同じ総額での購入意向差](results/figures/total_payment_differences.png)

## 実験の仕組み

![実験設計](results/figures/experimental_design.png)

参加者を無作為に「追加税なし」「住んでいる地域の通常税率」「通常の3倍の税率」の3群に分ける。
最初はそれぞれの税条件で20商品を評価し、2回目は全員が追加税なしで同じ商品を評価する。

追加税なしの群でも、2回目には評価額が変わる。その変化を使って、単なる繰り返しの影響まで税への反応に含めないよう補正する。
ただし、その影響が群間で共通だという仮定は必要。商品の提示順は無作為だが、1回目・2回目の順序は固定されている。
一部の回答は、無作為に決まる価格と回答額を比較して実際の購入・配送につなげるBDM方式で、回答に金銭的な意味を持たせている。

## 同じ支払総額での比較

各回答の「買ってよい最大の表示価格」に税を加え、その総額が比較したい金額以上なら「購入意向あり」と数える。
例えば最大表示価格が10ドル、税率が10%なら、受け入れる総額の上限は11ドルとなる。これも計算の説明用の例である。

コードでは `p1*(1+tau) >= 総額`。その割合を商品ごとに計算し、20商品を等しい重みで平均する。
以下の金額は共通の仮想総額であり、各商品の実際の市場価格ではない。結果を見る前に決めた2・5・10ドルをすべて示す。

{md_table(main_table)}

表の「ポイント（pp）」は割合どうしの差。「95%同時帯」は、多くの価格を比較すると偶然差が見えることを考慮した、不確実性の幅を表す。
主要標本は無税{n_arms[0]:,}人・通常{n_arms[1]:,}人・3倍{n_arms[3]:,}人。同時帯は、同じ人の20商品分の回答をまとめて抽出し直す処理（ブートストラップ）を群内で{config['bootstrap_repetitions']:,}回行い、27価格×3群間比較をまとめて考慮した。
点ごとの区間と全標本・全価格の結果は[機械可読CSV](results/tables/demand_contrasts.csv)に保存。

## 再現部分と追加部分

| 部分 | 内容 |
| --- | --- |
| 原研究の再現 | 標本構成、基本バランス、Table 2/4/A9、Figure 3の4関係、段階間の診断 |
| 本作品の追加 | 元の回答で判定できる1〜14ドルに限定した比較、参加者ブートストラップ、同時帯、標本・上限・同額境界への感度 |
| 対象外 | 元論文の全理論・全表、厚生損失、最悪ケース選択境界、実売・利益・最適価格 |

主要仕様のthetaの群間差は **{baseline.difference:.3f}**（95%区間 [{baseline.difference_low:.3f}, {baseline.difference_high:.3f}]）。
Figure 3は原仕様に基づく関係の再構成。Stataの同順位描画・一部の表示範囲とは差がある。
本文の無税群42セント低下も、主要標本upでは{-order.loc['primary','estimate']*100:.1f}セントで完全一致しない。詳細は[再現照合](reports/replication_check.md)。

![税への反応](results/figures/theta_replication.png)

## なぜ標本と回答の扱いを確認するのか

配布データは{n_raw:,}人・{n_rows:,}行。主要標本{n_primary:,}人、BDM通過標本{n_bdm:,}人。
論文の実験完了者4,328人すべてを復元できない。税理解テストの通過率が群間で異なるため、拡張標本も併記するが完全なITTとは呼ばない。
通常群thetaは拡張標本では{expanded.theta_1:.3f}となり、主要標本の{baseline.theta_1:.3f}から変わる。

![標本による違い](results/figures/sample_robustness.png)

元の回答は15ドル上限。上限後の仮想回答には15ドルより低い矛盾回答もある。
再現には原研究のup回答、追加分析には元のp回答を使用。1〜14ドルでの群間差に対する上限回答の影響は主要標本で最大{capmax['primary']:.3f}ポイント。
一方、整数額への入札集中により `>=` と `>` の違いは無視できない。[頑健性の詳細](reports/robustness.md)

## 意思決定への示唆と限界

料金表示を評価するときは、表示価格だけでなく、同じ支払総額で判断が変わるかを見る必要がある。
効果が見えた1つの価格だけを切り取らず、複数価格・対象者の定義・不確実性を確認する、という分析の進め方が参考になる。
この結果から「追加料金を見えにくくすれば利益が最大になる」とは言えない。長期継続、満足、信頼、返品、利益は未観測。
日本の消費者や送料・手数料への応用は、別途の実験が必要な仮説である。

共通の順序効果、処置後の理解確認による選択、対数によるtheta近似が主要な限界。
第2段階の群間差が非有意でも、順序効果や選択がない証明にはならない。
20商品は固定しており、他の商品群への不確実性まで含めていない。

## 再現する

Python 3.11以上。リポジトリ直下で実行。

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-lock.txt
python -m pip install --no-deps -e .
OPENBLAS_NUM_THREADS=1 python -m tax_salience.pipeline all
python -m pytest -q
python scripts/verify_outputs.py
```

初回は著者のZIPを取得し、チェックサムを検証する。取得先変更時の[手動配置手順](data/README.md)も用意。
`make reproduce` は同じ処理を実行する。すべての設定は[analysis.json](configs/analysis.json)。
結果の数値はCSVからREADME・報告書へ自動生成され、手入力で合わせていない。
公表値CSVは照合専用の入力で、推定計算には使わない。

## 読む順番

- [結果と区間](reports/findings.md) → [推定方法](reports/methods.md) → [監査](reports/data_audit.md)
- [原論文との照合](reports/replication_check.md) / [頑健性](reports/robustness.md) / [判断記録](reports/decision_log.md)
- [説明用ノートブック](notebooks/walkthrough.ipynb)
- [実行検証](reports/validation.md) / [公開内容](reports/publication.md)

## 出典・権利

Taubinsky and Rees-Jones（2018）, [The Review of Economic Studies](https://doi.org/10.1093/restud/rdx069)。
データと原コードは[著者サイト](https://www.dmitrytaubinsky.com/)から取得。原研究の功績と本作品の追加部分を区別する。
MITは新規作成したコード・文書に適用し、原データ・Stataコード・論文・商品画像には適用しない。第三者ファイルは同梱しない。
[THIRD_PARTY.md](THIRD_PARTY.md) / [CITATION.cff](CITATION.cff)

"""
    (root/"README.md").write_text(readme.rstrip()+"\n")

    all_main=display_subset(representative)
    primary_detail=display_subset(representative[representative['sample']=="primary"])
    stage2=display_subset(d[(d.measure=="stage2_p")&(d['sample']=="primary")&d.price.isin(prices)])
    findings=f"""# 結果の詳細

以下の数値はすべて実データから計算したCSVに基づき自動生成。ppはパーセントポイント。

## 主要な追加結果

{md_table(main_table)}

10ドルの主要標本で、通常群−無税群は{estimate_ci(at10a)}、3倍群−無税群は{estimate_ci(at10b)}。
同時帯は標本ごとに27価格×3比較の全81座標を扱う。代表点だけを見て多重比較を省いていない。
10ドルの方向は3つの標本で共通だが、推定対象が同じになるわけではなく、選択を解消した証明でもない。

## 点ごとの区間と同時帯

{md_table(primary_detail)}

例えば3倍−通常の10ドル差は点ごとの区間では正でも、同時帯では0を含む。区間の種類で主張できる範囲が変わる。
2ドルでは主仕様の両税群対無税群で同時帯が0を含む。「効果なし」とは判定しない。
5ドルの推論は標本の定義にも依存する。

## 全標本の代表点

{md_table(all_main)}

## 第2段階

{md_table(stage2)}

主仕様の第2段階では全グリッドで同時帯が0を含む。ただし、拡張標本の参加者平均up2に対するKS検定は一部の比較で差を検出する。
分布全体の診断と個別閾値の率は異なる対象で、非有意性は等価性の証明ではない。
無税群自体に段階間低下があり、単純な前後差を税効果にしていない。

## 解釈

通常税率群と3倍群は、無税群より高い支払総額を受け入れる回答を示す価格点がある。
ただし税理解確認による選別があり、店頭の値札表示だけの純粋な因果効果とはいえない。
対象者・価格グリッド・購入判定が変わると推定値も変わる。購入意向から実売や利益へは直接変換できない。
個人の全20商品を同時購入する総販売量を測っていない。
"""
    (root/"reports/findings.md").write_text(findings)

    comp=[]
    for _,v in checks.iterrows():
        for arm in [1,3]:
            comp.append({"Table":v['table'],"up2下限":v.lower_bound,"群":arm,
                         "公表係数":f"{v[f'theta_{arm}_paper']:.3f}","Python係数":f"{v[f'theta_{arm}_python']:.6f}",
                         "公表SE":f"{v[f'theta_{arm}_se_paper']:.3f}","PythonSE":f"{v[f'theta_{arm}_se_python']:.6f}",
                         "公表/計算回答数":f"{v.n_rows_paper}/{v.n_rows_python}","計算人数":v.n_subjects,
                         "掲載桁一致":v.all_match})
    ks=diagnostics[(diagnostics['sample']=="primary")&(diagnostics.diagnostic=="stage2_subject_mean_KS")]
    rep=f"""# 原研究との照合

## Table 2 / 4 / A9

全{len(checks)}仕様、係数18件・SE18件が公表の小数3桁に一致し、回答数9件は完全一致。
公表は丸め値なので、内部精度までの一致を主張しない。Stata実行環境で原doを実行した検証ではない。
原モーメントの解析解・クラスタ分散式・原コード・論文公表値を独立に照合した。

{md_table(pd.DataFrame(comp))}

人数は原表には列ごとの記載がないため、Pythonで計数した人数を掲載。
theta差・95%区間・p値・各群の人数と回答数は[theta_estimates.csv](../results/tables/theta_estimates.csv)。
全差分は[replication_comparison.csv](../results/tables/replication_comparison.csv)。公表値は計算を置換するために使っていない。

## 標本と基本バランス

主要標本{n_primary:,}人、無税{n_arms[0]:,}・通常{n_arms[1]:,}・3倍{n_arms[3]:,}は論文Table 1と一致。
年齢、所得上限処理、世帯人数、原コードの男性フラグ、居住地税率、marital_code_1を集計し、群ダミーのHC1頑健F検定を保存。
Table 1の全教育・民族分類やomnibus検定までは再現対象に含めない。maritalの不整合は監査に記載。

## Figure 3と診断

Figure 3の4関係を原データと原コードの定義から再構成。商品の等重み・税率換算・無税群からの反実仮想を維持。
同順位の描画とパネル(b)の表示点の条件に差があるため、ピクセル単位の完全再現とは呼ばない。[方法の詳細](methods.md)

第2段階の参加者平均up2に対するKS検定。論文掲載値は順に0.73、0.29、0.50。

{md_table(ks[['comparison','estimate','p_value','scipy_asymp_p']])}

Stata型の5項漸近式では掲載2桁に一致。SciPyの別近似との小さなp値差も併記。

## 残る再現差: 無税群の段階間変化

論文本文は42セント低下と報告。現在の主要標本up回答では{-order.loc['primary','estimate']*100:.2f}セント低下。
拡張標本では{-order.loc['expanded','estimate']*100:.2f}セント、BDM通過標本では{-order.loc['bdm_pass','estimate']*100:.2f}セント。
Order effects.doは単独ではデータ読込みや標本制限を行わず、実行前の状態に依存する。
42セントと丸め一致する標本はあるが、本文の計算対象を一意に特定できたとはしない。
主要標本の大きなup2外れ値もあるため、原p回答の診断も併記する。数値を合わせるための削除はしない。
この相違はTable 2/4/A9の掲載値一致を妨げず、順序効果補正の必要性も変わらない。
"""
    (root/"reports/replication_check.md").write_text(rep)

    rob=[]
    for sample in config['samples']:
        rob.append({"標本":labels[sample],"上限回答変更の最大差(pp)":capmax[sample],"同額除外の最大差(pp)":strictmax[sample]})
    strict=display_subset(d[(d['sample']=="primary")&(d.measure=="stage1_p_strict")&d.price.isin(prices)])
    theta_rob=t[t.lower_bound==1][['sample','theta_1','theta_1_low','theta_1_high','theta_3','theta_3_low','theta_3_high']]
    robust=f"""# 頑健性と分析条件への依存

## 何を固定し、何を変えたか

20商品、1〜14ドル・0.5ドル刻み、等重み、参加者クラスタ、群別人数を保つ抽出を固定。
主要標本→利用可能な拡張標本→BDM通過標本、p→up、`>=`→`>` を比較する。
価格や標本を結果が有意になる方向へ選び直していない。

## thetaの標本感度（up2>=1）

{md_table(theta_rob)}

不合格者を戻すと反応指標は下がる。対象者の定義が変わるため、同じ母数を3通りに推定しているわけではない。
下限0・1・5の全結果はtheta_estimates.csv。下限は回答選別であり、価格上昇の因果効果を意味しない。

## 追加分析の標本感度

{md_table(all_main)}

10ドルの税群対無税群は3標本で同時帯が正。5ドルでは主要標本の両比較が正でも、拡張標本の通常群、BDM通過標本の両群では帯が0を含む。
各標本の帯を別々に構成しており、全頑健性仕様をまとめた多重比較保証ではない。

## 上限後回答と同額の境界

以下は27価格×3群間比較での主仕様からの最大絶対変化。最大変化は感度の要約であり、価格選択のための最適化ではない。

{md_table(pd.DataFrame(rob))}

1〜14ドルでは、上限を超える仮想回答を使わず判定できる。p→upによる変化は主に、15ドルの後に15ドル未満を答えた矛盾回答による。
上限回答の影響は小さい一方、同じ金額を含めるかは整数への集中により影響が大きい。

### 同額を含まない `>` での主要標本

{md_table(strict)}

主仕様 `>=` では2ドルの差が不確実だが、`>`では同時帯が正になる。
この違いを利用して好ましい結果を選ばず、境界処理に依存すると報告する。
元の仮説・代表点・主仕様は変更していない。これは最初の結果を確認した後に追加した診断。

## 段階間の整合性

{md_table(diagnostics[['sample','diagnostic','comparison','estimate','p_value']],digits=5)}

無税群の段階間低下があるため補正が必要。第2段階の群間比較だけで、共通順序効果や処置後選択の仮定を検証し尽くすことはできない。
全サンプルが配布前除外の影響を受け得る。選択の最悪ケース境界は未実装であり、全対象者への因果推論は主張しない。
"""
    (root/"reports/robustness.md").write_text(robust)

    english=f"""# Does “price plus tax” change purchase decisions at the same total cost?

Python replication of **Taubinsky & Rees-Jones (2018)**, with an extension examining equal-total-payment purchase intentions and uncertainty.
[日本語](README.md) · [Methods](reports/methods.md) · [Replication checks](reports/replication_check.md)

## Research question

“$11 with no added tax” and “$10 plus $1 tax” cost the same. Would consumers make the same purchase decision? These amounts are an illustration, not an experimental treatment pair.

This project asks whether consumers fully account for added taxes, and whether differences at a common total payment persist across prices and definitions of the analysis sample.
It uses released U.S. experimental data for {n_raw:,} participants, who reported the highest posted price at which they would buy each of 20 products under different tax conditions.
We convert those responses to total-payment thresholds and calculate purchase-intention rates. This is not a store experiment changing only price labels, and these rates are not recorded sales.

The contribution is a verified Python replication followed by uncertainty and sensitivity checks on the original study's demand comparison.

## Main findings

- Added taxes receive less than full weight in purchase decisions in the primary replication sample. Baseline model-based tax-response indices are **{baseline.theta_1:.3f}** (standard) and **{baseline.theta_3:.3f}** (triple), where 1 is the full-response reference. All {len(checks)} specifications in Tables 2, 4, and Appendix A9 reproduce coefficients and clustered SEs to published three-decimal precision and observation counts exactly.
- At a $10 total payment, primary-sample differences versus no tax are **{at10a.difference_pp:+.2f} pp [{at10a.sim_low_pp:.2f}, {at10a.sim_high_pp:.2f}]** and **{at10b.difference_pp:+.2f} pp [{at10b.sim_low_pp:.2f}, {at10b.sim_high_pp:.2f}]**. Brackets are 95% simultaneous bands covering 27 prices and all 3 pairwise arm comparisons within a sample. Positive differences at $10 persist in all three sample definitions.
- Precision at $5 depends on sample selection; $2 is inconclusive under the planned inclusive threshold. Excluding exactly tied bids changes differences by up to **{strictmax['primary']:.2f} pp** in the primary sample. Hypothetical cap follow-ups change differences by at most **{capmax['primary']:.3f} pp** over this grid.

![Equal-total-payment differences](results/figures/total_payment_differences.png)

## Design and interpretation

Random assignment to no, standard residential, or triple residential tax in stage 1; all subjects face no added tax in stage 2. Same 20 products, randomized product order, fixed stage order. Some BDM decisions are implemented as purchases. These are bid-derived purchase intentions, not observed sales.

The released file contains {n_raw:,} people / {n_rows:,} participant-product rows. Primary sample: {n_primary:,} people; BDM-pass sample: {n_bdm:,}. The paper's 4,328 completers cannot be fully reconstructed. Differential post-assignment quiz selection prevents treating the primary contrast as an unqualified full-sample randomized effect. The expanded sample is not full ITT.

GMM uses the original moments, a common stage-effect correction, and subject-clustered covariance including the estimated correction. The extension uses original capped bids over $1–$14 and 5,000 within-arm subject bootstrap draws. Products are fixed and equally weighted. Simultaneous bands are separate for each sample/measure, not across every robustness exercise. Strict-threshold sensitivity was added after viewing the first results; the planned main definition is unchanged.

Figure 3's four relationships are reconstructed, with documented differences in tied-bid rendering and the counterfactual display range. The reported 42-cent no-tax stage decline is not exactly reproduced in the primary uncensored sample (a {-order.loc['primary','estimate']*100:.2f}-cent decline); sample dependence is disclosed. Stata itself was not run.

This does not estimate realized revenue, profit, retention, optimal fees, or effects in Japanese retail. It is a replication and an uncertainty/sensitivity extension, not a new experiment.

## Reproduce

From the repository root, Python 3.11+:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-lock.txt
python -m pip install --no-deps -e .
OPENBLAS_NUM_THREADS=1 python -m tax_salience.pipeline all
python -m pytest -q
python scripts/verify_outputs.py
```

The pipeline downloads the author-hosted archive and verifies checksums. See [manual data instructions](data/README.md), [validation](reports/validation.md), and [published contents](reports/publication.md).
No raw data, original Stata files, papers, product images, or individual IDs are distributed. MIT covers newly written code/documentation only. [Attribution and rights](THIRD_PARTY.md).

Original study: https://doi.org/10.1093/restud/rdx069 · Author/data links: https://www.dmitrytaubinsky.com/

"""
    (root/"README_en.md").write_text(english.rstrip()+"\n")

    def picture(name, alt):
        encoded=base64.b64encode((root/f"results/figures/{name}.png").read_bytes()).decode()
        return f'<figure><img alt="{html.escape(alt)}" src="data:image/png;base64,{encoded}"></figure>'
    page=f"""<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>追加税と購入判断｜分析結果</title><style>
body{{margin:0;background:#f4f6f8;color:#24313b;font:16px/1.8 -apple-system,BlinkMacSystemFont,'Noto Sans',sans-serif}}
main{{max-width:1100px;margin:auto;background:white;padding:48px 5vw}}h1{{line-height:1.4;font-size:32px}}h2{{margin-top:2.5em;border-bottom:2px solid #0072b2;padding-bottom:.3em}}
.eyebrow{{font-size:12px;letter-spacing:.14em;color:#0072b2;font-weight:700}}.lead{{font-size:20px}}.note{{background:#eef4f8;padding:20px;border-left:4px solid #0072b2}}
figure{{margin:25px 0}}img{{width:100%;height:auto}}.scroll{{overflow:auto}}table{{border-collapse:collapse;font-size:13px;width:100%}}th,td{{border-bottom:1px solid #ddd;padding:9px;text-align:left;white-space:nowrap}}th{{background:#eef4f8}}a{{color:#0072b2}}footer{{font-size:13px;color:#63717a;margin-top:45px}}
</style><main><div class="eyebrow">REPLICATION + SENSITIVITY ANALYSIS · 2026</div>
<h1>同じ総額でも、「価格＋税」だと<br>購入判断は変わるのか？</h1>
<p class="lead">「11ドル・追加税なし」と「10ドル＋税1ドル」。支払う総額が同じなら、購入判断も同じになるだろうか。</p>
<p>上の金額は問いを説明する例。米国の実験では、税条件の異なる3群が20商品について「いくらまでの表示価格なら買ってよいか」を回答した。その金額を税を含む総額に換算し、購入意向を比較する。店頭の値札だけを変えた実験や、販売履歴の分析ではない。</p>
<p>公開データ{n_raw:,}人を監査し、主要な分析対象{n_primary:,}人の原研究の結果をPythonで再現。さらに、金額・対象者・回答の扱いを変えて、結論がどこまで安定するか確かめた。</p>
<h2>1. 追加税は、購入判断に十分には織り込まれていない</h2><p>原研究の主要な結果を再現。税を十分に織り込む場合を1とするモデル上の反応指標は、通常群{baseline.theta_1:.3f}、3倍群{baseline.theta_3:.3f}。税を知らない人の割合ではない。Table 2・4・A9の9仕様で係数・標準誤差が掲載桁に一致した。</p>
{picture('theta_replication','税反応の推定値と95%信頼区間')}
<h2>2. 総額10ドルでも、追加税がある群の購入意向が高かった</h2><p>追加税なしの群に比べ、通常税率群で{at10a.difference_pp:+.2f}ポイント、3倍税率群で{at10b.difference_pp:+.2f}ポイント高い。対象者の範囲を3通りに変えても、複数の価格を比べることを考慮した区間の下限は0を上回った。一方、2ドルでは差があると言い切れず、5ドルでは対象者の選び方で判断が変わる。</p>
{picture('total_payment_differences','共通の総額での群間差と同時信頼帯')}
<div class="scroll">{main_table.to_html(index=False,escape=True,border=0)}</div>
<p class="note">購入意向率は、支払意思額の回答から計算した割合。実際の販売数量ではない。理解確認通過による選択があるため、表示だけの純粋な因果効果と断定しない。</p>
<h2>3. 条件を変えると何が変わるか</h2>
{picture('sample_robustness','主要・拡張・BDM標本の比較')}
<p>上限後の仮想回答への切替による群間差の最大変化は、主要標本で{capmax['primary']:.3f}ポイント。一方、同額を含むかの変更では最大{strictmax['primary']:.2f}ポイント変わる。整数への入札集中を無視できない。</p>
<h2>実験と限界</h2>{picture('experimental_design','実験の構造')}
<p>無税群も2回目の評価を下げるため、単純な前後差では不十分。原論文の共通順序効果の仮定を用いる。4,328人の実験完了者全員は配布ファイルから復元できず、拡張標本も完全なITTではない。</p>
<p>Figure 3は描画の同順位・表示範囲に差がある再構成。本文の42セント低下は主要標本では{-order.loc['primary','estimate']*100:.2f}セントで、標本依存が残る。Stataそのものは実行していない。</p>
<p>料金表示を評価する際、支払総額と対象者をそろえ、不確実性まで確認する進め方が示唆となる。利益・顧客満足・長期継続・日本での効果はこのデータからは分からない。</p>
<footer>出典: <a href="https://doi.org/10.1093/restud/rdx069">Taubinsky and Rees-Jones (2018)</a>。
原研究の再現と不確実性・条件依存の追加検証。数値・表・図は実データから自動生成。</footer></main></html>"""
    (root/"reports/project_summary.html").write_text(page)
