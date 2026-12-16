"""문서의 그래프를 다시 그려 docs/charts/ 에 저장한다. matplotlib 이 필요하다.

  python -X utf8 scripts/charts.py            01, 03~09 를 모두 그리기
  python -X utf8 scripts/charts.py 03 08      고른 것만 그리기

지금 가격, 적정가, 구간, 일정은 inputs.json 에서 읽고 과거 시세는 야후 파이낸스에서 받는다. 06 은 scen.py 를 먼저 돌려야 한다.
02(반값이 된 뒤의 성적)는 사례가 바뀔 때만 rows.py 의 값으로 따로 그린다.
제목에 들어가는 숫자도 계산해서 넣으므로, 그린 뒤에 문장이 맞는지 눈으로 확인한다.
"""
from pathlib import Path
import datetime as dt, json, math, os, sys, time, urllib.parse, urllib.request
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import FancyBboxPatch, Rectangle
from dashboard import vals
from technical import rsi, sma

S = Path(__file__).resolve().parents[1]; OUT = S / "docs" / "charts"; OUT.mkdir(parents=True, exist_ok=True)
IN = json.loads((S / "scripts" / "inputs.json").read_text(encoding="utf8")); ASOF = os.environ.get("ASOF") or IN["asof"]
have = {f.name for f in fm.fontManager.ttflist}
plt.rcParams["font.family"] = next((f for f in ("Pretendard", "Malgun Gothic", "Apple SD Gothic Neo", "NanumGothic", "Noto Sans CJK KR") if f in have), "sans-serif")
plt.rcParams["axes.unicode_minus"] = False; plt.rcParams["text.hinting"] = "no_hinting"
INK, SUB, GRID, BLUE, GRAY, BAND, CORE = "#1a1a19", "#52514e", "#e4e3de", "#2a78d6", "#c3c2b7", "#e3eef9", "#b5d0f2"
W = 672; KR = ("005930.KS", "000660.KS")

class Canvas:
    """화면 픽셀 좌표(왼쪽 위가 0,0)로 그리는 흰 판. 저장하면 가로 1344픽셀이 된다."""
    def __init__(s, h, title, sub):
        s.h = h; s.f = plt.figure(figsize=(W / 100, h / 100), dpi=200, facecolor="white"); s.a = s.f.add_axes([0, 0, 1, 1]); s.a.set_xlim(0, W); s.a.set_ylim(h, 0); s.a.axis("off")
        s.text(21, 25, title, 13.5, INK, True)
        for i, t in enumerate([sub] if isinstance(sub, str) else sub): s.text(21, 44 + i * 15, t, 10, SUB)
    def text(s, x, y, t, size=10.5, c=INK, bold=False, ha="left"): s.a.text(x, y, t, fontsize=size * .72, color=c, fontweight="bold" if bold else "normal", ha=ha, va="baseline")
    def line(s, xs, ys, c=INK, w=1.5, **k): s.a.plot(xs, ys, color=c, linewidth=w * .72, solid_joinstyle="round", solid_capstyle="round", **k)
    def rect(s, x0, y0, x1, y1, c, z=1): s.a.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, facecolor=c, edgecolor="none", zorder=z))
    def dot(s, x, y, c=INK, r=4, m="o"): s.a.plot([x], [y], m, color=c, markersize=r * 1.44, markeredgecolor="white", markeredgewidth=.8, zorder=6)
    def save(s, name): s.f.savefig(OUT / name, dpi=200, facecolor="white"); plt.close(s.f); print("그림", name)

def px(sym, p1="2025-03-01"):
    """[날짜, 종가]. 마지막 날은 inputs.json 의 가격으로 맞춘다."""
    a = int(dt.datetime.fromisoformat(p1 + "T00:00:00+00:00").timestamp()); b = int(dt.datetime.fromisoformat(ASOF + "T12:00:00+00:00").timestamp())
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?period1={a}&period2={b}&interval=1d"
    for i in range(3):
        try: r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=60))["chart"]["result"][0]; break
        except Exception as e: err = e; time.sleep(1 + i)
    else: raise err
    off = r["meta"].get("gmtoffset", 0); R = {(dt.datetime.fromtimestamp(t, dt.timezone.utc) + dt.timedelta(seconds=off)).date().isoformat(): c for t, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]) if c}
    if sym in KR: R[ASOF] = IN["stocks"][sym]["price"]
    return sorted(R.items())
