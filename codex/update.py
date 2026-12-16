"""2026-12-16 KST independent check. Python 3.10+, standard library.
python -B update.py                 # prices from fixed public URLs, pinned estimates
python -B update.py --estimates     # read the newest FnGuide / Yahoo tables; no trading
python -B update.py --check         # prior/current results, including live retrieval of the fixed minute
python -B update.py --kind          # verify all 34 transaction amounts against the KRX originals
python -B update.py --flows         # Naver foreign / institutional net quantities
No files are written. Dates of the inputs and sources are listed in update.md.
"""
import datetime as dt
import html
import json
import math
import re
import statistics as st
import sys
import time
import urllib.request as req
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

MAIN = ('005930','000660','NVDA')
# December 15 release of scripts/inputs.json, with the reference lines of codex/zones.py.
# The last number is the display resolution used in that release.
WATCH = {
 '033780':('low20',163300,167300,100),'271560':('ma60',111200,114700,100),
 '068270':('ma60',196100,203000,100),'207940':('ma60',1350000,1406000,1000),
 '055550':('lowY',74300,77700,100),'XLP':('ma60',87.2,88.5,.1),
 'XLV':('ma120',170.7,173.8,.1),'RSP':('low20',205.4,208.4,.1),
 'TSM':('lowY',303.9,319.5,.1),'AVGO':('ma20',317.7,335.9,.1),
 'MU':('low1125',517,579,1),'META':('ma200',614,641,1),'AMZN':('low1125',232,240,1)}
AVOID=('064350','267260','042700','402340','CRWV','ORCL','NVDL')
SYMS=MAIN+tuple(WATCH)+AVOID+('^SOX','^GSPC')
SPOT='0940'
# Spot, day low/high from 09:00, sum of per-minute volume through the stated bar.
PIN={
 "207940": [1367000,1366000,1420000,8166],
 "271560": [114800,114300,116700,7754],
 "005930": [169600,166700,169700,3070092],
 "000660": [1132500,1101000,1133000,479425],
 "033780": [162100,161500,163800,33321],
 "068270": [208000,206000,212000,89515],
 "055550": [78300,77100,79600,283890]
}
FY={'005930':(72878.32,79044.22,107836.08),'000660':(536534.16,587443.24,563196.39)}
OLD={**FY,'000660':(536534.16,587443.24,562585.20)}
YAHOO=(9.65,16.62)       # FY27 and FY28, January year-end, normalized
MS=(16.3,20.7)           # Same source + periods as previous: FY28 and FY29
BPS=(60632,63997,71907,86052,92903)
REPORTS=('2025-11-14','2026-03-10','2026-05-15','2026-08-14','2026-11-16')

def web(url):
    for trial in range(3):
        try:
            with req.urlopen(req.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=10) as r:
                return r.read().decode('utf-8','replace')
        except Exception:
            if trial==2: raise
            time.sleep(trial+1)
def daily_url(t):
    s=t+'.KS' if t.isdigit() else t.replace('^','%5E')
    return f'https://query1.finance.yahoo.com/v8/finance/chart/{s}?period1=1764547200&period2=1797379199&interval=1d'
def min_url(t):
    return (f'https://api.stock.naver.com/chart/domestic/item/{t}/minute?'
            f'startDateTime=202612160900&endDateTime=20261216{SPOT}&timeframe=minute')
def daily(t):
    src=daily_url(t)
    if t=='NVDA':src=src.replace('1764547200','1735689600')
    raw=json.loads(web(src))['chart']['result'][0]
    q=raw['indicators']['quote'][0]
    a=[]
    for i,ts in enumerate(raw['timestamp']):
        day=dt.datetime.fromtimestamp(ts,dt.timezone.utc).date().isoformat()
        o,h,l,c,v=[q[k][i] for k in ('open','high','low','close','volume')]
        if day>'2026-12-15' or None in (o,h,l,c,v): continue
        a.append([day,round(o,4),round(h,4),round(l,4),round(c,4),int(v)])
    assert len(a)>201 and a[-1][0]=='2026-12-15' and a[-2][0]=='2026-12-14',t
    assert len(a)==len({r[0] for r in a}) and all(0<r[3]<=r[4]<=r[2] for r in a),t
    return a
