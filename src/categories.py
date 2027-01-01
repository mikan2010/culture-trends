"""Use public category names transiently. Keep only independently classified labels."""
from collections import defaultdict
import re
from urllib.parse import urlencode

RENAME = {'ミステリ':'ミステリー','SFアニメ及びSF漫画':'SF','サイエンス・フィクション':'SF',
          'ラブコメディ':'ラブコメ','アニメ音楽':'アニメソング','クリスマス音楽':'クリスマスソング',
          'ベース':'ベース・ギター','ポップ・ミュージック':'ポップス',
          'フォーク音楽':'フォーク','フォーク・ミュージック':'フォーク','magic realism':'マジックリアリズム','ポピュラー音楽':'ポップス','随筆':'随筆・エッセイ','シティ・ポップス':'シティポップ',
          'ジャパニーズ・ポップス':'J-POP','歴史アニメ・漫画':'歴史もの','冒険フィクション':'アドベンチャー'}
# Rules only operate on explicit categories or descriptions, not on titles, full text or lyrics.
BOOK_GENRES = {
    '推理小説|推理漫画|ミステリ':'ミステリー', '歴史小説|時代小説|歴史漫画':'歴史もの',
    '青春小説|青春漫画':'青春', '恋愛小説|恋愛漫画':'恋愛', 'ファンタジー':'ファンタジー',
    'ラブコメ':'ラブコメ','ホラー':'ホラー','サスペンス':'サスペンス','コメディ':'コメディ',
    'SF小説|SF漫画|サイエンス・フィクション':'SF','異世界':'異世界','アクション漫画':'アクション',
    'スポーツ漫画|スポーツ小説':'スポーツ','冒険小説|冒険漫画':'アドベンチャー','ギャグ漫画':'ギャグ',
    '学園漫画|学園小説':'学園もの','ノンフィクション':'ノンフィクション','児童文学':'児童文学',
    'ライトノベル':'ライトノベル','ボーイズラブ':'ボーイズラブ','純文学':'純文学','怪奇小説':'怪奇小説','探偵小説':'ミステリー','幻想文学':'幻想文学','エッセイ|随筆':'随筆・エッセイ','詩集':'詩','私小説':'私小説',
}
MUSIC_GENRES = {
    '歌謡曲':'歌謡曲','J-POP|Jポップ':'J-POP','アニメソング':'アニメソング',
    'ロックバンド|ロック・バンド|ロックグループ|ロック歌手|ロックミュージシャン':'ロック',
    'フォークソング|フォークシンガー':'フォーク','ジャズ':'ジャズ','演歌':'演歌',
    'クリスマスソング':'クリスマスソング','民謡':'民謡','合唱曲':'合唱','童謡':'童謡',
    'ヒップホップ':'ヒップホップ','クラシック音楽':'クラシック音楽',
    'バラード':'バラード','ポピュラーソング':'ポップス','卒業ソング':'卒業ソング','追悼の音楽':'追悼音楽','K-POP|Kポップ':'K-POP','レゲエ':'レゲエ','リズム・アンド・ブルース|R&B':'リズム・アンド・ブルース','rock band':'ロック','シティ.?ポップ':'シティポップ','パンク・?ロック':'パンク・ロック',
    'ヘヴィメタル':'ヘヴィメタル','ダンス.?ミュージック':'ダンスミュージック',
}
MUSIC_LINKS = {'アニメ.*(主題歌|オープニング|エンディング|挿入歌)|アニメソング':'アニメ関連',
               'テレビドラマ.*(主題歌|挿入歌)|ドラマの?主題歌|連続テレビ小説主題歌':'ドラマ関連','ラジオ番組の主題歌':'ラジオ関連','THE FIRST TAKE歌唱楽曲':'THE FIRST TAKE','映画.*(主題歌|挿入歌|音楽)':'映画関連',
               'コマーシャルソング|CMソング':'広告・CM','ゲーム.*(主題歌|音楽|曲)|ゲームソング':'ゲーム関連',
               'みんなのうた':'みんなのうた','応援歌':'応援歌','紅白歌合戦歌唱楽曲':'紅白で歌唱'}
