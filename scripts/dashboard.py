"""시세, 지수, 이익 예상치, 공시, 뉴스 목록을 새로 받아 data/dashboard.html 을 만든다. 예약작업이 하루 두 번 돌린다.

  python -X utf8 scripts/dashboard.py                        새로 받아 만들기
  python -X utf8 scripts/dashboard.py --build                마지막으로 받은 값으로 화면만 다시 만들기
  python -X utf8 scripts/dashboard.py --brief 파일            분석 글(시황, 뉴스, 차트 분석)을 검사해 싣고 화면 다시 만들기
  python -X utf8 scripts/dashboard.py --note 제목 내용 주소   메모를 더하고 화면 다시 만들기

분석 글을 쓰는 순서는 dashboard-update.md 에 있다. 글의 재료는 data/dashboard_facts.json 에 모인다.
구간은 inputs.json 의 zones 그대로 쓰고, 새 예상치로 계산한 기준가를 옆에 보여 준다. 구간을 스스로 바꾸지 않는다.
"""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import datetime as dt, email.utils, html, json, math, random, re, subprocess, sys, time, urllib.parse, urllib.request
from brief import check
from filings import recent
from technical import analyze

S = Path(__file__).resolve().parents[1]; DATA = S / "data"; DATA.mkdir(exist_ok=True)
LAST, HIST, NOTES, FACTS, BRIEFS, OUT = (DATA / n for n in ("dashboard_last.json", "dashboard_history.json", "dashboard_notes.json", "dashboard_facts.json", "dashboard_briefs.json", "dashboard.html"))
IN = json.loads((S / "scripts" / "inputs.json").read_text(encoding="utf8")); WT = IN["weights"]
KST = dt.timezone(dt.timedelta(hours=9)); NOW = dt.datetime.now(KST); TODAY = NOW.date().isoformat()
SCHEDULE = ["09:00", "14:30"]  # 예약작업 시각. 화면의 다음 갱신 안내에만 쓴다
ZONE = ["1차 구간", "핵심 구간", "공포 구간"]
WARN = []

def load(p, default):
    try: return json.loads(p.read_text(encoding="utf8"))
    except (OSError, ValueError): return default
def save(p, x, **k):
    t = p.with_suffix(p.suffix + ".tmp"); t.write_text(json.dumps(x, ensure_ascii=False, **k), encoding="utf8"); t.replace(p)
def get(u):
    for i in range(3):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=40).read().decode("utf8", "replace")
        except Exception as e: err = e; time.sleep(1 + 2 * i)
    raise err
def attempt(label, fn, old=None):
    """받지 못하면 마지막 값을 쓰고 화면에 알린다."""
    try: return fn()
    except Exception as e: WARN.append(f"{label}: 새로 받지 못함" + ("" if old is None else ", 지난번 값을 씀")); print("실패", label, repr(e)[:200]); return old

