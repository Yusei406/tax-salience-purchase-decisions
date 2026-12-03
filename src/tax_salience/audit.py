"""Machine-generated audit without participant-level output."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from pandas.io.stata import StataMissingValue

from .data import SUBJECT_COLUMNS, select_sample, tax_rate


def md_table(d: pd.DataFrame, digits: int = 3) -> str:
    def fmt(v):
        if pd.isna(v):
            return "—"
        if isinstance(v, (float, np.floating)):
            return f"{v:.{digits}f}"
        return str(v).replace("|", "\\|")
    lines = ["| " + " | ".join(map(str, d.columns)) + " |", "| " + " | ".join(["---"]*len(d.columns)) + " |"]
    return "\n".join(lines + ["| " + " | ".join(map(fmt, row)) + " |" for row in d.itertuples(index=False, name=None)])


def run_audit(root: Path, d: pd.DataFrame) -> dict:
    tables = root / "results/tables"
    raw_path = root / "data/raw/Data packet/Data with appends.dta"
    with pd.io.stata.StataReader(raw_path) as reader:
        labels, value_labels = reader.variable_labels(), reader.value_labels()
    raw_missing = pd.read_stata(raw_path, convert_categoricals=False, convert_missing=True)
    tags = {}
    for c in raw_missing.columns:
        values = raw_missing[c]
        if values.dtype == object:
            counts = values.map(lambda x: str(x) if isinstance(x, StataMissingValue) else None).dropna().value_counts()
            if len(counts):
                tags[c] = counts.to_dict()
    missing = pd.DataFrame({"variable": d.columns, "row_missing": d.isna().sum().values,
                            "subject_missing": d.drop_duplicates("id").isna().sum().values,
                            "blank_strings": [int(d[c].map(lambda x: isinstance(x, str) and not x.strip()).sum()) for c in d.columns]})
    missing.to_csv(tables / "missingness.csv", index=False)
    steps = [("released", np.ones(len(d), dtype=bool))]
    mask = np.ones(len(d), dtype=bool)
    for label, condition in [("zero==0", d.zero == 0), ("missing==0", d.missing == 0),
                             ("taxc>0", d.taxc > 0), ("pass==1 (primary)", d["pass"] == 1),
                             ("pass2==1 (BDM)", d.pass2 == 1)]:
        mask = mask & condition
        steps.append((label, mask.copy()))
    flow = []
    for name, keep in steps:
        s = d.loc[keep]
        row = {"step": name, "participants": s.id.nunique(), "rows": len(s)}
        row.update({f"arm_{a}": s.loc[s.taxsize == a, "id"].nunique() for a in (0, 1, 3)})
        flow.append(row)
    flow = pd.DataFrame(flow)
    flow.to_csv(tables / "sample_flow.csv", index=False)
    p = d.drop_duplicates("id")
    selection = p.groupby("taxsize").agg(n=("id", "size"), tax_quiz_pass=("pass", "mean"), bdm_quiz_pass=("pass2", "mean"))
    selection.to_csv(tables / "selection_rates.csv")
    caps = []
    for sample in ["primary", "expanded", "bdm_pass"]:
        s = select_sample(d, sample)
        for k in [1, 2]:
            original, uncensored = s[f"p{k}"], s[f"up{k}"]
            caps.append({"sample": sample, "stage": k, "rows": len(s), "at_15": int((original == 15).sum()),
                         "p_zero": int((original == 0).sum()), "up_zero": int((uncensored == 0).sum()),
                         "up_below_15_when_cap": int(((original == 15) & (uncensored < 15)).sum()),
                         "up_gt_15": int((uncensored > 15).sum()), "up_max": uncensored.max(),
                         "up_99pct": uncensored.quantile(.99),
                         "changes_away_from_cap": int(((original != 15) & (original != uncensored)).sum())})
    caps = pd.DataFrame(caps)
    caps.to_csv(tables / "bid_audit.csv", index=False)
    ranges = pd.DataFrame([{ "variable": c, "min": d[c].min(), "median": d[c].median(), "p99": d[c].quantile(.99), "max": d[c].max()}
                           for c in ["taxc", "p1", "p2", "up1", "up2", "income", "taxbelief", "answer", "age"]])
    ranges.to_csv(tables / "numeric_ranges.csv", index=False)
    codes = {c: sorted(d[c].dropna().unique().tolist()) for c in ["gender", "education", "ethnicity", "taxsize", "pass", "pass2", "marital", "attention", "zero", "missing"]}
    result = {"rows": len(d), "columns": len(d.columns), "participants": d.id.nunique(), "products": d.number.nunique(),
              "duplicate_id_product": int(d.duplicated(["id", "number"]).sum()),
              "both_stages_complete": bool(d[["p1", "p2", "up1", "up2"]].notna().all().all()),
              "participant_attributes_consistent": bool((d.groupby("id")[SUBJECT_COLUMNS].nunique(dropna=False) <= 1).all().all()),
              "all_20_products": bool((d.groupby("id").number.nunique() == 20).all()),
              "presentation_orders_are_permutations": {c: bool(d.groupby("id")[c].apply(lambda x: set(x) == set(range(1, 21))).all()) for c in ["order", "orderb"]},
              "tau_min": tax_rate(d).min(), "tau_max": tax_rate(d).max(),
              "stata_variable_labels": labels, "stata_value_labels": value_labels,
              "stata_missing_tags": tags, "observed_codes": codes}
    (root / "reports/audit.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    manifest = json.loads((root / "reports/source_manifest.json").read_text())
    report = f"""# データ監査