BOOK_FORMS={'短編小説':'短編小説','短編集':'短編集','長編小説':'長編小説','連載漫画':'連載漫画',
            '4コマ漫画':'4コマ漫画','ウェブコミック|ウェブ漫画|Webコミック':'ウェブ漫画',
            'オンライン小説|ウェブ小説|Web小説':'ウェブ小説','自伝':'自伝','書簡体':'書簡体','群像劇':'群像劇'}
def add(tags,dim,value,source):
    value=RENAME.get(value,value)
    if value and len(value)<78 and not value.startswith('http') and value not in tags[dim]:
        tags[dim][value]=source

def categorize(u,cats):
    tags=defaultdict(dict)
    k=u['k']
    book=k in ('book','author')
    rules=[('ジャンル',BOOK_GENRES if book else MUSIC_GENRES)]
    if k=='music':rules.append(('用途・関連',MUSIC_LINKS))
    if k=='book':rules.append(('形式',BOOK_FORMS))
    if k in ('artist','band'):
        rules.append(('活動形態',{'シンガーソングライター':'シンガーソングライター','ラッパー':'ラッパー','アイドル':'アイドル','ボーイズグループ':'ボーイズグループ','ダンス.?ボーカル':'ダンスボーカル','ロックバンド':'ロックバンド','デュオ':'デュオ','歌手':'歌手','作曲家':'作曲家','ガールズグループ|girl group':'ガールズグループ','コーラス.{0,1}グループ':'コーラスグループ','rock band':'ロックバンド','歌い手':'歌い手','ダンスグループ':'ダンスグループ','音楽ユニット':'音楽ユニット','ヒップホップグループ':'ヒップホップグループ','ヴィジュアル系':'ヴィジュアル系'}))
    if k=='author':rules.append(('執筆分野',{'漫画家':'漫画家','小説家':'小説家','詩人':'詩人','絵本作家':'絵本作家','俳人':'俳人','随筆家|エッセイスト':'随筆','歌人':'歌人','児童文学':'児童文学'}))
    for s in cats:
        if not s or len(s)>160:continue
        if re.search('受賞|出身|存命|卒業|翻訳|賞候補|家族|の人物|出典|一族|作品一覧',s):continue
        source='日本語版Wikipediaの分類をもとに独自に判定'
        for dim,group in rules:
            for pattern,label in group.items():
                if re.search(pattern,s,re.I):add(tags,dim,label,source)
        if k in ('book','music'):
            if k=='music' and 'P175' not in u['props']:
                m=re.fullmatch(r'(.{1,32})の(?:楽曲|アルバム)',s)
                if m and not re.search('年$|アニメ|ゲーム|関連|映画|主題歌|テレビ|日本$|イギリス$|アメリカ合衆国$|時代|世紀|洋楽|音楽|レコード|受賞',m[1]):
                    add(tags,'関連名義',m[1],source)
            m=re.fullmatch(r'(.{1,22}?)を(題材|テーマ|モチーフ|主題|舞台)とした(?:日本の)?(?:漫画(?:作品)?|小説|楽曲|作品|ライトノベル|音楽作品|児童文学)',s)
            if m:add(tags,'舞台' if m[2]=='舞台' else '題材',m[1],source)
    return dict(tags)


def add_categories(fresh,units,get):
    names = {s.casefold() for t,u in units.items() if u['k'] in ('artist','band')
             for s in [t,re.sub(r' \([^)]+\)$','',t)]}
    titles = [t for t,u in fresh.items() if u]
    for i in range(0,len(titles),24):
        batch=titles[i:i+24]
        args={'action':'query','format':'json','formatversion':2,'titles':'|'.join(batch),
              'prop':'categories','cllimit':500,'clshow':'!hidden','maxlag':5}
        while True:
            obj=get('https://ja.wikipedia.org/w/api.php?'+urlencode(args))
            for page in obj['query']['pages']:
                t=page['title']
                if t not in batch:
                    continue
                u=units[t]
                cats=[entry['title'].split(':',1)[-1] for entry in page.get('categories',[])]
                for dim,labels in categorize(u,cats).items():
                    for label,evidence in labels.items():
                        if dim=='関連名義' and label.casefold() not in names:
                            continue
                        u['tags'].setdefault(dim,{}).setdefault(label,evidence)
            if 'continue' not in obj:
                break
            args.update(obj['continue'])
