"""Build a self-contained GitHub Pages release from the reviewed snapshot, offline."""
from __future__ import annotations

import argparse
import base64
import calendar
from collections import Counter
from datetime import date, timedelta
import hashlib
import json
from pathlib import Path
from urllib.parse import urlencode

from src import metrics, taxonomy
from src.cover import artwork

ROOT = Path(__file__).resolve().parent
STATIC_SERIES = "6510f2efb25db085a342a47a0992adcce82ff3f4358273b7cd44746781c393e7"
PLACES = {'STYLE':'style.css', 'CREDITS':'credits.js', 'PANELS':'panels.js', 'TASTE':'taste.js'}
WIKI = 'https://wikimedia.org/api/rest_v1/metrics/pageviews/top/ja.wikipedia.org/all-access/'
EVENTS = [
    ('2026-10-23', ['author','book'], '村上龍さんの訃報が報じられました。',
     'TBS NEWS DIG', 'https://newsdig.tbs.co.jp/articles/-/3034885?display=1'),
    ('2026-10-27', ['author'], '日本漫画家協会がちばてつやさんの逝去を公表しました。',
     '日本漫画家協会', 'https://nihonmangakakyokai.or.jp/archives/news/20261027'),
    ('2026-11-18', ['music','artist'], '太田裕美さんの訃報が報じられました。',
     'TBS NEWS DIG', 'https://newsdig.tbs.co.jp/articles/-/3096051?display=1'),
    ('2026-12-11', ['book'], '『劇場版 薬屋のひとりごと 亡妃の秘宝』の公開日です。',
     '作品公式サイト', 'https://kusuriyanohitorigoto.jp/news/2520/'),
]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def encode(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':')).encode()


def checked_file(filename):
    raw = (ROOT/filename).read_bytes()
    checksums = json.loads((ROOT/'checksums.json').read_bytes())
    require(hashlib.sha256(raw).hexdigest() == checksums[filename], 'Snapshot checksum mismatch')
    return json.loads(raw)


def read_snapshot():
    data = checked_file('snapshot.json')
    from src.guard import validate
    validate(data)
    require(set(data) == set('dates units half asof mapped distinct den rows eligible matched floors months history'.split()),
            'Unexpected snapshot schema')
    require(set(data['history']) == {'analog','mb_history'}
            and set(data['months']) == {'musicbrainz','ndl'},'Unexpected series')
    require(hashlib.sha256(encode(data['history'])).hexdigest()==STATIC_SERIES,
            'Manually reviewed historical series changed')
    return data