D = {}
def daily(sym): return D.setdefault(sym, px(sym))
def money(sym, v, unit=True): return (f"{v:,.0f}" + ("원" if unit else "")) if sym in KR else f"${v:,.2f}".replace(".00", "")
def band(sym, z): return f"{z[0]:,}~{z[1]:,}" if sym in KR else f"${z[0]}~{z[1]}"
def when(sym):
    d = daily(sym)[-1][0]; t = f"{int(d[5:7])}/{int(d[8:])}"
    return f"{t}는 {IN['asof_time']} 장중" if sym in KR and IN.get("asof_time") else f"마지막 점은 {t} 종가"
pct = lambda x: f"{x * 100:+.0f}%"
X = lambda d, d0, d1, x0, x1: x0 + (dt.date.fromisoformat(d) - dt.date.fromisoformat(d0)).days / (dt.date.fromisoformat(d1) - dt.date.fromisoformat(d0)).days * (x1 - x0)

def overview():
    K = IN["stocks"]; gap = [round((1 - k["zones"][1][1] / k["price"]) * 100) for k in K.values()]
    c = Canvas(371, f"핵심 구간은 지금보다 삼성 {gap[0]}%, 하이닉스 {gap[1]}%, 엔비디아 {gap[2]}% 아래부터", ["지금 가격을 0으로 놓은 차이 · 진한 파랑이 핵심 구간, 연한 파랑은 1차(오른쪽)와 공포(왼쪽) 구간", "마름모는 이익이 예상대로일 때, 40% 적을 때, 70% 적을 때의 적정가"])
    x = lambda v: 348 + v * 342
    for v in (-.6, -.4, -.2, .2, .4, .6, .8): c.line([x(v)] * 2, [72, 332], GRID, 1); c.text(x(v), 349, pct(v), 10.5, SUB, ha="center")
    c.text(x(0), 349, "지금", 10.5, INK, ha="center")
    for i, (s, k) in enumerate(K.items()):
        y = 92 + i * 83; p = k["price"]; r = [[a / p - 1 for a in z] for z in k["zones"]]
        c.text(21, y + 10, k["name"], 12, INK, True); c.text(21, y + 27, money(s, p), 10.5, SUB)
        c.rect(x(r[2][0]), y, x(r[0][1]), y + 21, "#dbe8f9"); c.rect(x(r[1][0]), y, x(r[1][1]), y + 21, "#7fade6", 2)
        c.text(x(sum(r[1]) / 2), y - 5, f"{r[1][0] * 100:.0f} ~ {r[1][1] * 100:.0f}%", 10.5, INK, True, "center")
        for v, n in zip(vals(k), ("이익 유지", "40% 감소", "70% 감소")): c.dot(x(v / p - 1), y + 37, SUB, 4, "D"); c.text(x(v / p - 1), y + 54, f"{n} {pct(v / p - 1)}", 10.5, SUB, ha="center")
    c.line([x(0)] * 2, [72, 332], GRAY, 1.5, zorder=3); c.save("01-overview.png")

