"""Refresh the public rolling sample on the runner. The page itself executes no API calls."""
from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
import argparse
import gzip
import hashlib
import http.client
import json
import time
from urllib.parse import urlsplit

import build
from src import taxonomy
from src.guard import PROPS, require, validate
from src.categories import add_categories

UA = 'CultureTrendsBot/1.0 (https://github.com/mikan2010/culture-trends) Python/3.12'
HOSTS = {'wikimedia.org','ja.wikipedia.org','www.wikidata.org','query.wikidata.org'}


class Wikimedia:
    """One request at a time, across all Wikimedia services."""
    def __init__(self):
        self.ready = 0

    def __call__(self, url, body=None):
        u = urlsplit(url)
        require(u.scheme=='https' and u.netloc in HOSTS and not u.fragment,'API origin')
        path = u.path+('?' + u.query if u.query else '')
        headers = {'User-Agent':UA,'Accept-Encoding':'gzip',
                   'Accept':'application/sparql-results+json' if u.hostname=='query.wikidata.org' else 'application/json'}
        if body is None and u.hostname=='query.wikidata.org' and len(path)>6000:
            body = u.query.encode('ascii')
            path = u.path
        if body is not None:
            headers['Content-Type']='application/x-www-form-urlencoded'
        for trial in range(4):
            time.sleep(max(0,self.ready-time.monotonic()))
            conn = http.client.HTTPSConnection(u.hostname,timeout=75)
            wait = 8*2**trial
            try:
                conn.request('POST' if body is not None else 'GET',path,body,headers)
                res = conn.getresponse()
                raw = res.read(32_000_000)
                if res.status==200:
                    if res.getheader('Content-Encoding')=='gzip':
                        raw = gzip.decompress(raw)
                    data = json.loads(raw)
                    if 'error' not in data:
                        return data
                    if data['error'].get('code') not in ('maxlag','ratelimited'):
                        raise ValueError('API error at '+u.hostname)
                    wait = max(wait,60)
                elif res.status==429 or res.status>=500:
                    retry = res.getheader('Retry-After','')
                    wait = max(wait, int(retry) if retry.isdigit() else 65)
                else:
                    raise ValueError(f'HTTP {res.status} at {u.hostname}')
            except (OSError,http.client.HTTPException,json.JSONDecodeError):
                pass
            finally:
                conn.close()
                self.ready = time.monotonic()+6.5
            self.ready = time.monotonic()+wait
        raise RuntimeError('Retry limit at '+u.hostname)


def fingerprint(t):
    return hashlib.sha256(t.encode()).hexdigest()[:32]


def top_day(day, get):
    item, = get(build.WIKI+day.strftime('%Y/%m/%d'))['items']
    require(date(int(item['year']),int(item['month']),int(item['day']))==day,'API day')
    articles = item['articles']
    require(900<=len(articles)<=1100,'daily coverage')
    rows = sorted(((r['article'].replace('_',' '),r['views']) for r in articles),key=lambda x:-x[1])
    require(len(set(t for t,n in rows))==len(rows) and all(type(v) is int and v>0 for t,v in rows),'daily rows')
    return rows


def append_week(data, seen, get, enrich):
    """Roll forward seven complete days. Retain only a fingerprint and last seen day outside the subject set."""
    first = date.fromisoformat(data['dates'][-1])+timedelta(days=1)
    require(first.weekday()==0,'weekday')
    week = {first+timedelta(days=i):top_day(first+timedelta(days=i),get) for i in range(7)}
    titles = sorted({t for day in week.values() for t,_ in day if not taxonomy.namespace(t)})
    new = [t for t in titles if fingerprint(t) not in seen]
    matched=set()
    units = data['units']
    if new:
        fresh = enrich(new,get,matched=matched,existing=units)
        require(set(fresh)==set(new) and matched.issubset(new),'incomplete classification')
        require(len(new)<50 or len(matched)>=len(new)*0.7,'new article match rate')
        for title,u in fresh.items():
            if u is not None:
                u['props']={k:v for k,v in u['props'].items() if k in PROPS}
                units[title]=u
        add_categories(fresh,units,get)
    print(f'{first}: {len(titles)} articles, {len(new)} new',flush=True)
    for title,u in units.items():
        u['points']=[[i-7,n] for i,n in u['points'] if i>=7]
    half=data['half']
    for seq in [data[key] for key in ('dates','rows','eligible','den','floors','matched')]+[half['total'],*half['sections'].values()]:
        del seq[:7]
    for day,rows in week.items():
        i=len(data['dates'])
        d=day.isoformat()
        data['dates'].append(d)
        data['rows'].append(len(rows))
        data['floors'].append(rows[-1][1])
        total=eligible=linked=upper=0
        group={k:0 for k in taxonomy.NAMES}
        for rank,(t,v) in enumerate(rows,1):
            if taxonomy.namespace(t):
                continue
            ident=fingerprint(t)
            ok=seen[ident][1] if ident in seen else t in matched
            seen[ident]=[d,ok]
            total+=v
            linked+=ok
            eligible+=1
            if rank<=500:
                upper+=v
            if t in units:
                u=units[t]
                u['points'].append([i,v])
                if rank<=500:
                    group[u['k']]+=v
        for key,count in (('eligible',eligible),('den',total),('matched',linked)):
            data[key].append(count)
        half['total'].append(upper)
        for k,n in group.items():
            half['sections'][k].append(n)
    for ident in list(seen):
        if seen[ident][0]<data['dates'][0]:
            del seen[ident]
    data['distinct']=len(seen)
    data['mapped']=sum(x[1] for x in seen.values())
    for t in list(units):
        if not units[t]['points']:
            del units[t]
    for u in units.values():
        u['related']=[link for link in u['related'] if link[0] in units]
        for key in list(u['tags']):
            if key.startswith('関連作の'):
                del u['tags'][key]
    # Propagate only evidence from works still in the observation window.
    for title,u in units.items():
        if u['k'] not in ('book','music'):
            continue
        for related, role in u['related']:
            target=units[related]
            if target['k'] in ('book','music'):
                continue
            for kind in ('ジャンル','題材','形式','用途・関連'):
                for label in u['tags'].get(kind,{}):
                    target['tags'].setdefault('関連作の'+kind,{})[label]='期間内の関連作品から集計'
    validate(data)


