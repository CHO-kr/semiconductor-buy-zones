"""구간별 기대수익, 도달 확률, 분할 매수 평균가, 배수·확률·방식 민감도, 유의 종목 가격 수준을 계산한다."""
from pathlib import Path
import json, os, sys, urllib.request, urllib.parse, datetime as dt, math, random
S = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]  # 저장소 폴더
ASOF = os.environ.get("ASOF") or dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date().isoformat()  # 기준일(한국)
P2 = int(dt.datetime.fromisoformat(ASOF + "T12:00:00+00:00").timestamp())  # 기준일 한국장까지, 미국장은 전날까지
IN = json.load(open(S / "scripts" / "inputs.json", encoding="utf8"))
UA = {"User-Agent": "Mozilla/5.0"}
def px(sym, p1="1704067200"):
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?period1={p1}&period2={P2}&interval=1d"
    for _ in range(3):
        try: r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60))["chart"]["result"][0]; break
        except Exception as e: err = e
    else: raise err
    off = r["meta"].get("gmtoffset", 0); q = r["indicators"]["quote"][0]
    return [((dt.datetime.fromtimestamp(t, dt.timezone.utc)+dt.timedelta(seconds=off)).date().isoformat(), h, l, c) for t, h, l, c in zip(r["timestamp"], q["high"], q["low"], q["close"]) if c and h and l]
def touch(c, levels, win, days=(21, 63), N=40000, block=5, seed=11):
    lr = [math.log(b/a) for a, b in zip(c[-win-1:-1], c[-win:])]; m = sum(lr)/len(lr); v = sum((x-m)**2 for x in lr)/len(lr)
    lr = [x-m-v/2 for x in lr]; rnd = random.Random(seed); out = {d: dict.fromkeys(levels, 0) for d in days}; c0 = c[-1]
    for _ in range(N):
        s = mn = 0.0; t = 0
        while t < max(days):
            i = rnd.randrange(len(lr)-block+1)
            for x in lr[i:i+block]:
                s += x; t += 1; mn = min(mn, s)
                if t in out:
                    for L in levels: out[t][L] += c0*math.exp(mn) <= L
                if t >= max(days): break
    return {d: {L: round(n/N*100) for L, n in o.items()} for d, o in out.items()}
def vals(k):
    E = k["eps_next"]; cut = [1 - c for c in IN["profit_cut"]]
    if k["method"] == "per": return [E * c * k["per"] for c in cut]
    bv = lambda c: k["bps_now"] + E * c * (1 - IN["payout"])
    return [E * cut[0] * k["per"], bv(cut[1]) * (k["pbr_avg"] + k["pbr_low"]) / 2, bv(cut[2]) * k["pbr_low"]]
WT = IN["weights"]
for s, k in IN["stocks"].items():
    n, v, zs, bps, eps = k["name"], vals(k), k["zones"], k.get("bps_now"), k["eps_next"]
    c = [x[3] for x in px(s)]; p = c[-1]; tops = [z[1] for z in zs]
    print(f"== {n} 현재 {p:,.2f}")
    t1, t2 = touch(c, tops, 126), touch(c, tops, 60)
    for z in zs:
        mid = sum(z)/2; ev = {k: sum(a*b for a, b in zip(v, w))/mid-1 for k, w in WT.items()}
        be = (mid-v[2])/(v[0]-v[2])
        print(f"  {z[0]:,}~{z[1]:,} 상단 {(z[1]/p-1)*100:+.0f}% 하단 {(z[0]/p-1)*100:+.0f}% | PER {z[0]/eps:.1f}~{z[1]/eps:.1f}" + (f" PBR26E {z[0]/bps:.2f}~{z[1]/bps:.2f}" if bps else "") +
              f" | 중간값 기대 기본 {ev['기본']*100:+.0f} 비관 {ev['비관']*100:+.0f} 낙관 {ev['낙관']*100:+.0f} | A {(v[0]/mid-1)*100:+.0f} B {(v[1]/mid-1)*100:+.0f} C {(v[2]/mid-1)*100:+.0f} | 도달 1개월 {t1[21][z[1]]}/{t2[21][z[1]]} 3개월 {t1[63][z[1]]}/{t2[63][z[1]]}")
    # 회차 가중 평단 (inputs.json 의 tranche, 각 구간 중간값)
    w = k["tranche"]; m = [sum(z)/2 for z in zs]
    avg = 1/sum(a/b for a, b in zip(w, m)); print(f"  3회 모두 체결 평단 {avg:,.1f}; C에서 {(v[2]/avg-1)*100:+.0f}%  A에서 {(v[0]/avg-1)*100:+.0f}%")
# 배수 민감도
print("민감도: 기본 확률에서 기대수익 35%가 되는 가격 (배수별)")
for k in IN["stocks"].values():
    q = IN["weights"]["기본"]
    print(k["name"], {m: round(sum(a*b for a, b in zip(vals({**k, "per": m}), q)) / 1.35, 1) for m in k["per_test"]})
# 확률과 계산 방식 민감도 (문서의 '가정을 바꾸면' 표)
print("민감도: 확률과 계산 방식을 바꿨을 때 구간 기준가 (1차 / 핵심 / 공포)와 inputs.json 가격 대비 기대값")
for k in IN["stocks"].values():
    case = [(f"확률 {w}", k, q) for w, q in WT.items()]
    if k["method"] != "per": case.append(("세 시나리오 모두 PER", {**k, "method": "per"}, WT["기본"]))
    case += [(f"하단 PBR {m}", {**k, "pbr_low": m}, WT["기본"]) for m in k.get("pbr_low_test", [])]
    for t, j, q in case:
        e = sum(a*b for a, b in zip(vals(j), q)); print(f"  {k['name']} {t}: " + " / ".join(f"{e/r:,.0f}" for r in (1.2, 1.35, 1.5)) + f" | 기대값 {e:,.0f} ({(e/k['price']-1)*100:+.0f}%)")
# 유의 종목 가격 수준
L = {"033780.KS":"KT&G","068270.KS":"셀트리온","207940.KS":"삼성바이오로직스","055550.KS":"신한지주","105560.KS":"KB금융","271560.KS":"오리온","000100.KS":"유한양행","030200.KS":"KT","XLV":"XLV","RSP":"RSP","XLP":"XLP","TSM":"TSMC","AVGO":"브로드컴","MU":"마이크론","META":"메타","AMZN":"아마존","MSFT":"마이크로소프트","GOOGL":"알파벳","064350.KS":"현대로템","267260.KS":"HD현대일렉트릭","042700.KS":"한미반도체","402340.KS":"SK스퀘어","CRWV":"코어위브","ORCL":"오라클"}
for s, n in L.items():
    try:
        r = px(s); c = [x[3] for x in r]; y = r[-252:]; hi = max(y, key=lambda x: x[3]); lo = min(y, key=lambda x: x[3])
        print(f"{n}: {c[-1]:,.2f} ({r[-1][0]}) | 52주 종가 고 {hi[3]:,.2f}({hi[0][5:]}) 저 {lo[3]:,.2f}({lo[0][5:]}) 고점대비 {(c[-1]/hi[3]-1)*100:+.0f}% | MA60 {sum(c[-60:])/60:,.2f} MA200 {sum(c[-200:])/200:,.2f}")
    except Exception as e: print(n, "FAIL", e)