def price(sym, name, ticks, lo, hi):
    """한 종목의 주간 종가와 세 구간"""
    k = IN["stocks"][sym]; z = k["zones"]; p = k["price"]; R = [r for r in daily(sym) if r[0] >= (dt.date.fromisoformat(ASOF) - dt.timedelta(days=375)).isoformat()]
    wk = {}; pk = max(R, key=lambda r: r[1]); low = min((r for r in R if "2026-11-01" <= r[0] <= "2026-11-30"), key=lambda r: r[1])
    for r in R: wk[dt.date.fromisoformat(r[0]).isocalendar()[:2]] = r
    w = sorted(set(wk.values()) | {pk, low, R[-1]}); g = round((1 - z[1][1] / p) * 100); g1 = round((1 - z[0][1] / p) * 100)
    last = R[-1][1] <= min(r[1] for r in R if r[0] > pk[0])
    edge = abs(p / z[0][1] - 1) < .01  # 경계에서 1% 안이면 안팎을 단정하지 않는다
    t = f"{k['name']}는 1차 구간의 {'문턱' if edge else '안'}, 핵심 구간은 {g}% 더 아래" if edge or z[0][0] <= p <= z[0][1] else f"{k['name']}는 {g1}% 더 내려와야 1차 구간, {g}% 내려와야 핵심 구간"
    c = Canvas(357, t, f"주간 종가(고점과 11월 저점 포함), {'원' if sym in KR else '달러'} · 세로축은 비율 눈금 · {when(sym)}" + (" · 이번 하락의 최저" if last else ""))
    y = lambda v: 78 + (math.log(hi) - math.log(v)) / (math.log(hi) - math.log(lo)) * 240; x = lambda d: X(d, w[0][0], w[-1][0], 67, 489)
    for a, col in ((z[0], BAND), (z[1], CORE), (z[2], BAND)): c.rect(62, y(a[1]), 495, y(a[0]), col)
    for v, n in ticks: c.line([62, 495], [y(v)] * 2, GRID, 1, zorder=2); c.text(55, y(v) + 4, n, 10.5, SUB, ha="right")
    for d, n in (("2026-01-01", "26년 1월"), ("2026-04-01", "26년 4월"), ("2026-07-01", "26년 7월"), ("2026-10-01", "26년 10월")): c.text(x(d), 339, n, 10.5, SUB, ha="center")
    c.line([x(r[0]) for r in w], [y(r[1]) for r in w], INK, 1.6, zorder=5); c.dot(x(pk[0]), y(pk[1]), INK, 3.2); c.dot(x(low[0]), y(low[1]), SUB, 2.8); c.dot(x(w[-1][0]), y(p), BLUE, 4.4)
    c.text(x(pk[0]) + 8, y(pk[1]) - 2, f"고점 {money(sym, pk[1], False)}", 10.5, INK) if x(pk[0]) < 380 else c.text(x(pk[0]), y(pk[1]) - 8, f"고점 {money(sym, pk[1], False)}", 10.5, INK, ha="center")
    L = [[y(p) + 4, f"현재 {money(sym, p, False)}", 11.5, INK, True], *([(y(a[0]) + y(a[1])) / 2 + 4, f"{n} {band(sym, a)}", 10.5, INK, n == "핵심 구간"] for a, n in zip(z, ("1차 소액", "핵심 구간", "공포 구간")))]
    L.sort(key=lambda q: q[0])
    i = next(i for i, q in enumerate(L) if q[1].startswith("현재")); L.insert(i, [L[i][0] - 15, f"고점 대비 {pct(p / pk[1] - 1)}", 10, SUB, False])
    for a, b in zip(L[-2::-1], L[:0:-1]): a[0] = min(a[0], b[0] - 15)  # 글자가 겹치면 위로 민다
    for yy, n, sz, col, bd in L: c.text(506, yy, n, sz, col, bd)
    c.save(name)

def crash():
    t = sorted(json.loads((S / "data" / "crash.json").read_text(encoding="utf8")), key=lambda r: -r[1]); up = [r for r in t if r[1] > 0]; n = max(r[3] for r in t)
    c = Canvas(91 + len(t) * 18.5 + 8, f"반도체가 급락한 날에도 {['', '한', '두', '세', '네', '다섯', '여섯', '일곱', '여덟', '아홉', '열'][len(up)]} 종목은 평균으로 올랐다", f"삼성전자·SK하이닉스가 평균 3% 이상 내린 {n}일의 하루 평균 수익률, %"); x = lambda v: 495 + v * 39.5
    c.text(650, 65, "함께 내린 날", 10, SUB, ha="right")
    for i, r in enumerate(t):
        y = 79 + i * 18.5; pos = r[1] > 0; c.text(21, y + 10, r[0], 10.5, INK if pos else SUB, pos); c.rect(min(x(0), x(r[1])), y, max(x(0), x(r[1])), y + 11.5, BLUE if pos else GRAY)
        c.text(x(r[1]) + (5 if pos else -5), y + 10, f"{r[1]:+.1f}", 10.5, INK if pos else SUB, ha="left" if pos else "right"); c.text(650, y + 10, f"{r[2]}일", 10.5, SUB, ha="right")
    c.line([x(0)] * 2, [70, 83 + len(t) * 18.5], GRAY, 1, zorder=3); c.save("06-crash-days.png")

