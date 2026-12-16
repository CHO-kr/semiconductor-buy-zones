"""inputs.json 으로 시나리오 A/B/C 적정가와 구간 기준가를 계산하고, 거래량 분포와 반도체 급락일 성과를 구한다."""
from pathlib import Path
import json, os, sys, urllib.request, urllib.parse, datetime as dt, math
S = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]  # 저장소 폴더
ASOF = os.environ.get("ASOF") or dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date().isoformat()  # 기준일(한국)
P2 = int(dt.datetime.fromisoformat(ASOF + "T12:00:00+00:00").timestamp())  # 기준일 한국장까지, 미국장은 전날까지
IN = json.load(open(S / "scripts" / "inputs.json", encoding="utf8"))
UA = {"User-Agent": "Mozilla/5.0"}
def px(sym, p1="1704067200"):
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?period1={p1}&period2={P2}&interval=1d"
    for _ in range(3):
        try:
            r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60))["chart"]["result"][0]; break
        except Exception as e: err = e
    else: raise err
    off = r["meta"].get("gmtoffset", 0); q = r["indicators"]["quote"][0]
    return [((dt.datetime.fromtimestamp(t, dt.timezone.utc)+dt.timedelta(seconds=off)).date().isoformat(), h, l, c, v or 0) for t, h, l, c, v in zip(r["timestamp"], q["high"], q["low"], q["close"], q["volume"]) if c and h and l]

K = {k["name"]: k for k in IN["stocks"].values()}
def vals(n):
    k = K[n]; E = k["eps_next"]; cut = [1 - c for c in IN["profit_cut"]]
    if k["method"] == "per": return k["price"], [E * c * k["per"] for c in cut]
    bv = lambda c: k["bps_now"] + E * c * (1 - IN["payout"])                      # 순자산 + 줄어든 이익의 70%
    return k["price"], [E * cut[0] * k["per"], bv(cut[1]) * (k["pbr_avg"] + k["pbr_low"]) / 2, bv(cut[2]) * k["pbr_low"]]
W = IN["weights"]
for n in ("삼성전자","SK하이닉스","엔비디아"):
    p, v = vals(n); print(f"== {n} 현재 {p:,}  A {v[0]:,.0f} ({(v[0]/p-1)*100:+.0f}%)  B {v[1]:,.0f} ({(v[1]/p-1)*100:+.0f}%)  C {v[2]:,.0f} ({(v[2]/p-1)*100:+.0f}%)")
    print("   이익: " + ", ".join(f"{z}={K[n]['eps_next']*(1-c)/K[n]['eps_now']:.2f}×올해 예상" for z, c in zip("ABC", IN["profit_cut"])))
    for w, q in W.items():
        ev = sum(a*b for a, b in zip(v, q)); print(f"   {w}: 기대값 {ev:,.0f} ({(ev/p-1)*100:+.0f}%)  기대수익 20%≤{ev/1.2:,.0f}  35%≤{ev/1.35:,.0f}  50%≤{ev/1.5:,.0f}")
    q = W["기본"]; na = (v[1]*q[1]+v[2]*q[2])/(q[1]+q[2]); print(f"   현재가가 반영한 A 확률 {(p-na)/(v[0]-na)*100:.0f}%")

# 확장 거래량 분포
for s, st, step in (("005930.KS","2025-10-01",10000),("000660.KS","2025-10-01",50000),("NVDA","2024-06-10",5)):
    r = px(s); b = {}
    for d,h,l,c,v in r:
        if d < st: continue
        lo, hi = int(l//step), int(h//step)
        for k in range(lo, hi+1): b[k] = b.get(k,0)+v/(hi-lo+1)
    T = sum(b.values()); print(s, st, " ".join(f"{k*step:,}:{v/T*100:.1f}" for k, v in sorted(b.items())))
    wk = {}
    for d,h,l,c,v in r:
        if d >= "2025-06-01": wk[dt.date.fromisoformat(d).isocalendar()[:2]] = (d, round(c, 2))
    json.dump({"wk": list(wk.values()), "vp": [(k*step, round(v/T*100, 2)) for k, v in sorted(b.items())]}, open(S / "data" / f"chart_{s.replace('.','_')}.json","w"))

# 반도체 급락일 성과 (삼성·하이닉스 평균 -3% 이하, 6/15~기준일 전날)
N = {"033780.KS":"KT&G","068270.KS":"셀트리온","207940.KS":"삼성바이오로직스","055550.KS":"신한지주","105560.KS":"KB금융","329180.KS":"HD현대중공업","012450.KS":"한화에어로스페이스","064350.KS":"현대로템","267260.KS":"HD현대일렉트릭","005380.KS":"현대차","402340.KS":"SK스퀘어","042700.KS":"한미반도체","017670.KS":"SK텔레콤","030200.KS":"KT","271560.KS":"오리온","003230.KS":"삼양식품","000810.KS":"삼성화재","005830.KS":"DB손해보험","015760.KS":"한국전력","035420.KS":"NAVER","012330.KS":"현대모비스","000100.KS":"유한양행","128940.KS":"한미약품","005930.KS":"삼성전자","000660.KS":"SK하이닉스"}
R = {}
for s in N:
    try:
        r = [x for x in px(s, "1780000000") if "2026-06-12" <= x[0] < ASOF]; R[s] = {b[0]: b[3]/a[3]-1 for a, b in zip(r[:-1], r[1:])}; R[s]["_"] = (r[-1][3], r[-1][3]/[x for x in r if x[0] <= "2026-09-30"][-1][3]-1)
    except Exception as e: print(s, e)
days = [d for d in R["005930.KS"] if d != "_" and d >= "2026-06-15" and d in R["000660.KS"] and (R["005930.KS"][d]+R["000660.KS"][d])/2 <= -.03]
print("급락일", len(days))
T = []
for s in R:
    v = [R[s][d] for d in days if d in R[s]]; T.append((N[s], sum(v)/len(v)*100, sum(x < 0 for x in v), len(v), min(v)*100, *R[s]["_"]))
for t in sorted(T, key=lambda t: -t[1]): print(f"  {t[0]} 평균 {t[1]:+.2f}% 하락 {t[2]}/{t[3]} 최저 {t[4]:.1f}% 종가 {t[5]:,.0f} 9/30대비 {t[6]*100:+.1f}%")
json.dump(T, open(S / "data" / "crash.json","w",encoding="utf8"), ensure_ascii=False)
