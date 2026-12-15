"""Reproduce zones.md. Python 3.10+, numpy. Run python -B zones.py in this directory.
The public daily inputs are frozen in zones_data.json. Use --refresh only to
re-fetch the fixed date range. BPS and published EPS as observed Dec 15 KST
are frozen here. See zones.md for dated financial disclosures and links.
--check tests the nine pairs of barriers using simulated Brownian bridges.
Price parameters: daily Yahoo close excluding dividends, Naver minute 13:28 KST.
Both endpoints are frozen in zones_data.json and zones_spot.json. --refresh
also queries the historical domestic minute series if still available.
"""
from pathlib import Path
import json, sys, math, time, datetime as dt, urllib.request as req
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from collections import defaultdict
ROOT=Path(__file__).resolve().parent
FILE=ROOT/'zones_data.json'
MAIN=['005930','000660','NVDA']
WATCH='033780 068270 207940 055550 XLV RSP TSM AVGO MU META AMZN 017670 271560 XLP'.split()
AVOID='064350 267260 042700 402340 CRWV ORCL NVDL'.split()
ALL=MAIN+WATCH+AVOID+['SOXX']
def url(t):
    ticker=t+'.KS' if t.isdigit() else t
    return f'https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?period1=1764547200&period2=1797292799&interval=1d'
def fetch(t):
    for i in range(3):
        try:
            with req.urlopen(req.Request(url(t),headers={'User-Agent':'Mozilla/5.0'}), timeout=12) as r:
                res=json.load(r)['chart']['result'][0]
            quotes=res['indicators']['quote'][0]
            rows=[]
            for j,stamp in enumerate(res['timestamp']):
                date=dt.datetime.fromtimestamp(stamp,dt.timezone.utc).date().isoformat()
                if date>'2026-12-14':continue
                h,l,c,v=[quotes[k][j] for k in ('high','low','close','volume')]
                if None not in (h,l,c,v):
                    rows.append([date,round(h,4),round(l,4),round(c,4),int(v)])
            assert rows[-1][0]=='2026-12-14' and len(rows)>200 and len(rows)==len(set(a[0] for a in rows)),t
            return t,rows
        except Exception:
            if i==2:raise
            time.sleep(1+i)
def input_data(refresh=False):
    if refresh or not FILE.exists():
        with ThreadPoolExecutor(4) as pool: data=dict(pool.map(fetch,ALL))
        FILE.write_text(json.dumps({'columns':['date','high','low','close','volume'],'data':data},separators=(',',':')),encoding='utf-8')
    data=json.loads(FILE.read_text(encoding='utf-8'))['data']
    # The raw SKT close is above the high on 2026-03-27. Preserve raw data,
    # use Naver's same-volume quote only for this point. No cited SKT
    # metric uses March observations.
    # https://api.stock.naver.com/chart/domestic/item/017670/day?startDateTime=20260326&endDateTime=20260328&timeframe=day
    for row in data['017670']:
        if row==['2026-03-27',79900,77500,80000,823758]:
            row[3]=79900
    for ticker,bars in data.items():
        assert all(0<l<=c<=h and v>=0 for _,h,l,c,v in bars),ticker
    return data

# Use a report only AFTER its DART/SEC filing day, even for morning releases.
FILINGS={
 '005930':['20251114002447','20260310002820','20260515002181','20260814003699','20261116001482'],
 '000660':['20251114001805','20260317000635','20260515002287','20260814003509','20261116001715'],
 'NVDA':['20251119','20260225','20260520','20260826','20261209']}
def bps_timing(t):
    return [dt.date.fromisoformat(x[:4]+'-'+x[4:6]+'-'+x[6:8]).isoformat() for x in FILINGS[t]]
BPS={'005930':[60632,63997,71907,86052,92903],
     '000660':[144811,171751,231952,368998,433826],
     'NVDA':[118897/24305,157293/24304,195474/24221,228984/24147,266666/24063]}
EPS={'005930':[72878.32,79044.22], '000660':[536534.16,587443.24],
     'NVDA':[16.3,20.7]}  # NVDA FY28/FY29 ending January 2028/2029
