# 公開内容と検証記録

## 公開先

[Yusei406/tax-salience-purchase-decisions](https://github.com/Yusei406/tax-salience-purchase-decisions)

**公開版：2026年12月4日（日本時間）**

分析コード、日英README、集計表、図、説明用ノートブック、検証用テストを掲載している。
元データや第三者の原コード・論文・商品画像は同梱せず、取得手順とチェックサムを提供する。

## 公開前の再確認（2026年12月4日）

- 新しいPython 3.12.16仮想環境にrequirements-lock.txtとプロジェクトをインストール。
- 著者配布ZIPを再取得し、ZIP・DTAのSHA-256を確認。
- 4,223人・84,460行を監査し、全分析と各標本5,000回のブートストラップを再実行。
- 原論文Table 2・4・Appendix A9の全9仕様が掲載桁で一致。
- 保存済み14個のCSV表と再実行結果が絶対・相対許容差1e-12で一致。theta共分散JSONも完全一致。
- pytestは11件すべて通過。verify_outputs.pyによるREADME主要数値、集計間の整合性、Markdown相対リンクの確認も通過。
- ノートブックの6個のコードセルをPythonとして順に実行。Jupyterエンジンによる検証とは区別。
- 原データ、Stata原コード、論文PDF、商品画像、個票・参加者ID列、認証情報、実行環境・キャッシュを公開対象から除外。
- CITATION.cffに公開先URLを追加。研究上の結論と限界は変更していない。

GitHub Actionsと外部第三者レビューは実施していない。前回の検証記録と今回の再確認は[validation.md](validation.md)を参照。

## 利用する

```bash
git clone https://github.com/Yusei406/tax-salience-purchase-decisions.git
cd tax-salience-purchase-decisions
```

続いて[READMEの再現手順](../README.md#再現する)を実行する。
元データは著者サイトから取得し、Git対象外のdata/raw/へ保存する。[データ取得方法](../data/README.md)

## 読む場所

- [README](../README.md): 主要結果・図・限界・実行手順。
- [原論文との照合](replication_check.md): 公表桁での一致と残る再現差。
- [方法](methods.md)と[頑健性](robustness.md): 推定と感度分析の詳細。
- [出典・権利](../THIRD_PARTY.md): 原研究と本作品の範囲。