def minute(t):
    p,l,h,v=PIN[t]
    saved=dict(time=SPOT,spot=p,low=l,high=h,volume=v)
    if '--check' not in sys.argv:return saved
    bars=json.loads(web(min_url(t)))
    valid=[b for b in bars if b['localDateTime'][:12]<='20261216'+SPOT]
    x=valid[-1]
    observed=dict(time=x['localDateTime'][8:12],spot=x['currentPrice'],low=min(b['lowPrice'] for b in valid),
                high=max(b['highPrice'] for b in valid),volume=sum(b['accumulatedTradingVolume'] for b in valid))
    assert observed==saved,(t,observed,saved)
    return saved
def estimates(t):
    if t.isdigit():
        data=web('https://wcomp.fnguide.com/CompanyInfo/Consensus?cmp_cd='+t)
        def get(k):
            return json.JSONDecoder().raw_decode(re.split(r'\b'+k+r'\s*:\s*',data,1)[1])[0]
        table=get('perforTrend')
        return {'asof':get('cnsTrend')['header'][0]['NM'],
                'years':[b['YYMM'] for b in table['header'][-3:]],
                **{a['NAME']:[a[y['CD']] for y in table['header'][-3:]] for a in table['data']
                   if a['NAME'] in ('영업이익','EPS','BPS')}}
    raw=web('https://finance.yahoo.com/quote/'+t+'/analysis/')
    raw=re.sub(r'(?si)<(script|style).*?</\1>',' ',raw)
    clean=' '.join(html.unescape(re.sub('<[^>]+>',' ',raw)).split())
    return {label:clean[clean.index(label):clean.index(label)+315]
            for label in ['Revenue Estimate','Earnings Estimate','EPS Trend']}
def rnd(x,step):
    return round(math.floor(x/step+.5)*step,4)
def rsi(c,n=14):
    dif=[b-a for a,b in zip(c,c[1:])]
    up=st.mean(max(v,0) for v in dif[:n])
    dn=st.mean(max(-v,0) for v in dif[:n])
    for v in dif[n:]:
        up=(up*(n-1)+max(v,0))/n
        dn=(dn*(n-1)+max(-v,0))/n
    return 100*up/(up+dn) if up+dn else 50
def chart(t,bars):
    # Keep all RSI initialisations identical to the December 1, 2025 start for all three.
    D,O,H,L,C,V=zip(*(b for b in bars if b[0]>='2025-12-01'))
    tr=[max(H[i],C[i-1])-min(L[i],C[i-1]) for i in range(1,len(C))]
    p=C[-1]; atr=st.mean(tr[-14:])
    ma={f'ma{n}':st.mean(C[-n:]) for n in [20,60,120,200]}
    out=dict(close=p,prev=C[-2],change=100*(p/C[-2]-1),five=100*(p/C[-6]-1),**ma,
             atr=atr,atr_pct=100*atr/p,low20=min(L[-20:]),low1125=L[D.index('2026-11-25')],
             lowY=min(l for d,l in zip(D,L) if d>='2026-01-01'))
    if t in MAIN:
        low,date=min((l,d) for l,d in zip(L,D) if d.startswith('2026-11'))
        out.update(nov=[date,low],vs_low=100*(p/low-1),rsi=rsi(C),rsi_prev=rsi(C[:-1]),
                   gap=[100*(p/m-1) for m in ma.values()],vol=V[-1],v20=st.mean(V[-20:]),
                   vratio=V[-1]/st.mean(V[-20:]),prev20ratio=V[-1]/st.mean(V[-21:-1]),
                   last=bars[-1])
        w=dict(zip(MAIN,(10000,50000,5)))[t]
        bins=defaultdict(float)
        for d,c,v in zip(D,C,V):
            if d>='2026-01-01':bins[math.floor(c/w)*w]+=v
        out['volume_pct']={k:round(100*v/sum(bins.values()),3) for k,v in sorted(bins.items())}
    return out
def s_floor(bars):
    first='2025-12-16' if bars[-1][0]=='2026-12-15' else '2025-12-15'
    ratio,day=min((c/BPS[sum(d>f for f in REPORTS)-1],d) for d,_,_,_,c,_ in bars if d>=first)
    return ratio*BPS[-1],day
def fair(pair,k=.7,r=.12):
    if len(pair)==3:
        terminal=pair[2]+k*sum(pair[:2])
    else:
        terminal=st.mean(pair)*k/r
    return terminal/(1+r)**2