def stats(t,rows):
    D=np.array([r[0] for r in rows])
    H,L,C,V=np.array([r[1:] for r in rows],dtype=float).T
    p=C[-1]
    tr=np.maximum(H[1:]-L[1:],np.maximum(abs(H[1:]-C[:-1]),abs(L[1:]-C[:-1])))
    atr=tr[-14:].mean()
    ret=np.diff(np.log(C))
    sig=np.std(ret[-60:],ddof=1)
    nov=float(L[D=='2026-11-25'][0])
    a=dict(price=p,low1125=nov,atr=atr,sigma=sig,ma=[C[-n:].mean() for n in (20,60,120,200)],low60=min(L[-60:]),low20=min(L[-20:]),low120=min(L[-120:]),lowY=min(L[D>='2026-01-01']),r60=p/C[-61]-1)
    if t in MAIN:
        dates=bps_timing(t)
        mask=D>='2025-12-15'
        bps=np.array(BPS[t])[np.searchsorted(dates,D[mask],side='left')-1]
        assert len(set(bps))==5
        ratios=C[mask]/bps
        a.update(n=len(ratios),bps=BPS[t][-1],band=np.quantile(ratios,[0,.1,.5]),pbr=p/BPS[t][-1],bandP=np.quantile(ratios,[0,.1,.5])*BPS[t][-1])
        width={'005930':10000,'000660':50000,'NVDA':5}[t]
        bins=defaultdict(float)
        for c,v in zip(C[D>='2026-01-01'],V[D>='2026-01-01']):bins[int(c//width)*width]+=v
        top=sorted(bins,key=bins.get,reverse=True)
        a.update(width=width,vol=[(lo,round(100*bins[lo]/sum(bins.values()),2)) for lo in top[:5]],local=[(lo,round(100*bins[lo]/sum(bins.values()),2)) for lo in top if lo<=p][:5])
    return a
def show(obj):
    print(json.dumps(obj,ensure_ascii=False,default=lambda x:x.tolist() if isinstance(x,np.ndarray) else float(x)))

def snapshot_url(t):
    return ('https://api.stock.naver.com/chart/domestic/item/'+t+
            '/minute?startDateTime=202612151325&endDateTime=202612151329&timeframe=minute')
def korea_spot(t):
    with req.urlopen(req.Request(snapshot_url(t),headers={'User-Agent':'Mozilla/5.0'}),timeout=10) as r:
        quotes=json.load(r)
    q=next(x for x in quotes if x['localDateTime']=='20261215132800')
    return (t,int(q['currentPrice']))
def snapshot(refresh=False):
    path=ROOT/'zones_spot.json'
    if refresh or not path.exists():
        with ThreadPoolExecutor(4) as pool: snap=dict(pool.map(korea_spot,[k for k in ALL if k.isdigit()]))
        path.write_text(json.dumps(snap,indent=2),encoding='utf-8')
    return json.loads(path.read_text(encoding='utf-8'))

# Assumptions, not company guidance. Valuation date approx FY26 year-end.
B0={'005930':107836.08,'000660':562585.20}
def fair(t,k=1.0,r=.12):
    earnings=k*sum(EPS[t])
    # Equity at par for memory. For NVDA, zero-growth perpetuity of the
    # two-year mean EPS from year three; no separate interim distributions.
    terminal=B0[t]+earnings if t in B0 else (earnings/2)/r
    return terminal/(1+r)**2
def rn(x,step):
    return round(math.floor(float(x)/step+.5)*step, 4)
def zones(t,a):
    A=a['atr']
    V,M,B=(fair(t,k) for k in [1,.7,.4])
    if t=='005930':
        upper=min(a['low1125'],M)
        core=a['bandP'][0]
        return [(rn(upper-.5*A,1000),rn(upper,1000)),
                (rn(core-.75*A,1000),rn(core,1000)),
                (rn(B-.5*A,5000),rn(B+.5*A,5000))]
    if t=='000660':
        # Bin containing the Nov 25 low + 1 ATR. Panic bin contains stressed book value.
        W=a['width']
        floor1=math.floor((a['low1125']+A)/W)*W
        floor3=math.floor(B/W)*W
        return [(floor1,floor1+W),(rn(a['low20'],10000),rn(M,10000)),(floor3,floor3+W)]
    return [(rn(a['price']-2*A,1),rn(.9*V,1)),
            (rn(M-.5*A,1),rn(M+.5*A,1)),
            (rn(B,1),rn(a['price']-8*A,1))]
def phi(x):
    return .5*math.erfc(-x/math.sqrt(2))
def touch(p,level,sd,days):
    """First touch to a barrier under dS/S=sigma dW. Exact continuous-monitoring formula.
    For a lower barrier use log(p/level) and +sigma^2/2 drift of -log(S/p).
    A gap through a level counts as a touch in the model. No execution is implied.
    """
    if level==p:return 1.
    a=abs(math.log(level/p))
    v=sd*sd*days
    m=.5*v if level<p else -.5*v
    return phi((m-a)/math.sqrt(v))+math.exp(2*m*a/v)*phi((-m-a)/math.sqrt(v))
def odds(p,lo,hi,sd):
    out=[]
    for n in (21,63):
        entry=1. if lo<=p<=hi else touch(p,hi if p>hi else lo,sd,n)
        lower=touch(p,lo,sd,n)
        out.append([100*entry,100*lower])
    return out
# Analyst-chosen reference line, then +/- one half ATR, rounded to the display grid.
ANCHOR={'033780':'low20','068270':'ma60','207940':'ma60','055550':'lowY',
 'XLV':'ma120','RSP':'low20','TSM':'lowY','AVGO':'ma20','MU':'low1125',
 'META':'ma200','AMZN':'low1125','017670':'low20','271560':'ma60','XLP':'ma60'}
def watch(t,a):
    key=ANCHOR[t]
    M=dict(zip(['ma20','ma60','ma120','ma200'],a['ma']))
    s=M[key] if key in M else a[key]
    step=(1000 if s>=500000 else 100) if t.isdigit() else .1
    return [key,s,rn(s-a['atr']/2,step),rn(s+a['atr']/2,step)]
def result(refresh=False):
    d=input_data(refresh)
    spot=snapshot(refresh)
    result={}
    for t in ALL:
        a=stats(t,d[t])
        p=spot.get(t,a['price'])
        a['spot']=p
        if t in MAIN:
            a['pbr_spot']=p/a['bps']
            a['value_inputs']={'eps':EPS[t],'quarter_bps':BPS[t],'filing_dates':bps_timing(t)}
            if t=='NVDA':
                # Uniform monthly weighting as a check on the January year ends.
                cy=[(10.3+11*16.3)/12,(16.3+11*20.7)/12]
                a['calendar_approx']=[sum(cy)*.5*k/.12/1.12**2 for k in (1,.7,.4)]
            else:
                a['book_exit_08']=fair(t,.7)*.8
            a['val']=[fair(t,k) for k in (1,.7,.4)]
            a['sensitivity']=[fair(t,.7,r) for r in (.10,.14)]
            a['areas']=zones(t,a)
            a['core_vs_spot']=[x/p-1 for x in a['areas'][1]]
            a['cuts']= [round(.4*v,2) for v in EPS[t]]
            a['stop_review']=rn(a['areas'][-1][0]-a['atr'],{'005930':1000,'000660':10000,'NVDA':1}[t])
            a['touch']=[odds(p,lo,hi,a['sigma']) for lo,hi in a['areas']]
            a['touch_close']=[odds(a['price'],lo,hi,a['sigma']) for lo,hi in a['areas']]
            a['s30']=np.std(np.diff(np.log([i[3] for i in d[t]]))[-30:],ddof=1)
            a['short_sigma_core']=odds(p,*a['areas'][1],a['s30'])
            assert all(0<lo<hi for lo,hi in a['areas'])
            assert all(a['areas'][i][0]>a['areas'][i+1][1] for i in (0,1))
            for (p1,l1),(p3,l3) in a['touch']:
                assert 0<=l1<=p1<=p3<=100 and l1<=l3<=p3
        elif t in WATCH:
            a['interest']=watch(t,a)
            lo,hi=a['interest'][2:]
            a['in_range']=bool(lo<=p<=hi)
        a['daily_source']=url(t)
        if t.isdigit(): a['minute_source']=snapshot_url(t)
        result[t]=a
    # Cross-check all alternatives against the same local selloffs as review.md.
    def returns(symbol):
        a=d[symbol]
        return {v[0]:v[3]/u[3]-1 for u,v in zip(a,a[1:]) if v[0]>='2026-06-15'}
    sam,hyn,soxx=map(returns,['005930','000660','SOXX'])
    for t in WATCH+AVOID:
        r=returns(t)
        b=soxx if not t.isdigit() else {day:(sam[day]+hyn[day])/2 for day in sam}
        assert set(r)==set(b)
        shock=[r[day] for day in b if b[day]<=-.03]
        result[t]['shock']=[len(shock),sum(x<0 for x in shock),np.mean(shock)*100]
    return result
def cross_check(r,n=400000):
    """Monte Carlo check via conditional Brownian bridge minimum given terminal log return."""
    rng=np.random.default_rng(20261215)
    maxerr={}
    for t in MAIN:
        a=r[t]
        errors=[]
        for h,days in enumerate([21,63]):
            v=days*a['sigma']**2
            endpoint=rng.normal(-.5*v,math.sqrt(v),n)
            minimum=.5*(endpoint-np.sqrt(endpoint**2-2*v*np.log(rng.uniform(size=n))))
            low=a['spot']*np.exp(minimum)
            for j,(l,u) in enumerate(a['areas']):
                assert a['spot']>=l, "bridge check assumes all zones at/below spot"
                test=100*np.array([np.mean(low<=u),np.mean(low<=l)])
                errors.extend(abs(test-np.array(a['touch'][j][h])))
        maxerr[t]=round(max(errors),4)
        assert maxerr[t]<.4
    return dict(paths=n,max_error_percentage_points=maxerr)

if __name__=='__main__':
    r=result('--refresh' in sys.argv)
    show(cross_check(r) if '--check' in sys.argv else r)
