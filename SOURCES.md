# データの出典と加工内容

2027年1月2日確認。以下の期間と取得日は公開初版のものです。週別の閲覧数は日曜までの12週間、図書と音楽の月別集計は前々月までの14か月に順次更新します。現在の収録期間は各画面と `snapshot.json` に、差分はGitHubの履歴に記録しています。月次の取得日時はその系列を最後に更新した日時です。各データの条件は、入力ファイルとHTMLに含まれる同一のデータおよび該当する加工部分に適用されます。

## 閲覧数と作品情報

- 初版は2026年10月5日〜12月27日（UTC）。[Wikimedia Analytics API](https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/documentation/access-policy.html) の日本語版Wikipedia、全アクセス方式の上位記事データを日別に取得。提供データは[CC0](https://creativecommons.org/publicdomain/zero/1.0/deed.ja)。各日の照会先を「集計方法と出典」に収録しました。
- [Wikidataの構造化データ](https://www.wikidata.org/wiki/Wikidata:Licensing)はCC0。識別子、著者、演奏者、ジャンル、公表年などを使い、分類と関連付けを行いました。複数の著者などがいる場合は寄与を等分します。
- 日本語版Wikipediaのカテゴリの情報を手掛かりにした分類は、独自の規則で短い特徴名に整理しました。各記事の詳細から元ページとWikidataの項目を参照できます。原文の説明、記事本文、カテゴリ一覧、ジャケット画像、歌詞、音源は収録していません。[Wikimedia利用規約](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use/ja)
- 「この期間に起きたこと」には、公表日や公開日の事実を独自の短文で記し、発表元や報道へのリンクを付けています。候補の検出後に照合した参考情報です。

## 図書

NDLサーチAPIを利用しています。出典は国立国会図書館「[国立国会図書館全国書誌情報](https://ndlsearch.ndl.go.jp/help/api/provider)」（iss-ndl-opac-national、2027年1月1日取得）。同館作成の書誌データの利用条件は[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.ja)と互換性があります。

本サイトの作成者が完成済みの全国書誌から図書を抽出し、2025年10月〜2026年11月の出版年月と日本十進分類法の大分類ごとに件数を集計・作図しました。無分類や複数分類の場合があります。[APIの利用条件](https://ndlsearch.ndl.go.jp/help/api)と[書誌データの利用案内](https://www.ndl.go.jp/data/data_service/quickguide)を参照してください。

## 音楽のリリース登録

[MusicBrainz / MetaBrainz Foundation](https://musicbrainz.org/doc/MusicBrainz_Database) の[リリース検索](https://musicbrainz.org/doc/MusicBrainz_API/Search)を2027年1月1日に利用しました。発売国に日本を含む登録を指定し、本サイトの作成者が月別・年別の検索件数、種別残差、差分を集計・作図しました。月別は2025年10月〜2026年11月、年別は1926年〜2026年のうち31年分の標本です。

基本データはCC0で、派生統計と検索インデックスは別の[データライセンス](https://musicbrainz.org/doc/About/Data_License)です。本サイトでは、検索件数を使った数値とその加工部分（`months.musicbrainz` と `history.mb_history`）を[CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/deed.ja)の条件で共有します。再利用では帰属表示、非営利、改変した場合の同一条件での共有を守ってください。

## アナログ盤の生産数量

出典：日本レコード協会

[アナログディスクの年別統計](https://riaj.or.jp/data/annual/trends/anlg/)から、本サイトの作成者が1929〜2025年の邦盤・洋盤の合計数量を千枚単位で抽出し、変化量を計算して作図しました。1943〜1945年は不明です。[統計の利用条件](https://riaj.or.jp/data/)

## 利用範囲

各提供元の規約と法令が適用されます。個人が非営利で行う集計データの分析であり、公式サービスとの提携や推奨を示すものではありません。自作コードに追加のオープンソースライセンスは設定していません。
