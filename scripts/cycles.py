"""과거 30% 이상 하락 구간과 첫 -50% 뒤 수익률, 외국인·기관 수급을 정리한다."""
from pathlib import Path
import os,sys,json,urllib.request,datetime as dt
ASOF = os.environ.get("ASOF") or dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date().isoformat()  # 기준일(한국)
P2 = int(dt.datetime.fromisoformat(ASOF + "T12:00:00+00:00").timestamp())  # 기준일 한국장까지, 미국장은 전날까지
def px(s):
    u=f"https://query1.finance.yahoo.com/v8/finance/chart/{s}?period1=1104537600&period2={P2}&interval=1d"
    r=json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=60))['chart']['result'][0]
    return [(dt.datetime.fromtimestamp(a,dt.timezone.utc).date().isoformat(),c) for a,c in zip(r['timestamp'],r['indicators']['quote'][0]['close']) if c]
for s,n in (('005930.KS','삼성전자'),('000660.KS','SK하이닉스'),('NVDA','엔비디아'),('MU','마이크론'),('%5EKS11','코스피'),('%5ESOX','SOX')):
    p=px(s); print('==',n,p[0][0],len(p))
    # 30% 이상 하락 구간
    pk=p[0];tr=p[0];
    for d,c in p:
        if c>pk[1]:
            if tr[1]/pk[1]-1<=-.30: print(f"  고점 {pk[0]} {pk[1]:,.0f} → 저점 {tr[0]} {tr[1]:,.0f} ({(tr[1]/pk[1]-1)*100:.0f}%, {(dt.date.fromisoformat(tr[0])-dt.date.fromisoformat(pk[0])).days//30}개월) → 고점회복 {d} ({(dt.date.fromisoformat(d)-dt.date.fromisoformat(tr[0])).days//30}개월)")
            pk=(d,c);tr=(d,c)
        if c<tr[1]: tr=(d,c)
    print(f"  현재 구간: 고점 {pk[0]} {pk[1]:,.0f} → 저점 {tr[0]} {tr[1]:,.0f} ({(tr[1]/pk[1]-1)*100:.0f}%), 지금 {p[-1][0]} {p[-1][1]:,.0f}")
    # 50% 하락을 처음 찍은 날 이후 수익률
    c=[x for _,x in p]; m=0;hit=False
    for k,x in enumerate(c):
        if x>m: m=x;hit=False
        if not hit and x/m-1<=-.5:
            hit=True; f=lambda n:(f"{(c[k+n]/x-1)*100:.0f}%" if k+n<len(c) else '-')
            fut=min(c[k:k+252]); print(f"  첫 -50% {p[k][0]} {x:,.0f}: 추가하락 {(fut/x-1)*100:.0f}%, 3개월 {f(63)}, 6개월 {f(126)}, 12개월 {f(252)}, 24개월 {f(504)}")
for c in ('005930','000660'):
    d=json.load(urllib.request.urlopen(urllib.request.Request(f'https://m.stock.naver.com/api/stock/{c}/trend?pageSize=30',headers={'User-Agent':'Mozilla/5.0'}),timeout=60)); print(c,json.dumps(d[0],ensure_ascii=False)[:500])
    num=lambda x:int(str(x).replace(',','').replace('+',''))
    for n in (5,10,20,len(d)):
        e=d[:n]; print(f"  최근 {len(e)}일 외국인 {sum(num(x['foreignerPureBuyQuant']) for x in e):,}주 기관 {sum(num(x['organPureBuyQuant']) for x in e):,}주 개인 {sum(num(x['individualPureBuyQuant']) for x in e):,}주 | 외인보유 {e[-1]['foreignerHoldRatio']}→{e[0]['foreignerHoldRatio']}")
