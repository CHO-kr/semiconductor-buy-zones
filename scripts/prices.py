"""주요 종목·지수 10년 일별 종가를 받아 data/prices.json 에 저장하고 낙폭 표를 출력한다."""
from pathlib import Path
import json, sys, urllib.request, urllib.parse, datetime as dt, math
from concurrent.futures import ThreadPoolExecutor

OUT = sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "data" / "prices.json"
T = {
 # 핵심
 "005930.KS":"삼성전자","000660.KS":"SK하이닉스","NVDA":"엔비디아",
 # 반도체 해외
 "MU":"마이크론","SNDK":"샌디스크","TSM":"TSMC","ASML":"ASML","AVGO":"브로드컴","AMD":"AMD","AMAT":"어플라이드","LRCX":"램리서치","INTC":"인텔","ARM":"ARM",
 # 국내 반도체 소부장
 "042700.KS":"한미반도체","402340.KS":"SK스퀘어","058470.KQ":"리노공업","240810.KQ":"원익IPS","009150.KS":"삼성전기",
 # 빅테크
 "MSFT":"마이크로소프트","GOOGL":"알파벳","AMZN":"아마존","META":"메타","AAPL":"애플","ORCL":"오라클","CRWV":"코어위브","TSLA":"테슬라",
 # 국내 비반도체
 "012450.KS":"한화에어로스페이스","064350.KS":"현대로템","329180.KS":"HD현대중공업","042660.KS":"한화오션","267260.KS":"HD현대일렉트릭","010120.KS":"LS ELECTRIC","034020.KS":"두산에너빌리티",
 "105560.KS":"KB금융","055550.KS":"신한지주","005380.KS":"현대차","000270.KS":"기아","207940.KS":"삼성바이오로직스","068270.KS":"셀트리온","035420.KS":"NAVER","035720.KS":"카카오","373220.KS":"LG에너지솔루션","015760.KS":"한국전력","033780.KS":"KT&G","017670.KS":"SK텔레콤",
 # 지수·거시
 "^KS11":"코스피","^KQ11":"코스닥","^GSPC":"S&P500","^IXIC":"나스닥","^SOX":"필라델피아반도체","^VIX":"VIX","KRW=X":"원달러","^TNX":"미10년물","^FVX":"미5년물","^IRX":"미3개월","DX-Y.NYB":"달러지수","CL=F":"WTI","GC=F":"금","BTC-USD":"비트코인",
 # ETF
 "069500.KS":"KODEX200","091160.KS":"KODEX반도체","SPY":"SPY","QQQ":"QQQ","RSP":"S&P동일가중","SMH":"SMH","TLT":"미장기채","XLV":"헬스케어","XLP":"필수소비재","XLU":"유틸리티","XLF":"금융(미)","XLE":"에너지",
}
UA = {"User-Agent":"Mozilla/5.0"}

def get(sym):
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?range=10y&interval=1d&events=split"
    for _ in range(3):
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40))
            r = d["chart"]["result"][0]
            off = r["meta"].get("gmtoffset", 0)
            c = r["indicators"]["quote"][0]["close"]; v = r["indicators"]["quote"][0].get("volume") or []
            rows = [((dt.datetime.fromtimestamp(t, dt.timezone.utc)+dt.timedelta(seconds=off)).date().isoformat(), x) for t, x in zip(r["timestamp"], c) if x is not None]
            return sym, {"name":T[sym],"rows":rows,"price":r["meta"]["regularMarketPrice"],"cur":r["meta"].get("currency")}
        except Exception as e:
            err = str(e)
    return sym, {"name":T[sym],"err":err}

with ThreadPoolExecutor(8) as ex:
    D = dict(ex.map(get, T))
json.dump(D, open(OUT,"w",encoding="utf8"), ensure_ascii=False)

def rsi(c, n=14):
    g=l=0.0
    ds=[b-a for a,b in zip(c[:-1],c[1:])]
    if len(ds)<n: return float("nan")
    g=sum(max(x,0) for x in ds[:n])/n; l=sum(max(-x,0) for x in ds[:n])/n
    for x in ds[n:]:
        g=(g*(n-1)+max(x,0))/n; l=(l*(n-1)+max(-x,0))/n
    return 100 if l==0 else 100-100/(1+g/l)

print("name|last|date|peak(1y,종가)|peak date|from peak%|1w%|1m%|3m%|YTD%|1y%|200d gap%|RSI|10y중 최대낙폭%")
for s in T:
    d = D[s]
    if "err" in d: print(d["name"], s, "ERR", d["err"]); continue
    r = d["rows"]; c=[x for _,x in r]; last=c[-1]
    y=r[-252:]; pk=max(y,key=lambda t:t[1])
    def ch(n): return (last/c[-1-n]-1)*100 if len(c)>n else float("nan")
    ytd=[x for a,x in r if a<r[-1][0][:4]+"-01-01"]; ytd=(last/ytd[-1]-1)*100 if ytd else float("nan")
    ma=sum(c[-200:])/min(200,len(c))
    m=0;dd=0
    for x in c:
        m=max(m,x); dd=min(dd,x/m-1)
    print(f"{d['name']}|{last:,.2f}|{r[-1][0]}|{pk[1]:,.2f}|{pk[0]}|{(last/pk[1]-1)*100:.1f}|{ch(5):.1f}|{ch(21):.1f}|{ch(63):.1f}|{ytd:.1f}|{ch(min(251,len(c)-1)):.1f}|{(last/ma-1)*100:.1f}|{rsi(c[-250:]):.0f}|{dd*100:.1f}")
