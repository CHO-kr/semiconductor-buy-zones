"""세 종목 밖에서 살 만한 종목을 고르려고 국내외 대형주 약 100개를 한 표로 비교한다. docs/picks.md 의 출발점이다.

  python -X utf8 scripts/screen.py

보는 값: 내년 예상 이익의 몇 배인지(PER), 이익 전망이 석 달 새 어떻게 바뀌었는지, 반도체가 급락한 날의 평균 수익률, 최근 1년 고점과의 차이.
국내 예상치는 에프앤가이드, 미국은 야후 파이낸스에서 받는다. 국내의 이익 전망 변화는 올해 영업이익 기준이고 없으면 올해 순이익으로 대신한다. 미국은 다음 회계연도 주당순이익 기준이다.
급락일: 국내는 삼성전자와 SK하이닉스의 평균이 3% 이상 내린 날, 미국은 반도체 ETF SOXX가 3% 이상 내린 날(FROM 부터).
숫자만으로 고르지 않는다. 최근에 왜 내렸는지 뉴스와 공시를 읽고 뺀다.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import datetime as dt, json, re, statistics as st, time, urllib.request
FROM = "2026-06-15"; UA = {"User-Agent": "Mozilla/5.0"}; J = json.JSONDecoder(); OUT = Path(__file__).resolve().parents[1] / "data"
KR = dict(x.split(":") for x in """033780:KT&G 271560:오리온 068270:셀트리온 207940:삼성바이오로직스 055550:신한지주 105560:KB금융 086790:하나금융지주 316140:우리금융지주 138040:메리츠금융지주 000810:삼성화재 005830:DB손해보험 032830:삼성생명 071050:한국금융지주
017670:SK텔레콤 030200:KT 032640:LG유플러스 015760:한국전력 003230:삼양식품 004370:농심 097950:CJ제일제당 090430:아모레퍼시픽 051900:LG생활건강 278470:에이피알 000100:유한양행 128940:한미약품 012450:한화에어로스페이스 064350:현대로템 079550:LIG넥스원 047810:한국항공우주
329180:HD현대중공업 009540:HD한국조선해양 042660:한화오션 267260:HD현대일렉트릭 010120:LS일렉트릭 298040:효성중공업 005380:현대차 000270:기아 012330:현대모비스 086280:현대글로비스 035420:NAVER 035720:카카오 259960:크래프톤 028260:삼성물산 034730:SK 003550:LG
005490:포스코홀딩스 051910:LG화학 373220:LG에너지솔루션 010130:고려아연 096770:SK이노베이션 021240:코웨이 003490:대한항공 352820:하이브 052690:한전기술 034020:두산에너빌리티 402340:SK스퀘어 009150:삼성전기""".split())
US = "TSM AVGO MU AMD ASML MSFT GOOGL META AMZN AAPL ORCL LLY JNJ ABBV MRK UNH TMO ISRG KO PEP PG WMT COST PM MCD V MA JPM BRK-B PGR SPGI LMT RTX GE GEV CAT XOM NEE DUK T VZ WM LIN NFLX CRM".split()

def get(u):
    for k in range(3):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30).read().decode("utf8", "replace")
        except Exception as e: err = e; time.sleep(1.5)
    raise err
def hist(s):
    """날짜별 종가. 마지막 날 종가가 비어 오는 때가 있어 현재가로 채운다."""
    p2 = int(time.time()); r = json.loads(get(f"https://query1.finance.yahoo.com/v8/finance/chart/{s}?period1={p2 - 500 * 86400}&period2={p2}&interval=1d"))["chart"]["result"][0]; m = r["meta"]
    day = lambda t: (dt.datetime.fromtimestamp(t, dt.timezone.utc) + dt.timedelta(seconds=m["gmtoffset"])).date().isoformat()
    d = {day(t): c for t, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]) if c}; d[day(m["regularMarketTime"])] = m["regularMarketPrice"]; return dict(sorted(d.items()))
def ret(d): k = list(d); return {b: d[b] / d[a] - 1 for a, b in zip(k, k[1:])}
def price(s, days):
    d = hist(s); p = list(d.values())[-1]; r = ret(d); v = [r[x] for x in days if x in r]
    return dict(price=p, crash=st.mean(v) * 100, worst=min(v) * 100, down=sum(x < 0 for x in v), high=(p / max(list(d.values())[-250:]) - 1) * 100)
def kr(code, days):
    x = price(code + ".KS", days); t = get(f"https://wcomp.fnguide.com/CompanyInfo/Consensus?cmp_cd={code}"); part = lambda k: J.raw_decode(t[t.index(k + ": ") + len(k) + 2:])[0]
    d = part("perforTrend"); col = {h["YYMM"]: h["CD"] for h in d["header"]}; row = {}; y = dt.date.today().year
    for q in d["data"]: row.setdefault(q["NAME"].strip(), q)
    f = lambda n, a: float(row[n][col[f"{a}/12"]]) if n in row and row[n].get(col.get(f"{a}/12")) else None
    T = {q["ACC_NM"]: q for q in part("cnsTrend")["data"]}; n = "영업이익" if T.get("영업이익", {}).get("VAL3") else "당기순이익"; a, b = (T.get(n, {}).get(k) for k in ("VAL1", "VAL3"))
    e, e0, dps = f("EPS", y + 1), f("EPS", y), f("현금DPS", y)
    return dict(x, per=x["price"] / e if e else None, growth=(e / e0 - 1) * 100 if e and e0 and e0 > 0 else None, rev=(float(a) / float(b) - 1) * 100 if a and b and float(b) > 0 else None, div=dps / x["price"] * 100 if dps else None)
def us(s, days):
    x = price(s, days); t = get(f"https://finance.yahoo.com/quote/{s}/analysis/")
    for m in re.finditer(r'<script type="application/json"[^>]*data-url="[^"]*earningsTrend[^"]*"[^>]*>(.*?)</script>', t, re.S):
        for q in json.loads(json.loads(m[1])["body"])["quoteSummary"]["result"][0].get("earningsTrend", {}).get("trend", []):
            if q.get("period") == "+1y":
                e, o = q["epsTrend"]["current"]["raw"], q["epsTrend"].get("90daysAgo", {}).get("raw"); x.update(per=x["price"] / e, fy=q["endDate"], growth=((q["earningsEstimate"].get("growth") or {}).get("raw") or 0) * 100, rev=(e / o - 1) * 100 if o else None)
    return x
def safe(f, k, days):
    try: return k, f(k, days)
    except Exception as e: return k, dict(err=repr(e)[:80])

if __name__ == "__main__":
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date().isoformat(); a, b, x = (ret(hist(s)) for s in ("005930.KS", "000660.KS", "SOXX"))
    dk = [d for d in a if FROM <= d < today and d in b and (a[d] + b[d]) / 2 <= -.03]; du = [d for d in x if FROM <= d < today and x[d] <= -.03]
    with ThreadPoolExecutor(8) as ex: A = dict(ex.map(lambda k: safe(kr, k, dk), KR)); B = dict(ex.map(lambda k: safe(us, k, du), US))
    OUT.mkdir(exist_ok=True); (OUT / "screen.json").write_text(json.dumps(dict(at=today, kr={KR[k]: v for k, v in A.items()}, us=B), ensure_ascii=False, indent=1), encoding="utf8")
    F = lambda v, n=1: "-" if v is None else f"{v:,.{n}f}"
    for title, R, name, n in ((f"국내 (급락 {len(dk)}일)", A, KR, 0), (f"미국 (급락 {len(du)}일)", B, {}, 2)):
        print(f"\n{title}\n종목 | 가격 | 급락일 평균% | 최악% | 내린 날 | 고점 대비% | 내년 PER | 내년 이익 증가% | 전망 변화(석 달)% | 배당%")
        for k, v in sorted(R.items(), key=lambda q: -q[1].get("crash", -99)): print(name.get(k, k), "|", v.get("err") or " | ".join([F(v["price"], n), F(v["crash"]), F(v["worst"]), str(v["down"]), F(v["high"]), *(F(v.get(q)) for q in ("per", "growth", "rev", "div"))]))
