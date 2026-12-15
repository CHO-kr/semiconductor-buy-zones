"""세 종목의 이동평균, 거래량 분포, 되돌림, 도달 확률을 계산한다."""
from pathlib import Path
import json, os, sys, urllib.request, urllib.parse, datetime as dt, math, random
S = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]  # 저장소 폴더
ASOF = os.environ.get("ASOF") or dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date().isoformat()  # 기준일(한국)
P2 = int(dt.datetime.fromisoformat(ASOF + "T12:00:00+00:00").timestamp())  # 기준일 한국장까지, 미국장은 전날까지
UA = {"User-Agent": "Mozilla/5.0"}

def px(sym, rng="max"):
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?period1=946684800&period2={P2}&interval=1d"
    r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60))["chart"]["result"][0]
    off = r["meta"].get("gmtoffset", 0); q = r["indicators"]["quote"][0]
    return [dict(d=(dt.datetime.fromtimestamp(t, dt.timezone.utc) + dt.timedelta(seconds=off)).date().isoformat(), o=o, h=h, l=l, c=c, v=v or 0)
            for t, o, h, l, c, v in zip(r["timestamp"], q["open"], q["high"], q["low"], q["close"], q["volume"]) if c and h and l]

def vol_profile(r, start, step):
    b = {}
    for x in r:
        if x["d"] < start: continue
        lo, hi = int(x["l"] // step), int(x["h"] // step)
        for k in range(lo, hi + 1): b[k] = b.get(k, 0) + x["v"] / (hi - lo + 1)
    return b

def atr(r, n=14):
    tr = [max(a["h"] - a["l"], abs(a["h"] - p["c"]), abs(a["l"] - p["c"])) for p, a in zip(r[:-1], r[1:])]
    return sum(tr[-n:]) / n

def touch(r, levels, win=126, days=(21, 63), N=20000, block=5, seed=7):
    lr = [math.log(b["c"] / a["c"]) for a, b in zip(r[-win - 1:-1], r[-win:])]
    m = sum(lr) / len(lr); v = sum((x - m) ** 2 for x in lr) / len(lr)
    lr = [x - m - v / 2 for x in lr]           # 기대수익 0
    rnd = random.Random(seed); out = {d: {L: 0 for L in levels} for d in days}; end = []
    c0 = r[-1]["c"]
    for _ in range(N):
        s = 0.0; mn = 0.0; t = 0
        while t < max(days):
            i = rnd.randrange(len(lr) - block)
            for x in lr[i:i + block]:
                s += x; t += 1; mn = min(mn, s)
                if t in out:
                    for L in levels:
                        if c0 * math.exp(mn) <= L: out[t][L] += 1
                if t >= max(days): break
        end.append(s)
    return {d: {L: round(n / N * 100) for L, n in o.items()} for d, o in out.items()}, v ** .5 * math.sqrt(252) * 100

CFG = {"005930.KS": ("삼성전자", 10000, "2026-04-01", [160000, 150000, 140000, 130000, 120000, 110000, 100000]),
       "000660.KS": ("SK하이닉스", 50000, "2026-04-01", [1050000, 1000000, 950000, 900000, 800000, 700000, 600000]),
       "NVDA": ("엔비디아", 5, "2025-06-01", [115, 110, 105, 100, 95, 90, 80])}
out = {}
for s, (n, step, st, lv) in CFG.items():
    r = px(s)
    if s.endswith("KS") and r[-1]["d"] == ASOF: live = r[-1]["c"]; r = r[:-1]
    else: live = r[-1]["c"]
    c = [x["c"] for x in r]; out[s] = dict(name=n, rows=[(x["d"], x["c"]) for x in r if x["d"] >= "2025-01-01"], live=live)
    print("=====", n, r[-1]["d"], c[-1], "장중", live)
    for w in (20, 60, 120, 200): print(f"  MA{w} {sum(c[-w:])/w:,.1f}", end="")
    print(f"  ATR14 {atr(r):,.1f} ({atr(r)/c[-1]*100:.1f}%)")
    y = [x for x in r if x["d"] >= "2026-06-15"]
    print("  6/15 이후 VWAP", f"{sum((x['h']+x['l']+x['c'])/3*x['v'] for x in y)/sum(x['v'] for x in y):,.1f}", " 11/20 이후 VWAP", f"{sum((x['h']+x['l']+x['c'])/3*x['v'] for x in r if x['d']>='2026-11-20')/sum(x['v'] for x in r if x['d']>='2026-11-20'):,.1f}")
    print("  최근 저점들:", [(x["d"], round(x["l"], 1), round(x["c"], 1)) for x in sorted([x for x in r if x["d"] >= "2026-10-01"], key=lambda x: x["l"])[:6]])
    vp = vol_profile(r, st, step); tot = sum(vp.values()); hi = max(vp.values())
    out[s]["vp"] = {str(k * step): v / tot for k, v in sorted(vp.items())}; out[s]["step"] = step
    print("  거래량 분포(", st, "이후):")
    for k in sorted(vp): print(f"    {k*step:>10,}~ {vp[k]/tot*100:5.1f}% {'#'*int(vp[k]/hi*40)}")
    cum = sum(v for k, v in vp.items() if k * step < c[-1]) / tot
    print(f"  현재가 아래에서 거래된 비중 {cum*100:.0f}%")
    # 이번 상승 시작점(2025-01 이후 저점) 대비 되돌림
    lows = min((x for x in r if "2025-01-01" <= x["d"]), key=lambda x: x["c"]); pk = max((x for x in r if x["d"] >= "2026-01-01"), key=lambda x: x["c"])
    f = lambda p: pk["c"] - (pk["c"] - lows["c"]) * p
    print(f"  상승폭 {lows['d']} {lows['c']:,.0f} → {pk['d']} {pk['c']:,.0f}; 되돌림 50% {f(.5):,.0f} 61.8% {f(.618):,.0f} 78.6% {f(.786):,.0f}; 지금 {(pk['c']-c[-1])/(pk['c']-lows['c'])*100:.0f}%")
    r2 = r + ([dict(d="live", o=live, h=live, l=live, c=live, v=0)] if live != c[-1] else [])
    for w in (126, 60):
        p, sd = touch(r2, lv, win=w); print(f"  도달확률 창{w}일(연변동성 {sd:.0f}%)", {d: {f'{L:,}': v for L, v in o.items()} for d, o in p.items()})
        out[s][f"touch{w}"] = p
json.dump(out, open(S / "data" / "zones.json", "w", encoding="utf8"), ensure_ascii=False)
