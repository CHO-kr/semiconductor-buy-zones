"""유의 종목의 관심 구간을 다시 계산해 inputs.json 의 값과 견준다. 기준 가격에 하루 평균 변동폭(ATR)의 절반을 더하고 뺀 값이 구간이다.

기준 가격(basis): low20 은 최근 20일 장중 저가, ylow 는 올해 장중 저가, ma20 등은 이동평균, 날짜는 그날 장중 저가.
기준 가격이 문서의 구간을 벗어나면 앞에 ! 가 붙는다. 그때 inputs.json 의 lo, hi 와 문서를 고친다.
"""
from pathlib import Path
import json, os, urllib.request, urllib.parse, datetime as dt
IN = json.loads((Path(__file__).resolve().parent / "inputs.json").read_text(encoding="utf8"))
ASOF = os.environ.get("ASOF") or dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date().isoformat()  # 기준일(한국)
P2 = int(dt.datetime.fromisoformat(ASOF + "T12:00:00+00:00").timestamp())  # 기준일 한국장까지, 미국장은 전날까지
UA = {"User-Agent": "Mozilla/5.0"}
def get(u): return json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60))
def px(sym):
    r = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?period1=1764000000&period2={P2}&interval=1d")["chart"]["result"][0]
    off = r["meta"].get("gmtoffset", 0); q = r["indicators"]["quote"][0]
    day = lambda t: (dt.datetime.fromtimestamp(t, dt.timezone.utc)+dt.timedelta(seconds=off)).date().isoformat(); m = r["meta"]
    R = [(day(t), h, l, c) for t, h, l, c in zip(r["timestamp"], q["high"], q["low"], q["close"]) if c and h and l]
    if R[-1][0] < day(m["regularMarketTime"]) <= ASOF: R.append((day(m["regularMarketTime"]), m["regularMarketDayHigh"], m["regularMarketDayLow"], m["regularMarketPrice"]))  # 마지막 날 종가가 비어 올 때가 있다
    return R
def atr(r, n=14): return sum(max(b[1]-b[2], abs(b[1]-a[3]), abs(b[2]-a[3])) for a, b in zip(r[-n-1:-1], r[-n:]))/n
def basis(r, k):
    c = [x[3] for x in r]
    if k.startswith("ma"): n = int(k[2:]); return sum(c[-n:])/n
    if k.startswith("low"): return min(x[2] for x in r[-int(k[3:]):])
    if k == "ylow": return min(x[2] for x in r if x[0] >= ASOF[:4] + "-01-01")
    return next(x[2] for x in r if x[0] == k)

if __name__ == "__main__":
    for c, n in (("005930","삼성전자"),("000660","SK하이닉스")):
        d = get(f"https://m.stock.naver.com/api/stock/{c}/basic"); print(n, d.get("closePrice"), d.get("localTradedAt"), d.get("marketStatus"))
    for w in IN["watch"]:
        r = px(w["symbol"]); live = r[-1][3]
        if w["symbol"].endswith(".KS") and r[-1][0] == ASOF: r = r[:-1]  # 오늘은 아직 거래 중일 수 있어 뺀다
        b, a = basis(r, w["basis"]), atr(r); out = not w["lo"] <= b <= w["hi"]
        print(f"{'!' if out else ' '} {w['name']}: 현재 {live:,.2f} ({(live/w['hi']-1)*100:+.1f}% 구간 위쪽 끝 대비) | 기준 {w['basis']} {b:,.2f} | 새 구간 {b-a/2:,.1f}~{b+a/2:,.1f} | 문서 {w['lo']:,}~{w['hi']:,}")
    sox = px("SOXX"); rs = {b[0]: b[3]/a[3]-1 for a, b in zip(sox[:-1], sox[1:])}; days = [d for d, x in rs.items() if "2026-06-15" <= d < ASOF and x <= -.03]
    print(f"SOXX 가 3% 이상 내린 {len(days)}일의 하루 평균")
    for s in ("ABBV","XLV","XLP","RSP","MSFT","TSM","AVGO","MU","META","AMZN","CRWV","ORCL","NVDL"):
        r = px(s); q = {b[0]: b[3]/a[3]-1 for a, b in zip(r[:-1], r[1:])}; v = [q[d] for d in days]; print(f"  {s} {sum(v)/len(v)*100:+.2f}% 하락 {sum(x<0 for x in v)}일")