自動生成。対象は著者の公開ファイル。個票・参加者IDを出力せず、集計だけを掲載。

## 取得と整合性

- 出典: [著者ページ](https://www.dmitrytaubinsky.com/) の Replication Code。
- 取得日時（UTC）: {manifest['first_acquired_utc']}
- ZIP SHA-256: `{manifest['archive_sha256']}`
- DTA SHA-256: `{manifest['files']['Data packet/Data with appends.dta']['sha256']}`
- {len(d):,}行・{len(d.columns)}変数、{d.id.nunique():,}人、20商品。id×number重複0。
- 各人に20商品の両段階の回答あり。割付・税率・属性・選別フラグは参加者内で一貫。
- order/orderbは各人それぞれ1〜20の置換。段階自体の順序は固定。
- Stata値ラベルは空。変数ラベル・観測コード・欠損タグは [audit.json](audit.json) に保存。
- Stata欠損は `.` のみ（`.a`等は観測されず）。文字列の空欄を数値欠損とは別に記録。

## 標本フロー

{md_table(flow)}

配布データではzeroとmissingが全て0、taxcが全て正。最初の3条件による追加除外はない。
税理解テストによる除外は参加者単位。Table 2のup2下限による除外は回答単位であり、20回答未満になる人もいる。
後者の人数・群構成はtheta_estimates.csvに保存。追加需要分析では下限除外を行わず、各人20商品を保つ。

論文§4.1の実験完了者は4,328人。税理解テスト通過者3,066人から、ゼロ回答30人、無税地域10人、
上限後の回答欠損28人を除き2,998人という説明がある。
配布版4,223人との差105人について、全内訳・IDは公開ファイルから復元できない。
したがって拡張標本は「利用可能な4,223人」であり、全割付対象者のITTではない。

## 群別の理解確認通過率

{md_table(selection.reset_index())}

主要標本は処置後の理解確認で選別されている。群間の属性バランスが良くても、無作為割付の維持や未観測属性の一致を保証しない。

## 入札・上限・外れ値

{md_table(caps)}

p1/p2はインセンティブ付き表示価格上限、up1/up2は15ドルに達した回答を仮想回答で置き換えた値。
置換後に15ドル未満になるケースも存在する。原研究再現では修正せず、追加分析ではp1/p2を使い1〜14ドルに制限する。
upの最大値は極端に大きいが、恣意的な削除・上限丸めは行わない。原仕様は対数を使用する。
税込換算は `tau=taxc*taxsize/100`。通貨は米ドル、taxcの単位は百分率。taxsizeは0/1/3倍の群。
ageは変数ラベルにAge Rangeとあるが観測値は年齢。incomeは原論文では千ドル単位で、原コードどおり500で上側を抑えた集計を別名で作る。
所得・税率信念・税計算回答には極端値がある。信念や人口属性を本作品の効果推定に用いない。

## 説明資料の不整合

- 変数説明はup2の適用条件をp2=1と記すが、論文と実データではp2=15でのみ置換。誤植と考えられる。
- passは変数説明では第1段階の税問題、本文では両段階の理解確認通過。分解したフラグはないため、原コードのpassをそのまま使用。
- marital=1は変数説明でsingle、Demographics.doではMarried。解消できないため、基本バランス表ではmarital_code_1と表記し、婚姻率と解釈しない。
- Figure 3の注記には価格軸の記述が原コードと一致しない部分があるため、パネル(a)は表示価格、(c)は支払総額と原コードに従う。

## 利用条件

ZIP内のREADME・変数説明・一覧、著者の掲載ページに、第三者による再配布を明示的に許可するライセンスは確認できなかった。
データ・Stata原コード・論文・画像を公開物に含めない。独自Pythonコードと集計結果、出典、取得スクリプトを提供する。
全ファイルのチェックサムはsource_manifest.json、欠損はmissingness.csv、範囲はnumeric_ranges.csvを参照。
"""
    (root / "reports/data_audit.md").write_text(report)
    return result