def calendar():
    E = [e for e in IN["events"] if e["sort"][:10] >= ASOF]; end = (dt.date.fromisoformat(E[-1]["sort"][:10]) + dt.timedelta(days=4)).isoformat(); x = lambda d: X(d, ASOF, end, 232, 532); key = next(e for e in E if "마이크론" in e["title"])
    c = Canvas(96 + len(E) * 29, f"첫 매수 판단은 {int(key['sort'][5:7])}월 {int(key['sort'][8:10])}일 마이크론 실적 다음", "한국 시간 기준 · 점선 막대는 날짜가 아직 공시되지 않은 일정"); bot = 80 + len(E) * 29
    for d in [ASOF, "2027-01-01", "2027-01-15", "2027-02-01", "2027-02-15"]: c.line([x(d)] * 2, [76, bot], GRID, 1); c.text(x(d), 69, f"{int(d[5:7])}/{int(d[8:])}", 10, SUB, ha="center")
    c.line([232, 532], [76, 76], GRAY, 1.2)
    for i, e in enumerate(E):
        y = 98 + i * 29; on = e is key; fix = "미확정" not in e["when"]; c.text(21, y + 4, e.get("short", e["title"]), 11, INK, on); u = x(e["sort"][:10])
        if fix: c.dot(u, y, BLUE if on else GRAY, 5, "D")
        else: c.a.add_patch(FancyBboxPatch((u - 8, y - 6), 16, 12, boxstyle="round,pad=0,rounding_size=3", facecolor="white", edgecolor="#9b9a90", linewidth=.8, linestyle=(0, (3, 2)), zorder=4))
        c.text(u + 13, y + 4, e["when"], 10.5, INK if on else SUB, on)
    c.save("07-calendar.png")

def technical():
    """세 종목의 일별 종가, 20일과 60일 평균, RSI"""
    N = 120; T = []
    for s, k in IN["stocks"].items():
        c0 = [r[1] for r in daily(s)]; T.append((s, k["name"], daily(s)[-N:], sma(c0, 20)[-N:], sma(c0, 60)[-N:], rsi(c0)[-N:]))
    under = [t for t in T if t[5][-1] <= 30]; below = sum(t[2][-1][1] < t[3][-1] for t in T)
    head = ("세 종목 모두 20일 평균 아래" if below == 3 else f"세 종목 중 {below}종목이 20일 평균 아래") + (", 과매도까지 간 것은 " + "·".join(t[1] for t in under) + ("뿐" if len(under) == 1 else "") if under else ", 과매도까지 간 종목은 없다")
    c = Canvas(372, head, "최근 120거래일 일별 종가와 평균 · 세로축은 비율 눈금 · 아래 칸은 RSI(14일), 30 이하가 과매도")
    c.line([21, 37], [64, 64], INK, 1.8); c.text(42, 68, "종가", 10, SUB); c.line([78, 94], [64, 64], BLUE, 1.8); c.text(99, 68, "20일 평균", 10, SUB); c.line([158, 174], [64, 64], "#9b9a90", 1.8); c.text(179, 68, "60일 평균", 10, SUB)
    for i, (s, n, r, m20, m60, rs) in enumerate(T):
        x0 = 21 + i * 217; x1 = x0 + 196; v = [q[1] for q in r]; every = v + [m for m in m20 + m60 if m]; hi, lo = max(every) * 1.03, min(every) * .95
        y = lambda p: 122 + (math.log(hi) - math.log(p)) / (math.log(hi) - math.log(lo)) * 130; x = lambda j: x0 + j / (len(r) - 1) * (x1 - x0 - 6); yr = lambda q: 284 + (80 - q) / 60 * 56
        c.text(x0, 96, n, 12, INK, True); c.text(x0, 112, f"{money(s, v[-1])} · 20일 평균보다 {(v[-1] / m20[-1] - 1) * 100:+.1f}%", 10, SUB)
        c.line([x0, x1], [252, 252], GRID, 1); xs = range(len(r))
        for m, col in ((m60, "#9b9a90"), (m20, BLUE)): c.line([x(j) for j in xs if m[j]], [y(m[j]) for j in xs if m[j]], col, 1.5, zorder=4)
        c.line([x(j) for j in xs], [y(q) for q in v], INK, 1.5, zorder=5); c.dot(x(len(r) - 1), y(v[-1]), INK, 3.4)
        for j in xs:
            if j and r[j][0][5:7] != r[j - 1][0][5:7] and int(r[j][0][5:7]) % 2 == 0: c.text(x(j), 266, f"{int(r[j][0][5:7])}월", 10, SUB, ha="center")
        c.rect(x0, yr(30), x1, yr(20), BAND); c.line([x0, x1], [yr(30)] * 2, GRAY, 1, zorder=2); c.line([x0, x1], [yr(70)] * 2, GRID, 1, zorder=2); c.text(x0, yr(70) - 3, "70", 9.5, SUB); c.text(x0 + 2, yr(30) + 10, "30", 9.5, SUB)
        c.line([x(j) for j in xs if rs[j]], [yr(max(20, min(80, rs[j]))) for j in xs if rs[j]], INK, 1.2, zorder=4); c.dot(x(len(r) - 1), yr(max(20, rs[-1])), INK, 3); c.text(x0, 358, f"RSI {rs[-1]:.1f}", 10.5, INK, rs[-1] <= 30)
    c.save("08-technical.png")

