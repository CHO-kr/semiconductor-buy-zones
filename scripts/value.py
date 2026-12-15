"""PBR 밴드, 마이크론 실적 다음 날 반응, 과거 -50% 뒤의 성적을 계산한다."""
from pathlib import Path
import json, os, sys, urllib.request, urllib.parse, datetime as dt, math, bisect
S = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]  # 저장소 폴더
ASOF = os.environ.get("ASOF") or dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date().isoformat()  # 기준일(한국)
P2 = int(dt.datetime.fromisoformat(ASOF + "T12:00:00+00:00").timestamp())  # 기준일 한국장까지, 미국장은 전날까지
UA = {"User-Agent": "Mozilla/5.0"}
def px(sym):
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?period1=946684800&period2={P2}&interval=1d"
    r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60))["chart"]["result"][0]
    off = r["meta"].get("gmtoffset", 0); q = r["indicators"]["quote"][0]
    return [((dt.datetime.fromtimestamp(t, dt.timezone.utc)+dt.timedelta(seconds=off)).date().isoformat(), o, c) for t, o, c in zip(r["timestamp"], q["open"], q["close"]) if c and o]
P = {k: px(k) for k in ("005930.KS", "000660.KS", "NVDA", "MU")}
P = {k: [x for x in v if x[0] < ASOF] for k, v in P.items()}

# 1) PBR 밴드: 확인된 BPS(연말·분기말)를 이어서 일별 근사
B = {"005930.KS": [("2022-12-31",50817),("2023-12-31",52002),("2024-12-31",57981),("2025-12-31",63997),("2026-03-31",71907),("2026-06-30",86052),("2026-09-30",92903),("2026-12-31",107836)],
     "000660.KS": [("2022-12-31",92004),("2023-12-31",77752),("2024-12-31",107256),("2025-12-31",171751),("2026-03-31",231952),("2026-06-30",368998),("2026-09-30",433826),("2026-12-31",562585)]}
o = lambda s: dt.date.fromisoformat(s).toordinal()
def interp(tab, d):
    xs = [o(a) for a, _ in tab]; i = min(max(bisect.bisect(xs, o(d)), 1), len(xs)-1)
    a, b = tab[i-1], tab[i]; w = (o(d)-o(a[0]))/(o(b[0])-o(a[0])); return a[1]+(b[1]-a[1])*w
pc = lambda v, p: sorted(v)[int(p*(len(v)-1))]
for k, t in B.items():
    v = [(d, c/interp(t, d)) for d, _, c in P[k] if d >= "2022-12-31"]
    z = [x for _, x in v]; lo = min(v, key=lambda x: x[1])
    print(k, "PBR 2023~ 최저", lo[0], f"{lo[1]:.2f}", "p10 %.2f p25 %.2f 중앙 %.2f p75 %.2f 최고 %.2f 지금 %.2f" % (pc(z,.1), pc(z,.25), pc(z,.5), pc(z,.75), max(z), z[-1]))
    # 바닥 가격은 연말 PBR 하나를 고르지 않고 가장 낮은 해와 일별 최저를 함께 본다
    ye = {d[:4]: round([c for x, _, c in P[k] if x <= d][-1]/b, 2) for d, b in t if d.endswith("-12-31") and d < ASOF}
    y = min(ye, key=ye.get); f = t[-1][1]
    print("   연말 PBR", " ".join(f"{a} {b:.2f}" for a, b in ye.items()), f"| {t[-1][0][:4]}년 말 예상 순자산 {f:,}원 기준 바닥: 연말 최저 {y}년 {ye[y]:.2f}배 {f*ye[y]:,.0f}원, 일별 최저 {lo[1]:.2f}배 {f*round(lo[1], 2):,.0f}원")

# 2) 마이크론 실적 다음 한국장 반응
MUd = "2026-09-30 2026-06-24 2026-03-18 2025-12-17 2025-09-23 2025-06-25 2025-03-20 2024-12-18 2024-09-25 2024-06-26 2024-03-20 2023-12-20 2023-09-27 2023-06-28 2023-03-28 2022-12-21 2022-09-29 2022-06-30 2022-03-29 2021-12-20 2021-09-28 2021-06-30 2021-03-31 2021-01-07".split()
def react(sym, d, nxt=True):
    r = P[sym]; i = bisect.bisect_right([x[0] for x in r], d)
    return None if i >= len(r) else ((r[i][0]), (r[i][1]/r[i-1][2]-1)*100, (r[i][2]/r[i-1][2]-1)*100, (r[min(i+20, len(r)-1)][2]/r[i][2]-1)*100)