def band(t,bars,stats,old=False,nv=None):
    a=stats['atr']
    if t=='005930':
        hi,day=s_floor(bars)
        return [rnd(hi-.75*a,1000),rnd(hi,1000)]
    if t=='000660':
        return [rnd(stats['low20'],10000),rnd(fair((OLD if old else FY)[t]),10000)]
    if t=='NVDA':
        center=fair(nv or (MS if old else (YAHOO[1],MS[1])))
        return [rnd(center-a/2,1),rnd(center+a/2,1)]
    key,lo,hi,step=WATCH[t]
    return [rnd(stats[key]-a/2,step),rnd(stats[key]+a/2,step)]

# KIND daily settlement disclosures. Publication id, document id, purchased
# shares, amount in KRW thousands and cumulative shares as printed by KRX.
BUYBACK = [
    ('000898','20261029002074',250000,381622466,250000),
    ('001433','20261030002614',250000,352784376,500000),
    ('000898','20261102001948',250000,365240436,750000),
    ('000715','20261103001570',250000,350236194,1000000),
    ('000746','20261104001622',250000,340485848,1250000),
    ('000989','20261105002148',250000,321149885,1500000),
    ('001028','20261106001935',300000,347474369,1800000),
    ('000842','20261109001621',350000,408015403,2150000),
    ('000860','20261110001874',350000,423875524,2500000),
    ('000912','20261111001751',350000,437734539,2850000),
    ('001194','20261112002302',350000,448384323,3200000),
    ('002080','20261113004471',350000,439027215,3550000),
    ('002616','20261116006172',350000,403798810,3900000),
    ('000655','20261117001414',350000,391669856,4250000),
    ('000628','20261118001525',350000,399833120,4600000),
    ('000785','20261119001814',350000,401920741,4950000),
    ('000979','20261120002231',350000,387898804,5300000),
    ('000757','20261123001787',350000,375708841,5650000),
    ('001005','20261124002073',350000,413216127,6000000),
    ('000794','20261125002062',350000,370261208,6350000),
    ('000977','20261126002218',350000,374625926,6700000),
    ('001161','20261127002433',350000,377599857,7050000),
    ('001286','20261130002650',700000,837364925,7750000),
    ('000903','20261201002091',700000,903896525,8450000),
    ('000714','20261202001889',700000,912932432,9150000),
    ('000828','20261203002080',700000,937754607,9850000),
    ('000877','20261204002045',700000,936721327,10550000),
    ('000932','20261207002127',700000,866955380,11250000),
    ('000764','20261208001989',700000,869195645,11950000),
    ('000784','20261209002370',700000,868945782,12650000),
    ('001030','20261210002554',700000,894444399,13350000),
    ('001396','20261211002925',700000,825742181,14050000),
    ('001245','20261214003211',750000,905772269,14800000),
    ('001821','20261215003148',750000,853185448,15550000),
]
def disclosure(id_,doc):
    return f'https://kind.krx.co.kr/external/{doc[:4]}/{doc[4:6]}/{doc[6:8]}/{id_}/{doc}/99414.htm'
def check_kind(row):
    id_,doc,q,amount,total=row
    link=disclosure(id_,doc)
    with req.urlopen(req.Request(link,headers={'User-Agent':'Mozilla/5.0'}),timeout=10) as r:
        body=r.read()
    try: body=body.decode('utf-8')
    except UnicodeDecodeError: body=body.decode('cp949','ignore')
    s=' '.join(html.unescape(re.sub('<[^>]+>',' ',body)).split())
    m=re.search(r'매수\s*SK하이닉스 A000660 직접 [\d,]+ ([\d,]+) ([\d,]+) ([\d,]+)',s)
    assert m and [int(x.replace(',','')) for x in m.groups()]==[q,amount,total],link
    return True
def buyback():
    n=paid=0
    for id_,doc,q,cash,cum in BUYBACK:
        n+=q; paid+=cash*1000
        assert n==cum
    budget=20007720000000
    return dict(days=len(BUYBACK),shares=n,budget=budget,spent=paid,remaining=budget-paid,
                percent=paid/budget*100,requested=763848)
def kospi():
    url='https://api.stock.naver.com/chart/domestic/index/KOSPI/day?startDateTime=20261214&endDateTime=20261215&timeframe=day'
    a,b=json.loads(web(url))
    return dict(change=(b['closePrice']/a['closePrice']-1)*100,close=b['closePrice'],url=url)
def investors(t):
    url=f'https://m.stock.naver.com/api/stock/{t}/trend?pageSize=60&page=1'
    data=json.loads(web(url))
    row=next(v for v in data if v['bizdate']=='20261215')
    return {key:row[key] for key in ['foreignerPureBuyQuant','organPureBuyQuant']}