def targets(today):
    # Leave at least two complete UTC days for pageview reports and a month for catalogue registration.
    ready=today-timedelta(days=3)
    sunday=ready-timedelta(days=(ready.weekday()+1)%7)
    month=(today.replace(day=1)-timedelta(days=1)).replace(day=1)-timedelta(days=1)
    return sunday,month.strftime('%Y-%m')


def refresh(probe=False):
    from src.enrich import enrich
    from src.monthly import refresh_months
    now=datetime.now(timezone.utc)
    sunday,month=targets(now.date())
    data=build.read_snapshot()
    seen=build.checked_file('seen.json')
    client=Wikimedia()
    end=date.fromisoformat(data['dates'][-1])
    if probe:
        from src.monthly import _Requester, _fetch_ndl_month, _fetch_musicbrainz_month
        requester=_Requester(UA)
        def check_feed(fetch):
            require(fetch(month,requester)['total']>0,'monthly preflight')
        checks={'Wikimedia':lambda:probe_wiki(data,end,client,enrich),
                'NDL':lambda:check_feed(_fetch_ndl_month),
                'MusicBrainz':lambda:check_feed(_fetch_musicbrainz_month)}
        failures=[]
        for name,run in checks.items():
            try:
                run()
                print(name,'preflight passed',flush=True)
            except Exception as exc:
                print(name,'preflight failed',type(exc).__name__,str(exc).split('://')[0][:120],flush=True)
                failures.append(name)
        if failures:
            raise RuntimeError('Live API check failed: '+', '.join(failures))
        return
    return update_windows(data,seen,client,end,sunday,month,enrich,refresh_months,now)


def probe_wiki(data,end,client,enrich):
    rows=top_day(end,client)
    require(len(rows)>=900,'preflight')
    sample=[t for t,v in rows if t in data['units']][:80]
    known=set()
    result=enrich(sample,client,matched=known)
    require(len(sample)>=5 and len(known)>=0.7*len(sample) and any(result.values()),'metadata preflight')
    units={t:u for t,u in result.items() if u}
    add_categories(result,units,client)


def update_windows(data,seen,client,end,sunday,month,enrich,refresh_months,now):
    changed=False
    errors=[]
    # Isolate the feeds. A failed feed retains its previous complete snapshot.
    if sunday>end:
        try:
            new,cache=deepcopy(data),deepcopy(seen)
            for _ in range(min(3,(sunday-end).days//7)):
                append_week(new,cache,client,enrich)
            data,seen,changed=new,cache,True
        except Exception as exc:
            errors.append('weekly: '+str(exc)[:170])
    for source in ('ndl','musicbrainz'):
        if month<=data['months'][source]['months'][-1]['month']:
            continue
        try:
            candidate=deepcopy(data)
            if refresh_months(candidate,month,UA,source=source):
                validate(candidate)
                data,changed=candidate,True
        except Exception as exc:
            errors.append(source+': '+str(exc)[:170])
    for error in errors:
        print('::warning::'+error.replace('%','%25').replace('\n',' ').replace('\r',' '))
    if not changed:
        if errors:
            raise RuntimeError('No complete new data. Last good deployment retained.')
        print('Up to date:',end,month)
        return
    data['asof']=now.isoformat(timespec='seconds')
    validate(data)
    checks={}
    for name,content in [('snapshot.json',data),('seen.json',seen)]:
        payload=build.encode(content)
        checks[name]=hashlib.sha256(payload).hexdigest()
        (build.ROOT/name).write_bytes(payload)
    (build.ROOT/'checksums.json').write_bytes((json.dumps(checks,indent=2,sort_keys=True)+'\n').encode())
    print('Prepared',data['dates'][-1],{k:v['months'][-1]['month'] for k,v in data['months'].items()})


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--probe',action='store_true',help='Exercise the live APIs without writing files')
    refresh(parser.parse_args().probe)