print("\n마이크론 실적 → 다음날: MU종가 | 삼성 시가/종가/이후20일 | 하이닉스 시가/종가/이후20일")
R = []
for d in MUd:
    m, s, h = react("MU", d), react("005930.KS", d), react("000660.KS", d)
    R.append((d, m[2], *s[1:], *h[1:])); print(d, f"MU {m[2]:+.1f} | S {s[1]:+.1f}/{s[2]:+.1f}/{s[3]:+.1f} | H {h[1]:+.1f}/{h[2]:+.1f}/{h[3]:+.1f}")
for nm, i in (("MU",1),("삼성 종가",3),("하이닉스 종가",6)):
    a=[abs(r[i]) for r in R]; print(nm, f"절대변동 평균 {sum(a)/len(a):.1f}% 최대 {max(a):.1f}% 하락횟수 {sum(r[i]<0 for r in R)}/{len(R)}")
up=[r for r in R if r[6]>0]; dn=[r for r in R if r[6]<=0]
print("하이닉스 다음날 상승 후 20일 평균 %.1f (n=%d), 하락 후 20일 평균 %.1f (n=%d)" % (sum(r[7] for r in up)/len(up),len(up),sum(r[7] for r in dn)/len(dn),len(dn)))
json.dump(R, open(S / "data" / "mu_event.json","w"))

# 3) 과거 -50% 국면: 일시 매수 vs 3회 분할(0, 20, 40거래일)
# 고점은 최근 2년(504거래일) 최고 종가다. 사상 최고가로 재면 2000년 고점을 넘지 못한 종목의 뒤 하락(마이크론 2015년 등)이 빠진다.
LOOK = 504
def half(r, look):
    """고점 대비 -50%에 처음 닿은 날마다 (날짜, 추가하락, 일시 12개월, 분할 12개월). 새 고점이 나와야 다시 센다. look=None 이면 사상 최고가."""
    c=[x[2] for x in r]; out=[]; armed=True; top=0
    for i,x in enumerate(c):
        top=max(top,x); m=max(c[max(0,i+1-look):i+1]) if look else top
        if x>=m: armed=True
        if armed and x/m<=.5:
            armed=False
            if i+252<len(c): out.append((r[i][0], min(c[i:i+252])/x-1, c[i+252]/x-1, sum(c[i+252]/c[i+j] for j in (0,20,40))/3-1))
    return out
print("\n최근 2년 고점 대비 -50% 첫 도달 후: 최대 추가하락, 일시매수 12개월, 3분할 12개월")
X = {**P, **{k: [x for x in px(k) if x[0] < ASOF] for k in ("AMD","AVGO","TSM","ASML","LRCX","AMAT","INTC","WDC","009150.KS","QCOM","TXN")}}
tot=[(k,*e) for k, r in X.items() for e in half(r, LOOK)]
for k,d,dd,a,b in tot: print(f"  {k} {d} 추가하락 {dd*100:.0f}% 일시 {a*100:+.0f}% 분할 {b*100:+.0f}%")
n=len(tot); med=lambda v: sorted(v)[len(v)//2]
print(f"n={n} 추가하락 중앙 {med([t[2] for t in tot])*100:.0f}% | 12개월 중앙 일시 {med([t[3] for t in tot])*100:.0f}% 분할 {med([t[4] for t in tot])*100:.0f}% | 손실비율 일시 {sum(t[3]<0 for t in tot)}/{n} 분할 {sum(t[4]<0 for t in tot)}/{n} | 최악 일시 {min(t[3] for t in tot)*100:.0f}% 분할 {min(t[4] for t in tot)*100:.0f}% | 분할이 나은 횟수 {sum(t[4]>t[3] for t in tot)}/{n}")
post=[t for t in tot if t[1]>="2010"]; n=len(post)
print(f"2010년 이후 n={n} 추가하락 중앙 {med([t[2] for t in post])*100:.0f}% 12개월 중앙 일시 {med([t[3] for t in post])*100:.0f}% 분할 {med([t[4] for t in post])*100:.0f}% 손실 일시 {sum(t[3]<0 for t in post)}/{n}")
MEM=("005930.KS","000660.KS","MU")
print("고점을 재는 기간별 1년 손실 횟수 (전체 | 2010년 이후 | 삼성·하이닉스·마이크론)")
for nm, look in (("2년",504),("3년",756),("사상 최고가",None)):
    e=[(k,*x) for k, r in X.items() for x in half(r, look)]
    print(f"  {nm}: " + " | ".join(f"{sum(t[3]<0 for t in g)}/{len(g)}" for g in (e, [t for t in e if t[1]>="2010"], [t for t in e if t[0] in MEM])))
json.dump(tot, open(S / "data" / "dd50.json","w"))