def compute_shares(data):
    dates = data['dates']
    n = len(dates)
    first = date.fromisoformat(dates[0])
    require(n >= 42 and n%7 == 0 and first.weekday() == 0, 'Whole weeks required')
    require(dates == [(first + timedelta(days=i)).isoformat() for i in range(n)], 'Nonconsecutive days')
    den = data['den']
    half = data.pop('half')
    require(len(den) == n and all(0 < half['total'][i] <= den[i] for i in range(n)), 'Bad denominator')
    threshold, bad = metrics.anomaly(data['floors'])
    data.update(cut=metrics.rnd(threshold), bad=sorted(bad), groups={})
    units = data['units']
    by = {k:[Counter() for _ in dates] for k in taxonomy.NAMES}
    for title, u in units.items():
        require(set(u) == set('k sub q mb props tags related points'.split()), 'Invalid item schema')
        require(taxonomy.SUBS[u['sub']] == u['k'], 'Classification mismatch')
        require(all(other in units for other, role in u['related']), 'Missing related item')
        u['values'] = [0]*(n//7)
        u['freq'] = [0]*(n//7)
        prev = -1
        for i, count in u['points']:
            require(prev < i < n and count > 0, 'Bad observation')
            prev = i
            by[u['k']][i][title] = count
            u['values'][i//7] += count
            u['freq'][i//7] += 1

    for k, name in taxonomy.NAMES.items():
        g = metrics.make(by[k], den, bad, units if k in ('book','music') else None)
        g.update(name=name, count=sum(u['k']==k for u in units.values()))
        section = half['sections'][k]
        def share(ids):
            return 100 * sum(section[i] for i in ids) / sum(half['total'][i] for i in ids)
        for key in ('weeks','events','safe'):
            for event in g[key]:
                if event['i'] == 0:
                    continue
                before, after = metrics.paired(event['i'], bad if key=='safe' else set())
                event['top500diff'] = metrics.rnd(share(after)-share(before))
        for w, total in enumerate(g['subTotal']):
            require(total == sum(u['values'][w] for u in units.values() if u['k']==k), 'Weekly total mismatch')
        data['groups'][k] = g
    data['context'] = [dict(date=d,groups=groups,text=note,source=source,url=url)
                       for d,groups,note,source,url in EVENTS if dates[0]<=d<=dates[-1]]
    data['sources'] = [dict(date=d,url=WIKI+d.replace('-','/')) for d in dates]


def release_url(start, end):
    params = {'query':f'country:JP AND date:[{start} TO {end}]','fmt':'json','limit':1}
    # Reproduce the exact annual search used for the 2010 sample.
    if start == 2010:
        params.update(query='country:JP AND (date:2010 OR date:[2010-01-01 TO 2010-12-31])', limit=2)
    return 'https://musicbrainz.org/ws/2/release/?' + urlencode(params)


def bibliography_url(m):
    expr = f'dpid="iss-ndl-opac-national" AND mediatype="books" AND from="{m}" AND until="{m}"'
    params = {'operation':'searchRetrieve','version':'1.2','query':expr,'maximumRecords':1}
    return 'https://ndlsearch.ndl.go.jp/api/sru?' + urlencode(params)


def prepare_series(data):
    for k,m in data['months'].items():
        rows = m['months']
        m['note'] = ('完成済み全国書誌（iss-ndl-opac-national）のうち、出版年月で抽出した図書の書誌件数。'
                     '日本十進分類法の先頭1桁で分類しました。' if k=='ndl' else
                     'MusicBrainzの発売国コードJPと発売日の月初〜月末を指定し、リリースの登録件数を集計。'
                     'その他・未分類は総数からアルバム、シングル、EPを除いた残りです。')
        m['urls'] = []
        prev = None
        for row in rows:
            month = row['month']
            y, i = map(int, month.split('-'))
            require(prev is None or y*12+i == prev+1, 'Missing month')
            prev = y*12+i
            if k == 'musicbrainz':
                require(sum(row['groups'].values()) == row['total'], 'Unbalanced release counts')
                m['urls'].append(release_url(month+'-01',month+'-'+str(calendar.monthrange(y,i)[1])))
            else:
                require(len(row['groups'])==10, 'Missing classification')
                m['urls'].append(bibliography_url(month))
    for k,h in data['history'].items():
        years = [r['year'] for r in h['years']]
        require(years == list(range(years[0],years[-1]+1)), 'Missing year')
        h['urls'] = (['https://riaj.or.jp/data/annual/trends/anlg/'] if k=='analog' else
                     [release_url(y,f'{y}-12-31') if r['total'] is not None else None
                      for y,r in zip(years,h['years'])])
def render():
    data = read_snapshot()
    compute_shares(data)
    prepare_series(data)
    src = ROOT / 'src'
    html = (src/'dashboard.html').read_text(encoding='utf-8').replace('<!--ART-->',artwork())
    for key, filename in PLACES.items():
        marker = '/*'+key+'*/'
        require(html.count(marker)==1, 'Template slot missing')
        html = html.replace(marker,(src/filename).read_text(encoding='utf-8'))
    marker = '/*DATA*/null'
    require(html.count(marker)==1, 'Data slot missing')
    payload = json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':'))
    html = html.replace(marker, payload.replace('<',r'\u003c'))
    script = html.split('<script>',1)[1].split('</script>',1)[0].encode('utf-8')
    digest = base64.b64encode(hashlib.sha256(script).digest()).decode('ascii')
    return html.replace('SCRIPT_HASH',digest).encode('utf-8')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--check',action='store_true',help='Recompute and compare with the committed page')
    args = ap.parse_args()
    page = render()
    path = ROOT/'docs/index.html'
    if args.check:
        require(path.read_bytes()==page,'Rebuild docs/index.html')
    else:
        path.parent.mkdir(exist_ok=True)
        (path.parent/'.nojekyll').touch()
        path.write_bytes(page)
    print('OK: docs/index.html',len(page),'bytes')
