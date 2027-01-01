"""Deterministic first-match classification. No work titles or people in the rules."""
import re
NAMES={'book':'書籍・漫画の作品','music':'楽曲・アルバム','author':'著者・漫画家','band':'音楽グループ','artist':'歌手・音楽家'}
SUBS={'小説・その他の本':'book','漫画':'book','楽曲・シングル':'music','アルバム・EP':'music',
      '作家・詩人など':'author','漫画家':'author','バンド':'band','アイドル等のグループ':'band','その他の音楽グループ':'band','歌手・音楽家':'artist'}
def namespace(t):
    return t=='メインページ' or bool(re.match(r'^(?:特別|カテゴリ|ファイル|ノート|利用者|利用者‐会話|Wikipedia|File|Category|User|User talk|Help|Portal|Template|Special|Module|MediaWiki|プロジェクト|ヘルプ|モジュール|ポータル|Media):',t,re.I))
def classify(title,descr='',types='',occupations=''):
    d=descr or ''
    ty=set((types or '').split(','))
    oc=set((occupations or '').split(','))
    if namespace(title) or 'Q4167410' in ty or '曖昧さ回避' in d:return ''
    def match(p):return re.search(p,d,re.I)
    if 'Q5' in ty:
        # Use the first occupational description. A film actor who has sung is not a music entry.
        first=re.split(r'[、,・/（(＆と]',re.sub(r'^.{0,9}?の(?=[^の]+$)','',d))[0]
        if re.search(r'漫画家|マンガ家|漫画原作|manga artist|cartoonist',first,re.I):return '漫画家'
        if not re.search(r'放送作家|構成作家|映像作家|劇作家|作詞家|陶芸|作曲家|写真作家|映像制作者',first) and re.search(r'小説家|詩人|歌人|俳人|児童文学者|絵本作家|作家|随筆家|エッセイスト|著述家|novelist|author|writer|poet',first,re.I):
            return '作家・詩人など'
        if not re.search('声優|俳優|女優|タレント|格闘家|野球|グラビア|モデル',first) and re.search(r'歌手|シンガー|歌謡歌手|ボーカリスト|ヴォーカリスト|ラッパー|音楽家|作詞家|作曲家|演奏家|ピアニスト|ギタリスト|ベーシスト|ミュージシャン|ドラマー|音楽プロデューサー|バイオリニスト|ヴァイオリニスト|指揮者|\b(?:rapper|singer|songwriter|musician|pianist|composer|guitarist|drummer)\b',first,re.I):
            return '歌手・音楽家'
        if not d:
            if 'Q6625963' in oc:return '作家・詩人など'
            if 'Q177220' in oc and len(oc)==1:return '歌手・音楽家'
        return ''
    if 'Q21198342' in ty or re.search(r' \(漫画\)$',title):return '漫画'
    if ty & {'Q11424','Q5398426','Q14946528','Q7889','Q15416','Q4167836','Q4830453'}:return ''
    if ty & {'Q7725634','Q8261','Q571','Q104213567','Q1667921','Q49084','Q277759'}:return '小説・その他の本'
    if ty & {'Q482994','Q208569','Q169930','Q24951125'}:return 'アルバム・EP'
    if ty & {'Q134556','Q105543609','Q7302866'} or ('Q7366' in ty and (not d or match(r'曲|シングル|song'))):return '楽曲・シングル'
    if match(r'テレビ小説|映画|ドラマ|アニメ映画|番組|出版社|登場人物|漫画雑誌|雑誌|コンピュータゲーム|一覧|テレビ局|レーベル|音楽祭|イベント|コンテスト|ファンクラブ|登場する|音楽事務所|音楽会社|テレビアニメ|ラジオ局|事務所|楽曲の一覧'):return ''
    if match(r'連載漫画|漫画作品|(?:の|による|連載|少年|少女|青年|女性|男性|短編|長編)漫画(?:$|[（( 、,・])|manga series'):return '漫画'
    if match(r'小説(?!家|賞|誌|の登場)|ライトノベル|短編集|詩集|エッセイ集|絵本(?:$|[（( 、,])|(?:の|による)(?:著作|書籍|著書|単行本)(?:$|[（( 、,])|\bnovel\b') or re.search(r' \((小説|書籍)\)$',title):return '小説・その他の本'
    if match(r'の(?:.{0,8}枚目の)?(?:楽曲|シングル|曲)(?:$|[ （(、,・])|single by |song by ') or re.search(r'\(.+の曲\)$',title):return '楽曲・シングル'
    if match(r'の(?:.{0,8}枚目の)?(?:アルバム|ミニアルバム|スタジオ・アルバム|EP)(?:$|[ （(、,・])|album by '):return 'アルバム・EP'
    if match(r'バンド(?:$|[ （(、,・])|\bband\b') or 'Q5741069' in ty:return 'バンド'
    if match(r'(?:アイドル|ボーイズ|ガールズ)(?:グループ|ユニット|デュオ)|girl group|boy band') or ty & {'Q641066','Q216337','Q11446438','Q11578153'}:return 'アイドル等のグループ'
    if 'Q215380' in ty or match(r'(?:音楽|ボーカル|ヴォーカル|歌謡|コーラス|ヒップホップ|ラップ|ダンスボーカル|R&B|ロック|フォーク)(?:・)?(?:グループ|ユニット|デュオ)|楽団|交響楽団|musical group|music duo'):return 'その他の音楽グループ'
    return ''
