# データと取得方法

[著者サイト](https://www.dmitrytaubinsky.com/)の “Attention Variation and Welfare” → “Replication Code” が出典。

```bash
python -m tax_salience.pipeline download
```

`data/raw/TRJ-replication-files.zip` を取得・SHA-256検証し、`data/raw/Data packet/Data with appends.dta` に展開する。
ログインなしで取得できることを今回確認。URL変更時は著者サイトで確認する。自動取得が失敗した場合は同じZIPを手動で上記の場所に保存して再実行。
チェックサムが変わった場合は自動的に停止する。新しいファイルを監査せずに設定のハッシュを書き換えない。

取得スクリプトはZIPの全ファイルをローカルに展開するが、`data/raw/`はGit対象外。第三者の原データ・原コード・PDF・画像をGitへ追加しない。
付属のReadme file.rtf、variables legend.rtf、各doファイルは、原仕様を確認したい読者が同じZIPから参照できる。
論文・付録は原著者サイトから別途取得可能。分析の実行には不要。

## 主な変数

| 変数 | 意味と単位 |
| --- | --- |
| id / number | 匿名参加者ID / 商品1〜20。1行=参加者×商品、両段階は横持ち |
| taxsize | 第1段階の割付群0・1・3倍。第2段階は全員無税 |
| taxc | 居住地の税率、百分率。適用税率小数はtaxc×taxsize/100 |
| p1 / p2 | 元の最大表示価格、米ドル、0〜15ドル。p2は追加税なし |
| up1 / up2 | 上限15ドルのp回答を仮想の追加回答で置換した値 |
| pass | 税条件の理解確認。本文では両段階の通過、凡例では第1段階という記述の差あり |
| pass2 | BDMの理解確認通過 |
| zero | いずれかの商品のup回答がゼロか。配布版は全て0 |
| missing | 上限後の回答欠損があるか。配布版は全て0 |
| order / orderb | 各段階で商品の提示順、1〜20 |
| age / gender / education / ethnicity | パネル由来の属性。文字列表記揺れ・空欄あり |
| householdsize / marital / income | 世帯人数・婚姻コード・所得。maritalの凡例と原コードに矛盾。所得は原論文で千ドル |
| attention | 自己分類回答:1=yes,2=maybe/a little,3=no。無税群では構造的欠損 |
| taxbelief / answer | 居住地税率の自己申告 / 8ドルの商品への税額計算回答。外れ値あり |
| soph1 / soph2 / soph3 | 金融知識問題の正解フラグ |

ラベル、全観測コード、欠損、群別数、上限処理は[監査報告](../reports/data_audit.md)。生データは変更しない。

## 権利

無償ダウンロードと再配布許可を区別する。明示的な再配布ライセンスを確認できなかったため、第三者ファイルは同梱しない。
本リポジトリのMITライセンスは原データ・Stata原コード・論文・画像に適用しない。[THIRD_PARTY.md](../THIRD_PARTY.md)を参照。
