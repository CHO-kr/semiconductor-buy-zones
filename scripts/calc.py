"""최근 6개월 상관계수, 변동성, 간단한 PER·PBR. prices.py 를 먼저 돌린다. 실적 숫자는 2026-12-15 값이다."""
from pathlib import Path
import json,sys,math
D=json.load(open(sys.argv[1] if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'data'/'prices.json',encoding='utf8'))
def R(s,n=126):
    r=D[s]['rows'][-(n+1):]; return {b[0]:math.log(b[1]/a[1]) for a,b in zip(r[:-1],r[1:])}
def corr(a,b):
    k=sorted(set(a)&set(b)); x=[a[i] for i in k]; y=[b[i] for i in k]; mx=sum(x)/len(x); my=sum(y)/len(y)
    return sum((p-mx)*(q-my) for p,q in zip(x,y))/math.sqrt(sum((p-mx)**2 for p in x)*sum((q-my)**2 for q in y)),len(k)
kr=['005930.KS','000660.KS','402340.KS','042700.KS','012450.KS','329180.KS','267260.KS','105560.KS','005380.KS','207940.KS','068270.KS','035420.KS','033780.KS']
us=['NVDA','MU','TSM','AVGO','MSFT','GOOGL','AMZN','META','AAPL','XLV','XLP','RSP','TLT']
print('최근 6개월 상관: 국내는 하이닉스 기준, 미국은 NVDA 기준 / 연환산 변동성')
for g,b in ((kr,'000660.KS'),(us,'NVDA')):
    for s in g:
        a=R(s); v=list(a.values()); sd=(sum((x-sum(v)/len(v))**2 for x in v)/len(v))**.5*math.sqrt(252)*100
        print(f"  {D[s]['name']}: 상관 {corr(a,R(b))[0]:.2f}, 변동성 {sd:.0f}%")
n=65287/2.70; ttm=42960+58321+59688+65287; ebit=44475+53783+63734+77627; p=D['NVDA']['price']
print(f"NVDA 주식수 {n/1000:.2f}B 시총 {p*n/1e6:.2f}조$ TTM순익 {ttm} PER {p*n/ttm:.1f} | 영업이익*0.83 기준 PER {p*n/(ebit*.83):.1f} | 다음분기 가이던스 130B*(71.5%)-11=영업익 {130*.715-11:.1f}B → 연율 세후 PER {p*n/1000/((130*.715-11)*4*.83):.1f}")
print(f"MU 가이던스 EPS 38.15 연율 PER {D['MU']['price']/(38.15*4):.1f}")
for nm,px,bps,eps in (('삼성전자',171700,107836,45394),('하이닉스',1136500,562585,354185)):
    print(nm,f"선행 PBR {px/bps:.2f} PER {px/eps:.2f}",' '.join(f"PBR{m}x={bps*m:,.0f}({(bps*m/px-1)*100:+.0f}%)" for m in (.9,1.1,1.3,1.6,2.0,2.5,3.0)))
