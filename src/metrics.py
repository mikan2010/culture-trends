"""Daily shares, robust change candidates and weekly turning points."""
from collections import Counter
from statistics import median
import math


def rnd(x):return round(x,6) if x is not None else None
def anomaly(floors):
    center=median(floors);mad=median(abs(x-center) for x in floors)
    cut=max(1.5*center,center+5*1.4826*mad)
    return cut,{i for i,x in enumerate(floors) if x>cut}
def paired(i,bad):
    a=[n for n in range(i-7,i) if n not in bad and n+7 not in bad]
    return a,[n+7 for n in a]
def curve(values):
    """Slope reversals and changes of curvature for equally spaced weekly samples."""
    delta=[b-a for a,b in zip(values,values[1:])]
    accel=[b-a for a,b in zip(delta,delta[1:])]
    gate=max(.005,median(map(abs,delta))*.45)
    result=[]
    for i in range(1,len(values)-1):
        l,r=delta[i-1:i+1]
        kind=''
        if l*r<0 and min(abs(l),abs(r))>=gate:kind='山' if l>0 else '谷'
        flex=False
        if i>=2 and accel[i-2]*accel[i-1]<0 and min(abs(accel[i-2]),abs(accel[i-1]))>=gate:
            flex=True
        result.append(dict(i=i,turn=kind,flex=flex,left=rnd(l),right=rnd(r),acc=rnd(r-l),prior=rnd(accel[i-2]) if i>=2 else None))
    return result
def attribute(diff,units):
    totals={}
    for category,fields in [('作者・歌手',('P50','P175')),('ジャンル',('P136',)),('出版社・レーベル',('P123','P264'))]:
        bucket=Counter(); counts=Counter()
        for title,value in diff:
            p=units[title]['props']
            labels=sorted({label for field in fields for label in p.get(field,[])})
            if not labels:labels=['情報なし']
            for name in labels:
                bucket[name]+=value/len(labels)
                counts[name]+=1
        assert math.isclose(sum(bucket.values()),sum(x for _,x in diff),abs_tol=1e-8)
        totals[category]=[[k,rnd(v),counts[k]] for k,v in sorted(bucket.items(),key=lambda r:(-abs(r[1]),r[0])) if k!='情報なし'][:5]
        if '情報なし' in bucket:totals[category].append(['情報なし',rnd(bucket['情報なし']),counts['情報なし']])
    return totals

def make(txdata,den,bad,units=None):
    n=len(den)
    def pct(days):
        total=sum(den[i] for i in days)
        v=Counter()
        for i in days:v.update(txdata[i])
        return {t:100*x/total for t,x in v.items()}
    def compare(i,omit,detail=True):
        left,right=paired(i,omit)
        if not left:return None
        a=pct(left);b=pct(right)
        x=sum(a.values()); y=sum(b.values())
        result={'i':i,'before':rnd(x),'after':rnd(y),'diff':rnd(y-x),'days':len(left)}
        if not detail:return result
        # Each term is its exact contribution to the shift in the top-list share.
        diff=sorted([(t,b.get(t,0)-a.get(t,0)) for t in sorted(a.keys()|b.keys())],key=lambda z:(-z[1],z[0]))
        assert math.isclose(sum(z for t,z in diff),y-x,abs_tol=1e-8)
        result['up']=[[t,rnd(v)] for t,v in diff if v>0][:5]
        result['down']=[[t,rnd(v)] for t,v in reversed(diff) if v<0][:5]
        if units:result['attribution']=attribute(diff,units)
        result['more']=sum(v>0 for t,v in diff);result['less']=sum(v<0 for t,v in diff)
        result['both']=len(a.keys()&b.keys());result['new']=len(b.keys()-a.keys()); result['gone']=len(a.keys()-b.keys())
        result['level']=[sum(sum(txdata[j].values()) for j in k) for k in (left,right)]
        result['n']=[sum(den[j] for j in k) for k in (left,right)]
        result['daily']=sorted([[j,rnd(100*(sum(txdata[j].values())/den[j]-sum(txdata[j-7].values())/den[j-7]))] for j in right],key=lambda z:-abs(z[1]))
        return result
    weeks=[range(i,i+7) for i in range(0,n,7)]
    vals=[sum(pct(w).values()) for w in weeks]
    arr=[dict(i=0,after=rnd(vals[0]),days=7)]
    for i in range(7,n,7):
        raw=compare(i,set()); raw['check']=compare(i,bad) if raw and any(j in bad for j in range(i-7,i+7)) else None
        arr.append(raw)
    def changes(skip):
        chosen=[]
        pool=[x for i in range(7,n-6) if (x:=compare(i,skip,False)) and x['days']>=4]
        if not pool:return [],None
        median_diff=median(abs(r['diff']) for r in pool)
        mad=median(abs(abs(r['diff'])-median_diff) for r in pool)
        limit=max(.025,median_diff+2*1.4826*mad)
        for x in sorted(pool,key=lambda r:-abs(r['diff'])):
            k=x['i']
            if abs(x['diff'])<limit:break
            if any(abs(k-e['i'])<7 for e in chosen):continue
            v=compare(k,skip);v['raw']=compare(k,set(),False)
            v['caution']=any(j in bad for j in range(k-7,k+7))
            v['check']=compare(k,bad) if v['caution'] and not skip else None
            if k+14<=n:
                sample=[j for j in range(k,k+7) if all(u not in skip for u in (j-7,j,j+7))]
                if len(sample)>=4:
                    a,b,c=[sum(pct([j+off for j in sample]).values()) for off in (-7,0,7)]
                    v['follow']=rnd(c);v['followDays']=len(sample)
                    v['kept']=bool((c-a)*(b-a)>0 and abs(c-a)>=abs(b-a)*.5)
            chosen.append(v)
        return chosen[:6],rnd(limit)
    raw,cut=changes(set()); robust,cut2=changes(bad)
    return dict(weeks=arr,curve=curve(vals),events=raw,cut=cut,safe=robust,cutSafe=cut2,
                daily=[rnd(100*sum(x.values())/y) for x,y in zip(txdata,den)],
                breadth=[len(pct(w)) for w in weeks],
                subTotal=[sum(sum(txdata[j].values()) for j in w) for w in weeks])
