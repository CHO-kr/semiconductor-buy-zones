"""코덱스가 낸 유의 종목 기준 가격과 구간을 다시 계산해 대조한다. 비교값은 2026-12-15 것이다."""
import json, os, urllib.request, urllib.parse, datetime as dt
ASOF = os.environ.get("ASOF") or dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date().isoformat()  # 기준일(한국)
P2 = int(dt.datetime.fromisoformat(ASOF + "T12:00:00+00:00").timestamp())  # 기준일 한국장까지, 미국장은 전날까지
UA = {"User-Agent": "Mozilla/5.0"}
def get(u): return json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60))
def px(sym):
    r = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?period1=1764000000&period2={P2}&interval=1d")["chart"]["result"][0]
    off = r["meta"].get("gmtoffset", 0); q = r["indicators"]["quote"][0]
    return r["meta"], [((dt.datetime.fromtimestamp(t, dt.timezone.utc)+dt.timedelta(seconds=off)).date().isoformat(), h, l, c) for t, h, l, c in zip(r["timestamp"], q["high"], q["low"], q["close"]) if c and h and l]
def atr(r, n=14): return sum(max(b[1]-b[2], abs(b[1]-a[3]), abs(b[2]-a[3])) for a, b in zip(r[-n-1:-1], r[-n:]))/n
for c, n in (("005930","삼성전자"),("000660","SK하이닉스")):
    d = get(f"https://m.stock.naver.com/api/stock/{c}/basic"); print(n, d.get("closePrice"), d.get("localTradedAt"), d.get("marketStatus"))
T = {"033780.KS":("KT&G","low20",165300,163300,167300),"068270.KS":("셀트리온","ma60",199565,196100,203000),"207940.KS":("삼바","ma60",1377977,1350000,1406000),"055550.KS":("신한","ylow",76000,74300,77700),
     "XLV":("XLV","ma120",172.26,170.7,173.8),"RSP":("RSP","low20",206.86,205.4,208.4),"TSM":("TSM","ylow",311.70,303.9,319.5),"AVGO":("AVGO","ma20",326.80,317.7,335.9),"MU":("MU","d1125",548.13,517.4,578.8),
     "META":("META","ma200",627.49,614.1,640.9),"AMZN":("AMZN","d1125",235.96,232.0,239.9),"271560.KS":("오리온","ma60",112965,111200,114700),"XLP":("XLP","ma60",87.85,87.2,88.5),"CRWV":("CRWV",None,0,0,0),"NVDL":("NVDL",None,0,0,0)}
for s, (n, k, v, lo, hi) in T.items():
    m, r = px(s); live = r[-1]
    if s.endswith(".KS") and r[-1][0] == ASOF: r = r[:-1]
    c = [x[3] for x in r]; ma = lambda w: sum(c[-w:])/w
    f = {"low20": lambda: min(x[2] for x in r[-20:]), "ylow": lambda: min(x[2] for x in r if x[0] >= "2026-01-01"), "ma20": lambda: ma(20), "ma60": lambda: ma(60), "ma120": lambda: ma(120), "ma200": lambda: ma(200), "d1125": lambda: next(x[2] for x in r if x[0] == "2026-11-25")}
    if k: b = f[k](); a = atr(r); print(f"{n}: 현재 {live[3]:,.2f} 기준 {k} 내 계산 {b:,.2f} / 코덱스 {v:,} | 구간 내 계산 {b-a/2:,.1f}~{b+a/2:,.1f} / 코덱스 {lo:,}~{hi:,}")
    else: print(n, live)
_, sox = px("SOXX"); rs = {b[0]: b[3]/a[3]-1 for a, b in zip(sox[:-1], sox[1:])}; days = [d for d, x in rs.items() if "2026-06-15" <= d < ASOF and x <= -.03]
for s in ("XLV","XLP","RSP","TSM","AVGO","MU","META","AMZN","CRWV","ORCL","NVDL"):
    _, r = px(s); q = {b[0]: b[3]/a[3]-1 for a, b in zip(r[:-1], r[1:])}; v = [q[d] for d in days]; print(s, f"SOXX 급락 {len(days)}일 평균 {sum(v)/len(v)*100:+.2f}% 하락 {sum(x<0 for x in v)}일")
