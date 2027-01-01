"""Accept only the fields used by the public dashboard. Validate API values before publication."""
import re
from datetime import datetime
from .taxonomy import SUBS, NAMES

DIMS = set('活動形態 歌手・演奏 作画・挿絵 関連作の題材 ジャンル 関連作の用途・関連 作風・潮流 著者 関連作のジャンル 関連作の形式 作詞 楽器・歌唱 題材 舞台 用途・関連 関連名義 形式 作曲 執筆分野'.split())
PROPS = set('P50 P175 P136 P123 P264 P577 P436 P212'.split())
UNSAFE = re.compile(r'[\x00-\x1f\x7f]|://|[A-Za-z]:\\|[\w.+-]+@[\w.-]+\.[a-z]{2,}|^(__proto__|constructor|prototype)$|<script|data:text|javascript:|gh[pousr]_[a-z0-9]{24,}', re.I)


def require(ok, label):
    if not ok:
        raise ValueError('Invalid public field: ' + label)


def text(v):
    require(isinstance(v, str) and 0<len(v)<=280 and not UNSAFE.search(v), 'text')


def valid_count(v):
    return type(v) is int and 0<=v<10**11


def validate(data):
    n=len(data['dates'])
    require(n==84, 'observation period')
    for key in ('eligible','den','matched','rows','floors'):
        require(len(data[key])==n and all(valid_count(i) for i in data[key]), key)
    for rows,eligible,linked in zip(data['rows'],data['eligible'],data['matched']):
        require(900<=rows<=1100 and rows>=eligible>=linked>=0.75*eligible>0, 'coverage')
    require(set(data['half'])=={'total','sections'} and set(data['half']['sections'])==set(NAMES),'breakdown')
    for seq in [data['half']['total'],*data['half']['sections'].values()]:
        require(len(seq)==n and all(valid_count(v) for v in seq),'daily totals')
    datetime.fromisoformat(data['asof'])
    for title,u in data['units'].items():
        text(title)
        require(set(u)==set('k sub q mb props tags related points'.split()),'unit schema')
        require(u['k'] in NAMES and SUBS.get(u['sub'])==u['k'], 'section')
        require(re.fullmatch(r'(?:Q\d+)?',u['q']) and re.fullmatch(r'(?:[0-9a-f-]{36})?',u['mb']), 'identifier')
        require(set(u['props'])<=PROPS and set(u['tags'])<=DIMS and u['points'],'properties')
        for values in u['props'].values():
            require(isinstance(values,list), 'properties list')
            for value in values:
                text(value)
        for tags in u['tags'].values():
            for label,why in tags.items():
                text(label)
                text(why)
                require('「' not in why, 'source excerpts')
        for target,role in u['related']:
            text(role)
            require(target in data['units'],'missing target')
        for day,views in u['points']:
            require(valid_count(day) and day<n and valid_count(views) and views>0,'views')
    fields={'ndl':set('総記 哲学 歴史 社会科学 自然科学 技術 産業 芸術 言語 文学'.split()),
            'musicbrainz':set('アルバム シングル EP その他・未分類'.split())}
    for key,m in data['months'].items():
        require(set(m)=={'months','retrieved_at','credit'}|({'license','processing'} if key=='musicbrainz' else set()),'monthly metadata')
        datetime.fromisoformat(m['retrieved_at'])
        require(len(m['months'])==14,'monthly coverage')
        for r in m['months']:
            require(set(r)=={'month','total','groups'} and set(r['groups'])==fields[key],'monthly fields')
            require(re.fullmatch(r'20\d\d-(0[1-9]|1[012])',r['month']) and
                    valid_count(r['total']) and r['total']>0 and all(valid_count(v) for v in r['groups'].values()),'monthly counts')