def calc(t):
    bars=daily(t)
    cur=chart(t,bars)
    if t in WATCH or t in MAIN:
        prior=chart(t,bars[:-1])
        old=band(t,bars[:-1],prior,True)
        current=band(t,bars,cur)
        cur.update(old=old,area=current,changed=(old!=current),prior_atr=prior['atr'])
        if t in WATCH:
            key,lo,hi,inc=WATCH[t]
            assert old==[lo,hi],(t,old)
            cur['anchor']=cur[key]
            cur['prior_anchor']=prior[key]
            if inc==1:
                cur['exact_grid_01']=[rnd(cur[key]+sign*.5*cur['atr'],.1) for sign in [-1,1]]
        if t=='005930':
            cur['price_at_PB_min'],cur['PB_min_date']=s_floor(bars)
        if t in FY:
            cur.update(old_fair70=fair(OLD[t]),fair70=fair(FY[t]))
        if t=='NVDA':
            cur['fair70']={name:[fair(pair),band(t,bars,cur,nv=pair)] for name,pair in
                [('same_fy_source',MS),('Yahoo_FY28_MS_FY29',(YAHOO[1],MS[1])),('Yahoo_FY27_FY28',YAHOO)]}
        if t in MAIN:
            cur['core_distance']=[(v/cur['close']-1)*100 for v in current]
    # The dated pivots are analyst choices, not optimized fit parameters.
    selected={
        '005930': {'2026-03-31':3,'2026-11-27':3,'2026-12-14':4,'2026-12-15':4},
        '000660': {'2026-11-17':3,'2026-11-27':3,'2026-12-15':3,'2026-12-14':4},
        'NVDA': {'2025-05-09':3,'2025-01-28':3,'2026-11-20':3,'2026-12-14':3,
                 '2026-12-11':4,'2026-12-15':3}}
    if t in selected:
        cur['pivots']={r[0]:r[selected[t][r[0]]] for r in bars if r[0] in selected[t]}
    cur['source']=daily_url(t)
    if t=='NVDA':cur['source']=cur['source'].replace('1764547200','1735689600')
    if t.isdigit() and t not in AVOID:
        cur['now']=minute(t)
        price=cur['now']['spot']
        cur['now']['source']=min_url(t)
        cur['now']['change']=(price/cur['close']-1)*100
        if t in MAIN:
            cur['now']['vs_low']=(price/cur['nov'][1]-1)*100
            cur['now']['gap']=[(price/cur['ma'+str(n)]-1)*100 for n in [20,60,120,200]]
    return t,cur
def run():
    with ThreadPoolExecutor(5) as pool:
        out=dict(pool.map(calc,SYMS))
    out['KOSPI']=kospi()
    for t,bench in zip(MAIN,['KOSPI','KOSPI','^SOX']):
        out[t]['relative_pp']=out[t]['change']-out[bench]['change']
    out['treasury']=buyback()
    return out
if __name__=='__main__':
    if '--estimates' in sys.argv:
        with ThreadPoolExecutor(3) as pool:
            a=MAIN+('MU',)
            result=dict(zip(a,pool.map(estimates,a)))
    elif '--kind' in sys.argv:
        with ThreadPoolExecutor(2) as pool:
            assert all(pool.map(check_kind,BUYBACK))
        result=buyback()
    elif '--flows' in sys.argv:
        result={t:investors(t) for t in ['005930','000660','055550','207940','068270']}
    else:
        result=run()
        if '--check' in sys.argv:
            assert [result[t]['old'] for t in MAIN]==[[150000,158000],[1020000,1080000],[82,90]]
            assert result['treasury']['shares']==15550000 and result['treasury']['remaining']==882245212000
            assert [result[t]['close'] for t in MAIN]==[171700,1155000,119.22]
            assert result['NVDA']['pivots']['2025-05-09']==115.21
            assert [result[t]['area'] for t in MAIN]==[[150000,158000],[1020000,1080000],[83,91]]
            assert [t for t in WATCH if not result[t]['changed']]==['META','AMZN']
            assert all(len(result[t]['gap'])==4 and 0<=result[t]['rsi']<=100 for t in MAIN)
            result={'status':'ok','main':{t:result[t]['area'] for t in MAIN},
                    'unchanged':[t for t in WATCH if not result[t]['changed']]}
    print(json.dumps(result,ensure_ascii=False,indent=2))