def picks():
    """고른 다섯 종목이 반도체 급락일에 어땠는지. 국내와 미국은 급락일이 달라 나눠 그린다."""
    r = {s: {b[0]: b[1] / a[1] - 1 for a, b in zip(daily(s), daily(s)[1:]) if "2026-06-15" <= b[0] < ASOF} for s in (*KR, "SOXX", *IN["picks"])}; a, b = (r[s] for s in KR); r["KR"] = {d: (a[d] + b[d]) / 2 for d in a if d in b}
    name = {w["symbol"]: w["name"] for w in IN["watch"]}; G = []
    for head, base, label, syms in (("국내", "KR", "삼성전자·SK하이닉스 평균", [s for s in IN["picks"] if s.endswith(".KS")]), ("미국", "SOXX", "반도체 ETF SOXX", [s for s in IN["picks"] if not s.endswith(".KS")])):
        days = [d for d, v in r[base].items() if v <= -.03]; row = lambda s, n: (n, sum(r[s][d] for d in days if d in r[s]) / sum(d in r[s] for d in days) * 100, sum(r[s].get(d, 0) < 0 for d in days), s == base)
        G.append((f"{head} 급락일 {len(days)}일", sorted((row(s, name[s]) for s in syms), key=lambda q: -q[1]) + [row(base, label)]))
    up = sum(q[1] > .05 for _, g in G for q in g); n = ["", "하나", "둘", "셋", "넷", "다섯"][up]
    c = Canvas(96 + sum(34 + 21 * len(g) for _, g in G), f"다섯 중 {n}은 반도체가 급락한 날에도 평균으로 올랐다", "급락일의 하루 평균 수익률, % · 6월 15일부터 · 급락일은 맨 아래 회색 줄이 3% 이상 내린 날"); x = lambda v: 520 + v * 38; y = 82
    c.text(650, 66, "내린 날", 10, SUB, ha="right")
    for head, g in G:
        c.text(21, y + 8, head, 10.5, SUB); y += 20; top = y
        for q, v, k, ref in g:
            pos = v > .05; c.text(21, y + 10, q, 11, SUB if ref else INK, not ref); c.rect(min(x(0), x(v)), y, max(x(0), x(v)), y + 12, BLUE if pos else GRAY if ref else "#8f8e84")
            c.text(x(v) + (5 if pos else -5), y + 10, f"{v:+.1f}" if abs(v) >= .05 else "0.0", 10.5, SUB if ref else INK, ha="left" if pos else "right"); c.text(650, y + 10, f"{k}일", 10.5, SUB, ha="right"); y += 21
        c.line([x(0)] * 2, [top - 4, y - 5], GRAY, 1, zorder=3); y += 14
    c.save("09-picks.png")

won = lambda *v: [(a * 10000, f"{a}만") for a in v]
JOB = {"01": overview, "03": lambda: price("005930.KS", "03-samsung.png", won(10, 15, 20, 25, 30, 35), 95000, 380000), "04": lambda: price("000660.KS", "04-skhynix.png", won(50, 75, 100, 150, 200, 300), 480000, 3150000),
       "05": lambda: price("NVDA", "05-nvidia.png", [(v, f"${v}") for v in (50, 75, 100, 150, 200, 250)], 48, 262), "06": crash, "07": calendar, "08": technical, "09": picks}
for j in sys.argv[1:] or JOB: JOB[j]()
