function ndlCredit(){
  return E(D.months.ndl.credit)+' '+
    ext('https://ndlsearch.ndl.go.jp/help/api/provider','提供元・利用条件')+'　'+
    ext('https://creativecommons.org/licenses/by/4.0/deed.ja','CC BY 4.0')+' 互換。';
}
function mbCredit(){
  const info=D.months.musicbrainz;
  return ext('https://musicbrainz.org/doc/MusicBrainz_Database',info.credit)+'　'+
    E(info.processing)+' 検索件数とその加工部分は '+ext('https://creativecommons.org/licenses/by-nc-sa/3.0/deed.ja',info.license)+' で共有します。';
}
function riajCredit(){
  return E(D.history.analog.credit)+'　'+E(D.history.analog.processing)+' '+
    ext('https://riaj.or.jp/data/','統計の利用条件');
}
function creditPanel(){
  const blocks=[
    ['日本語版Wikipediaの閲覧数',
      ext('https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/documentation/access-policy.html','Wikimedia Analytics API')+
      ' の上位記事、'+ext('https://www.wikidata.org/wiki/Wikidata:Licensing','Wikidata')+
      ' の構造化データを使用（'+ext('https://creativecommons.org/publicdomain/zero/1.0/deed.ja','CC0')+
      '）。作品や作り手に付けた分類には、記事のカテゴリを手掛かりにした独自の判定も含みます。記事の詳細から各ページと項目を確認できます。'],
    ['図書の月別件数',ndlCredit()+'　'+ext('https://ndlsearch.ndl.go.jp/help/api','NDLサーチAPIの利用案内')],
    ['音楽の月別・年別件数',mbCredit()],
    ['アナログ盤の生産数量',riajCredit()]
  ];
  return '<section id="credits"><h2>データの出典と利用条件</h2>'+
    '<h3 class="space">更新の仕組み</h3><p>毎週水曜の日本時間11時37分にGitHub Actionsで更新を試み、土曜の同時刻に再確認します。閲覧数は日曜までの12週間、図書と音楽の月別件数は前々月までの14か月が対象です。長期統計、出来事の解説は手動で見直します。</p>'+
    '<p>画面は集計済みのデータだけで動作します。外部サイトへ移動するのはリンクを選んだときだけです。'+ext('https://github.com/mikan2010/culture-trends/actions/workflows/release.yml','更新履歴を確認する')+'</p>'+
    blocks.map(([name,text])=>'<h3 class="space">'+name+'</h3><p>'+text+'</p>').join('')+
    '<p class="muted space">個人が制作した非営利の分析です。各データの利用条件は該当する部分に適用されます。掲載時点の集計なので、リンク先を再検索した結果とは異なることがあります。</p></section>';
}
