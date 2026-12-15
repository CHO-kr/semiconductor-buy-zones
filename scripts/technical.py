"""일별 시세에서 차트 지표를 계산한다. 이동평균, RSI, 거래량, 지지와 저항, 최근 수익률. dashboard.py 가 쓴다."""

def sma(c, n):
    out, s = [], 0.0
    for i, x in enumerate(c):
        s += x - (c[i - n] if i >= n else 0); out.append(s / n if i >= n - 1 else None)
    return out

def rsi(c, n=14):
    """와일더 방식 RSI"""
    out = [None] * len(c); g = l = 0.0
    for i in range(1, len(c)):
        d = c[i] - c[i - 1]; u, w = max(d, 0), max(-d, 0)
        if i <= n: g += u / n; l += w / n
        else: g, l = (g * (n - 1) + u) / n, (l * (n - 1) + w) / n
        if i >= n: out[i] = 100.0 if l == 0 else 100 - 100 / (1 + g / l)
    return out

def levels(rows, ma, vp, step, p):
    """가격 아래(지지)와 위(저항)에서 가까운 순으로 세 개씩. 1.2% 안에 몰린 근거는 하나로 묶는다."""
    L = []; add = lambda v, why: L.append((v, why)) if v else None
    for n, v in ma.items(): add(v, f"{n}일 평균")
    for n in (20, 60):
        w = rows[-n - 1:-1]; add(min(r[2] for r in w), f"{n}일 저가"); add(max(r[1] for r in w), f"{n}일 고가")
    r = rows[-121:]
    for i in range(5, len(r) - 5):  # 앞뒤 5일보다 높거나 낮은 고비
        s = r[i - 5:i + 6]
        if r[i][1] == max(x[1] for x in s): add(r[i][1], f"{int(r[i][0][5:7])}/{int(r[i][0][8:])} 고점")
        if r[i][2] == min(x[2] for x in s): add(r[i][2], f"{int(r[i][0][5:7])}/{int(r[i][0][8:])} 저점")
    if sum(v < p * .995 for v, _ in L) < 3:  # 1년 안에 아래쪽 근거가 모자라면 2년치에서 앞뒤 20일의 저점을 찾는다
        for i in range(20, len(rows) - 20):
            if rows[i][2] == min(x[2] for x in rows[i - 20:i + 21]): add(rows[i][2], f"{rows[i][0][2:4]}년 {int(rows[i][0][5:7])}월 저점")
    avg = sum(q for _, q in vp) / len(vp)
    for lo, q in vp:
        if q >= avg * 1.6: add(lo + step / 2, f"거래 집중 {q:.1f}%")
    out = []
    for side in (sorted((x for x in L if x[0] < p * .995), reverse=True), sorted(x for x in L if x[0] > p * 1.005)):
        g = []
        for v, why in side:
            if g and abs(v / g[-1][0] - 1) < .012:
                if why not in g[-1][1] and len(g[-1][1]) < 3: g[-1][1].append(why)
            elif len(g) < 3: g.append([v, [why]])
            else: break
        out.append([[round(v, 2), why, round((v / p - 1) * 100, 1)] for v, why in g])
    return out

def analyze(rows, vp, step, live):
    """rows: [날짜, 고가, 저가, 종가, 거래량]. live 면 마지막 날은 아직 거래 중이라 거래량을 하루 앞 날짜로 본다."""
    c = [r[3] for r in rows]; p = c[-1]; M = {n: sma(c, n) for n in (20, 60, 120, 200)}; R = rsi(c); ma = {n: m[-1] for n, m in M.items()}
    v = [r[4] for r in rows][:-1] if live or not rows[-1][4] else [r[4] for r in rows]
    tr = [max(b[1] - b[2], abs(b[1] - a[3]), abs(b[2] - a[3])) for a, b in zip(rows[-15:-1], rows[-14:])]
    cross = None; sign = 0
    for i in range(max(59, len(c) - 121), len(c)):  # 두 평균이 똑같은 날은 건너뛰고 부호가 바뀐 첫날을 잡는다
        d = M[20][i] - M[60][i]; s = (d > 0) - (d < 0)
        if s and sign and s != sign: cross = [rows[i][0], "위로" if s > 0 else "아래로"]
        sign = s or sign
    order = [ma[n] for n in (20, 60, 120, 200) if ma[n]]
    below, above = levels(rows, ma, vp, step, p); ret = lambda n: round((p / c[-1 - n] - 1) * 100, 1); w = rows[-60:]
    return dict(ma={str(n): [round(x, 2), round((p / x - 1) * 100, 1)] for n, x in ma.items() if x}, order="정배열" if order == sorted(order, reverse=True) else "역배열" if order == sorted(order) else "섞임", cross=cross,
                rsi=round(R[-1], 1), rsi_prev5=round(R[-6], 1), atr=[round(sum(tr) / 14, 2), round(sum(tr) / 14 / p * 100, 1)], vol=[rows[len(v) - 1][0], round(v[-1] / (sum(v[-21:-1]) / 20), 2)],
                ret={"5일": ret(5), "20일": ret(20), "60일": ret(60)}, low60=[min(w, key=lambda r: r[3])[0], min(r[3] for r in w)], high60=[max(w, key=lambda r: r[3])[0], max(r[3] for r in w)], support=below, resist=above), M, R