# ---------- 받기 ----------
num = lambda s: float(str(s).replace(",", "").replace("+", ""))
def chart(sym, days=400):
    p2 = int(time.time()); p1 = p2 - days * 86400
    r = json.loads(get(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?period1={p1}&period2={p2}&interval=1d"))["chart"]["result"][0]
    off, q = r["meta"].get("gmtoffset", 0), r["indicators"]["quote"][0]
    day = lambda t: (dt.datetime.fromtimestamp(t, dt.timezone.utc) + dt.timedelta(seconds=off)).date().isoformat()
    rows = {day(t): [day(t), h, l, c, v or 0] for t, h, l, c, v in zip(r["timestamp"], q["high"], q["low"], q["close"], q["volume"]) if c and h and l}
    return r["meta"], list(rows.values())
def today_meta(sym):
    """현재가와 전일 종가(previousClose). 일봉은 전날 값이 비거나 틀리게 오는 날이 있어 전일 대비를 일봉으로 계산하지 않는다."""
    m = json.loads(get(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?range=1d&interval=5m"))["chart"]["result"][0]["meta"]
    if not m.get("previousClose"): raise ValueError(f"{sym} 전일 종가가 없음")
    return m
def closes(rows, day, prev):
    """day 앞날까지의 종가. 마지막 값이 전일 종가와 다르면, 전날이 빠졌을 때는 더하고 틀렸을 때는 바꾼다."""
    h = [(r[0], r[3]) for r in rows if r[0] < day]; d = dt.date.fromisoformat(day); d -= dt.timedelta(days={0: 3, 6: 2}.get(d.weekday(), 1))
    if abs(h[-1][1] / prev - 1) > .0005:
        if h[-1][0] >= d.isoformat(): h.pop()
        h.append((d.isoformat(), prev))
    return [c for _, c in h]
def quote(sym):
    """현재가, 전일 대비 %, 시각, 장 상태. 국내는 네이버, 미국은 야후."""
    if sym.endswith(".KS"):
        d = json.loads(get(f"https://m.stock.naver.com/api/stock/{sym[:6]}/basic"))
        return dict(price=num(d["closePrice"]), chg=num(d["fluctuationsRatio"]), at=d["localTradedAt"], open=d["marketStatus"] == "OPEN")
    m = today_meta(sym); p, prev = m["regularMarketPrice"], m["previousClose"]; at = dt.datetime.fromtimestamp(m["regularMarketTime"], KST)
    end = m["currentTradingPeriod"]["regular"]["end"]
    return dict(price=p, chg=(p / prev - 1) * 100, at=at.isoformat(), open=m["currentTradingPeriod"]["regular"]["start"] <= time.time() < end)
def future(today=NOW.date()):
    """나스닥100 선물의 이번 월물. NQ=F 는 월물이 바뀌는 날 다른 월물과 견줘 등락률이 부풀려진다."""
    for y, m, c in [(today.year + (m < today.month), m, c) for m, c in ((3, "H"), (6, "M"), (9, "U"), (12, "Z"))]:
        third = dt.date(y, m, 15) + dt.timedelta(days=(4 - dt.date(y, m, 15).weekday()) % 7)  # 만기는 셋째 금요일
        if (third - today).days > 4: yield third, f"NQ{c}{y % 100}.CME"
INDEX = [("KOSPI", "^KS11", "코스피"), ("KOSDAQ", "^KQ11", "코스닥"), (None, "^GSPC", "S&P 500"), (None, "^IXIC", "나스닥"), (None, "^SOX", "필라델피아 반도체"), (None, min(future())[1], "나스닥100 선물"), (None, "^VIX", "변동성지수 VIX"), (None, "KRW=X", "원/달러"), (None, "^TNX", "미국 10년 금리")]
def index(nv, sym, name):
    """지수 하나: 지금 값, 전일 대비, 한 달 변화, 최근 60일 선"""
    _, rows = chart(sym, 100)
    if nv:
        d = json.loads(get(f"https://m.stock.naver.com/api/index/{nv}/basic")); p, at, live = num(d["closePrice"]), d["localTradedAt"], d["marketStatus"] == "OPEN"; prev = p - num(d["compareToPreviousClosePrice"]); local = at[:10]
    else:
        m = today_meta(sym); p, prev, live = m["regularMarketPrice"], m["previousClose"], None; at = dt.datetime.fromtimestamp(m["regularMarketTime"], KST).isoformat()
        night = 6 * 3600 if sym.endswith(".CME") else 0  # 선물은 현지 18시부터 다음 거래일이다
        local = (dt.datetime.fromtimestamp(m["regularMarketTime"], dt.timezone.utc) + dt.timedelta(seconds=m.get("gmtoffset", 0) + night)).date().isoformat()
    c = closes(rows, local, prev) + [p]
    rate = sym == "^TNX"; diff = lambda a: round(p - a, 2) if rate else round((p / a - 1) * 100, 2)
    return dict(name=name, value=round(p, 2), chg=diff(c[-2]), month=diff(c[-22]), unit="%p" if rate else "%", at=at, open=live, spark=[round(x, 2) for x in c[-60:]])
def money_flow():
    """코스피 투자자별 순매수(억원)"""
    d = json.loads(get("https://m.stock.naver.com/api/index/KOSPI/integration"))["dealTrendInfo"]
    return dict(date=f"{d['bizdate'][:4]}-{d['bizdate'][4:6]}-{d['bizdate'][6:]}", foreign=num(d["foreignValue"]), inst=num(d["institutionalValue"]), person=num(d["personalValue"]))
def headlines():
    """최근 36시간 기사 목록. 분석 글을 쓸 때 고를 후보이고 화면에는 나오지 않는다."""
    out = []; since = NOW - dt.timedelta(hours=36); clean = lambda s: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()
    def add(tag, when, src, title, body, url):
        if when >= since and not any(o["title"] == title for o in out): out.append(dict(tag=tag, at=when.astimezone(KST).strftime("%Y-%m-%d %H:%M"), source=src, title=clean(title), body=clean(body)[:110], url=url))
    kst = lambda s: dt.datetime.strptime(s[:12], "%Y%m%d%H%M").replace(tzinfo=KST); art = "https://n.news.naver.com/mnews/article/"
    def naver(code, name):
        for g in json.loads(get(f"https://m.stock.naver.com/api/news/stock/{code}?pageSize=20&page=1")):
            x = g["items"][0]; add(name, kst(x["datetime"]), x["officeName"], x["titleFull"], x["body"], f"{art}{x['officeId']}/{x['articleId']}")
    def main():
        for x in json.loads(get("https://m.stock.naver.com/api/news/list?category=mainnews&pageSize=40&page=1")): add("주요", kst(x["dt"]), x["ohnm"], x["tit"], x["subcontent"], f"{art}{x['oid']}/{x['aid']}")
    def nvda():
        for x in json.loads(get("https://api.stock.naver.com/news/worldStock/NVDA.O?pageSize=20&page=1")): add("엔비디아", kst(x["dt"]), x["ohnm"], x["tit"], x["subcontent"], "")
    def yahoo(s):
        for m in re.findall(r"<item>(.*?)</item>", get(f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={s}&region=US&lang=en-US"), re.S):
            f = lambda k: (re.search(rf"<{k}[^>]*>(.*?)</{k}>", m, re.S) or [None, ""])[1]; add(s, email.utils.parsedate_to_datetime(f("pubDate")), "Yahoo Finance", f("title"), f("description"), html.unescape(f("link")).split("?.tsrc")[0])
    for label, fn in (("삼성전자 뉴스", lambda: naver("005930", "삼성전자")), ("SK하이닉스 뉴스", lambda: naver("000660", "SK하이닉스")), ("주요 뉴스", main), ("엔비디아 뉴스", nvda), ("미국 뉴스", lambda: [yahoo(s) for s in ("NVDA", "MU")])): attempt(label, fn)
    cap = {"주요": 30, "NVDA": 10, "MU": 8}; n = {}; keep = []
    for o in sorted(out, key=lambda o: o["at"], reverse=True):
        n[o["tag"]] = n.get(o["tag"], 0) + 1
        if n[o["tag"]] <= cap.get(o["tag"], 14): keep.append(o)
    return keep
def estimate_kr(code):
    t = get(f"https://wcomp.fnguide.com/CompanyInfo/Consensus?cmp_cd={code}"); i = t.index("perforTrend: ") + len("perforTrend: ")
    d, _ = json.JSONDecoder().raw_decode(t[i:]); col = {h["YYMM"]: h["CD"] for h in d["header"]}; row = {r["NAME"].strip(): r for r in d["data"]}
    return dict(eps=float(row["EPS"][col["2027/12"]]), bps=float(row["BPS"][col["2026/12"]]), trend=[])
def estimate_nvda():
    t = get("https://finance.yahoo.com/quote/NVDA/analysis/")
    for m in re.finditer(r'<script type="application/json"[^>]*data-url="[^"]*earningsTrend[^"]*"[^>]*>(.*?)</script>', t, re.S):
        body = json.loads(json.loads(m.group(1))["body"])
        for x in body["quoteSummary"]["result"][0].get("earningsTrend", {}).get("trend", []):
            if x.get("endDate", "")[:7] == "2028-01":  # 2028 회계연도
                g = x["epsTrend"]; ago = (("90daysAgo", 90), ("60daysAgo", 60), ("30daysAgo", 30), ("7daysAgo", 7), ("current", 0))
                return dict(eps=x["earningsEstimate"]["avg"]["raw"], bps=None, trend=[[(NOW.date() - dt.timedelta(days=n)).isoformat(), g[k]["raw"]] for k, n in ago if g.get(k, {}).get("raw")])
    raise ValueError("2028 회계연도 예상치를 찾지 못함")
def quarter_bps(code):
    d = json.loads(get(f"https://m.stock.naver.com/api/stock/{code}/finance/quarter"))["financeInfo"]; row = next(r for r in d["rowList"] if r["title"] == "BPS")["columns"]
    k = [t["key"] for t in d["trTitleList"] if t["isConsensus"] == "N" and num(row[t["key"]]["value"] if row[t["key"]]["value"] not in ("-", None) else 0) > 0][-1]
    return [f"{k[:4]}년 {int(k[4:])}월 말", num(row[k]["value"])]
def flow(code):
    d = json.loads(get(f"https://m.stock.naver.com/api/stock/{code}/trend?pageSize=20"))
    return [[f"{x['bizdate'][:4]}-{x['bizdate'][4:6]}-{x['bizdate'][6:]}", num(x["foreignerPureBuyQuant"]), num(x["organPureBuyQuant"])] for x in reversed(d)]
KRFLAG = re.compile("정정|유상증자|감자|영업정지|횡령|배임|불성실|자기주식|실적|배당|소송|대표이사|합병|분할|취득결정")
def notice_kr(code, name):
    d = json.loads(get(f"https://m.stock.naver.com/api/stock/{code}/disclosure?page=1&pageSize=20")); out = []; since = (NOW.date() - dt.timedelta(days=30)).isoformat()
    for x in d:
        t = re.sub(r"^\S+\(주\)\s*", "", x["title"]).strip()
        if x["datetime"][:10] >= since: out.append(dict(id=str(x["disclosureId"]), date=x["datetime"][:10], who=name, title=t, flag=bool(KRFLAG.search(t)) and "기준가격 안내" not in t, url=f"https://m.stock.naver.com/domestic/stock/{code}/notice/{x['disclosureId']}"))
    return out

# ---------- 계산 (scen.py, final.py 와 같은 식) ----------
def vals(k):
    E = k["eps_next"]; cut = [1 - c for c in IN["profit_cut"]]
    if k["method"] == "per": return [E * c * k["per"] for c in cut]
    bv = lambda c: k["bps_now"] + E * c * (1 - IN["payout"])
    return [E * cut[0] * k["per"], bv(cut[1]) * (k["pbr_avg"] + k["pbr_low"]) / 2, bv(cut[2]) * k["pbr_low"]]
mean = lambda v, q: sum(a * b for a, b in zip(v, q))
def touch(c, levels, win, days=63, N=8000, block=5, seed=11):
    lr = [math.log(b / a) for a, b in zip(c[-win-1:-1], c[-win:])]; m = sum(lr) / len(lr); v = sum((x - m) ** 2 for x in lr) / len(lr)
    lr = [x - m - v / 2 for x in lr]; rnd = random.Random(seed); n = [0] * len(levels); need = [math.log(L / c[-1]) for L in levels]
    for _ in range(N):
        s = mn = 0.0; t = 0
        while t < days:
            i = rnd.randrange(len(lr) - block + 1)
            for x in lr[i:i+block]:
                s += x; t += 1; mn = min(mn, s)
                if t >= days: break
        for j, L in enumerate(need): n[j] += mn <= L
    return [round(x / N * 100) for x in n]
def state(p, zones):
    """-1 구간 위, 0~2 구간 안, 3 공포 구간 아래"""
    return -1 if p > zones[0][1] else next((i for i, z in enumerate(zones) if p >= z[0]), 3)

def stock(sym, k, old):
    name, kr = k["name"], sym.endswith(".KS"); code = sym[:6]; o = old or {}
    _, rows = attempt(name + " 일별 시세", lambda: chart(sym, 800), (None, None)); q = attempt(name + " 현재가", lambda: quote(sym), o.get("quote"))
    if rows is None or q is None:
        if not old: raise SystemExit(f"{name} 시세를 받지 못해 화면을 만들 수 없다")
        return old
    day = q["at"][:10] if kr else rows[-1][0]  # 미국은 현지 날짜
    if rows[-1][0] == day: rows[-1] = [day, max(rows[-1][1], q["price"]), min(rows[-1][2], q["price"]), q["price"], rows[-1][4]]
    elif kr and rows[-1][0] < day: rows.append([day, q["price"], q["price"], q["price"], 0])
    p = q["price"]; c = [r[3] for r in rows]; y = rows[-252:]; peak = max(y, key=lambda r: r[3])
    est = attempt(name + " 이익 예상치", lambda: estimate_kr(code) if kr else estimate_nvda(), o.get("est")) or dict(eps=k["eps_next"], bps=k.get("bps_now"), trend=[])
    live = {**k, "price": p, "eps_next": est["eps"], **({"bps_now": est["bps"]} if est["bps"] else {})}
    v = vals(live); ev = mean(v, WT["기본"]); ev0 = mean(vals(k), WT["기본"]); w = WT["기본"]; low = (v[1] * w[1] + v[2] * w[2]) / (w[1] + w[2])
    case = [(f"{n} 확률 ({'/'.join(str(round(x * 100)) for x in WT[n])}%)", live, WT[n]) for n in ("기본", "비관", "낙관")]
    if k["method"] != "per": case.append(("세 시나리오 모두 이익의 배수로", {**live, "method": "per"}, w))
    case += [(f"하단 PBR {m}배", {**live, "pbr_low": m}, w) for m in k.get("pbr_low_test", [])]
    step = {"005930.KS": 10000, "000660.KS": 50000}.get(sym, 5); b = {}
    for d, h, l, _, vol in y:
        lo, hi = int(l // step), int(h // step)
        for i in range(lo, hi + 1): b[i] = b.get(i, 0) + vol / (hi - lo + 1)
    tot = sum(b.values()) or 1; tops = [z[1] for z in k["zones"]]; t1, t2 = touch(c, tops, 126), touch(c, tops, 60)
    vp = [[i * step, round(x / tot * 100, 2)] for i, x in sorted(b.items())]; tech, M, R = analyze(rows, vp, step, q["open"]); rd = lambda x, n=2: None if x is None else round(x, n); k0 = len(rows) - len(y)
    bq = attempt(name + " 분기 순자산", lambda: quarter_bps(code), o.get("bq")) if kr else None
    return dict(name=name, kr=kr, quote=q, day=day, rows=[[r[0], round(r[3], 2), r[4], rd(M[20][k0 + i]), rd(M[60][k0 + i]), rd(R[k0 + i], 1)] for i, r in enumerate(y)], peak=[peak[0], peak[3]], vp=vp, vpStep=step, tech=tech,
                zones=k["zones"], state=state(p, k["zones"]), doc=dict(price=k["price"], eps=k["eps_next"], bps=k.get("bps_now")), est=est, vals=v, ev=ev, weights=w, implied=round((p - low) / (v[0] - low) * 100),
                tops=[ev / r for r in (1.2, 1.35, 1.5)], drift=(ev / ev0 - 1) * 100, sens=[[t, mean(vals(j), x) / 1.35, (mean(vals(j), x) / p - 1) * 100] for t, j, x in case],
                touch=[[min(a, z), max(a, z)] for a, z in zip(t1, t2)], flow=attempt(name + " 수급", lambda: flow(code), o.get("flow")) if kr else None, bq=bq, per=p / est["eps"], pbr=p / bq[1] if bq else None, stop=k["stop"])

def history():
    """value.py 의 -50% 사례. 7일이 지나면 다시 계산한다."""
    f = DATA / "dd50.json"
    if not f.exists() or time.time() - f.stat().st_mtime > 7 * 86400: subprocess.run([sys.executable, "-X", "utf8", str(S / "scripts" / "value.py")], check=True, capture_output=True, timeout=300)
    N = {"005930.KS": "삼성전자", "000660.KS": "SK하이닉스", "NVDA": "엔비디아", "MU": "마이크론", "TSM": "TSMC", "009150.KS": "삼성전기", "AVGO": "브로드컴", "LRCX": "램리서치", "AMAT": "어플라이드", "INTC": "인텔", "WDC": "웨스턴디지털", "QCOM": "퀄컴", "TXN": "TI"}
    return [[N.get(t[0], t[0]), t[1], round(t[2] * 100, 1), round(t[3] * 100, 1), t[0] in ("005930.KS", "000660.KS", "MU")] for t in json.loads(f.read_text())]

def changes(new, old_hist):
    """지난 갱신 뒤 달라진 것. 첫 실행은 문서의 기준 가격과 비교한다."""
    out = []; label = lambda i: "구간 밖" if i < 0 else "공포 구간 아래" if i > 2 else ZONE[i]
    for s, x in new["stocks"].items():
        h = old_hist[-1]["s"].get(s) if old_hist else None; k = IN["stocks"][s]
        prev = h["state"] if h else state(k["price"], k["zones"]); eps = h["eps"] if h else k["eps_next"]
        if prev != x["state"]: out.append(dict(kind="zone", text=f"{x['name']}: {label(prev)} → {label(x['state'])}"))
        for n in ("20", "60"):
            if h and n in h.get("ma", {}) and (x["tech"]["ma"][n][1] > 0) != h["ma"][n]: out.append(dict(kind="tech", text=f"{x['name']}: 주가가 {n}일 평균 {'위로 올라섬' if x['tech']['ma'][n][1] > 0 else '아래로 내려감'}"))
        if x["tech"]["low60"][0] == x["day"] and (not h or h.get("low60") != x["day"]): out.append(dict(kind="tech", text=f"{x['name']}: 최근 60거래일 가운데 가장 낮은 가격"))
        if abs(x["est"]["eps"] / eps - 1) >= .01: out.append(dict(kind="est", text=f"{x['name']}: 예상 주당순이익이 {(x['est']['eps'] / eps - 1) * 100:+.1f}% 바뀜"))
        if abs(x["drift"]) >= 3: out.append(dict(kind="est", text=f"{x['name']}: 새 예상치로 계산한 기준가가 문서보다 {x['drift']:+.1f}% 움직임. 구간을 다시 정할 때"))
    seen = set(old_hist[-1].get("filings", [])) if old_hist else None
    for f in new["filings"]:
        if f["flag"] and seen is not None and f["id"] not in seen: out.append(dict(kind="file", text=f"{f['who']} 공시: {f['title']}", url=f["url"], id=f["id"]))
    return out

def collect():
    old = load(LAST, {}); hist = load(HIST, []); os_ = old.get("stocks", {})
    with ThreadPoolExecutor(8) as ex:
        st = {s: ex.submit(stock, s, k, os_.get(s)) for s, k in IN["stocks"].items()}; prev = {w["symbol"]: w.get("quote") for w in old.get("watch", [])}
        wq = {w["symbol"]: ex.submit(attempt, w["name"] + " 현재가", lambda w=w: quote(w["symbol"]), prev.get(w["symbol"])) for w in IN["watch"]}
        sec = ex.submit(attempt, "엔비디아 공시", lambda: [dict(f, who="엔비디아") for f in recent(TODAY, 60)], [f for f in old.get("filings", []) if f["who"] == "엔비디아"])
        kr = [ex.submit(attempt, n + " 공시", lambda c=c, n=n: notice_kr(c, n), [f for f in old.get("filings", []) if f["who"] == n]) for c, n in (("005930", "삼성전자"), ("000660", "SK하이닉스"))]
        half = ex.submit(attempt, "과거 사례", history, old.get("half")); was = {i["name"]: i for i in old.get("index", [])}
        idx = [ex.submit(attempt, n, lambda a=(v, s, n): index(*a), was.get(n)) for v, s, n in INDEX]; deal = ex.submit(attempt, "코스피 수급", money_flow, old.get("deal")); news = ex.submit(headlines)
        D = dict(at=NOW.isoformat(timespec="seconds"), schedule=SCHEDULE, stocks={s: f.result() for s, f in st.items()}, watch=[dict(w, quote=wq[w["symbol"]].result()) for w in IN["watch"]],
                 events=IN["events"], filings=sorted(sec.result() + [f for x in kr for f in x.result()], key=lambda f: f["date"], reverse=True), half=half.result(), index=[f.result() for f in idx if f.result()], deal=deal.result())
        cand = news.result()
    D["changes"] = changes(D, hist); D["warn"] = WARN
    hist.append(dict(at=D["at"], s={s: dict(price=x["quote"]["price"], state=x["state"], eps=x["est"]["eps"], bps=x["est"]["bps"], ev=round(x["ev"], 2), ma={n: x["tech"]["ma"][n][1] > 0 for n in ("20", "60")}, low60=x["tech"]["low60"][0]) for s, x in D["stocks"].items()}, filings=[f["id"] for f in D["filings"]]))
    save(HIST, hist[-1500:]); save(LAST, D); save(FACTS, facts(D, cand), indent=1); return D

def session(sym, q):
    """국내 정규장은 09:00~15:30. 그 밖의 거래는 정규장 종가와 다르다."""
    if not q["open"]: return "장 마감"
    return "정규장 거래 중" if not sym.endswith(".KS") or "09:00" <= q["at"][11:16] < "15:30" else "정규장 밖 거래. 정규장 종가와 다를 수 있다"

def facts(D, cand):
    """분석 글의 재료. 화면용 자료에서 긴 시계열을 빼고 모은다."""
    st = {}
    for s, x in D["stocks"].items():
        p = x["quote"]["price"]; z = x["zones"]
        st[s] = dict(name=x["name"], price=p, chg=round(x["quote"]["chg"], 2), at=x["quote"]["at"], trading_now=x["quote"]["open"], session=session(s, x["quote"]), last_closes=[[r[0], r[1]] for r in x["rows"][-6:]], position="구간 밖" if x["state"] < 0 else "공포 구간 아래" if x["state"] > 2 else ZONE[x["state"]],
                     zones={n: dict(range=a, gap_to_top=round((a[1] / p - 1) * 100, 1), gap_to_bottom=round((a[0] / p - 1) * 100, 1)) for n, a in zip(ZONE, z)}, scenario=dict(zip("ABC", (round(v, 2) for v in x["vals"])), average=round(x["ev"], 2)), peak=x["peak"], from_peak=round((p / x["peak"][1] - 1) * 100, 1),
                     technical=x["tech"], per=round(x["per"], 2), pbr=x["pbr"] and round(x["pbr"], 2), flow_20d=x["flow"] and dict(foreign=sum(r[1] for r in x["flow"]), institution=sum(r[2] for r in x["flow"]), last=x["flow"][-3:]))
    old = load(BRIEFS, [])
    return dict(at=D["at"], stocks=st, index=[{k: v for k, v in i.items() if k != "spark"} for i in D["index"]], kospi_flow_100m_won=D["deal"], watch=[dict(name=w["name"], price=w["quote"] and w["quote"]["price"], chg=w["quote"] and round(w["quote"]["chg"], 2), zone=[w["lo"], w["hi"]]) for w in D["watch"]],
                changes=[c["text"] for c in D["changes"]], warn=D["warn"], events=[e for e in D["events"] if e["sort"] >= NOW.strftime("%Y-%m-%dT%H:%M")][:5], filings=D["filings"][:10], previous_brief=old[-1] if old else None, headline_candidates=cand)

def build(D):
    hist = load(HIST, [])
    for s, x in D["stocks"].items():  # 예상치 기록: 하루 한 점
        day = {h["at"][:10]: h["s"][s]["eps"] for h in hist if s in h["s"]}; day.setdefault("2026-12-15", IN["stocks"][s]["eps_next"]); seen = {d: e for d, e in x["est"]["trend"] if d < min(day)}
        x["epsHist"] = sorted({**seen, **day}.items())[-200:]
    D["notes"] = load(NOTES, [])[-6:][::-1]; B = load(BRIEFS, []); D["brief"] = B[-1] if B else None; D["past"] = [dict(at=b["at"], headline=b["headline"]) for b in B[-9:-1][::-1]]
    t = (S / "scripts" / "dashboard.html").read_text(encoding="utf8"); j = json.dumps(D, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/").replace("<!--", "<\\!--")
    assert t.count("/*DATA*/null") == 1; tmp = OUT.with_suffix(".tmp"); tmp.write_text(t.replace("/*DATA*/null", j), encoding="utf8"); tmp.replace(OUT)

if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--note"]:
        n = load(NOTES, []); n.append(dict(at=NOW.isoformat(timespec="seconds"), title=a[1], text=a[2], url=a[3] if len(a) > 3 else "")); save(NOTES, n, indent=1)
    D = load(LAST, None) if a else collect()
    if D is None: raise SystemExit("먼저 인자 없이 한 번 돌린다")
    if a[:1] == ["--brief"]:
        b = json.loads(Path(a[1]).read_text(encoding="utf-8-sig")); bad = check(b, json.loads(FACTS.read_text(encoding="utf8")), TODAY)
        if bad: print("고칠 것", len(bad), "가지"); [print("  -", x) for x in bad]; raise SystemExit(1)
        B = [x for x in load(BRIEFS, []) if x["data_at"] != D["at"]]; B.append(dict(b, at=NOW.isoformat(timespec="seconds"), data_at=D["at"])); save(BRIEFS, B[-120:]); print("분석 글을 실었다")
    build(D)
    print("갱신", D["at"], "| 화면", OUT)
    for x in D["stocks"].values(): print(f"  {x['name']} {x['quote']['price']:,} ({x['quote']['chg']:+.2f}%) {'구간 밖' if x['state'] < 0 else '공포 구간 아래' if x['state'] > 2 else ZONE[x['state']]} | 기준가 {' / '.join(f'{t:,.0f}' for t in x['tops'])} | 기준가 변화 {x['drift']:+.1f}%")
    print("  지수", ", ".join(f"{i['name']} {i['value']:,} ({i['chg']:+}{i['unit']})" for i in D["index"]))
    for c in D["changes"]: print("  달라진 것:", c["text"], c.get("url", ""))
    for w in D["warn"]: print("  주의:", w)
