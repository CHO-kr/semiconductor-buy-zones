"""현황판에 올릴 분석 글(시황, 뉴스, 차트 분석)을 검사한다. 형식, 출처, 날짜, 길이, 그리고 차트 분석의 숫자가 계산값에 있는지 본다."""
import datetime as dt, re
WHO = ["삼성전자", "SK하이닉스", "엔비디아", "시장"]; EFFECT = ["호재", "악재", "엇갈림", "중립"]
PUSH = re.compile(r"(사세요|파세요|매수하세요|매도하세요|사야 한다|팔아야 한다|매수를 (권|추천)|매도를 (권|추천)|강력 ?(매수|매도)|무조건)")
NUM = re.compile(r"(?P<d>\$)?(?P<n>\d[\d,]*(?:\.\d+)?)\s*(?P<u>조|억|만\s*원|만|원|%p|%|달러|배)?")

def numbers(x):
    """계산 자료 안의 모든 숫자"""
    if isinstance(x, bool) or x is None: return []
    if isinstance(x, (int, float)): return [abs(float(x))]
    if isinstance(x, str): return [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", x)]
    return [n for v in (x.values() if isinstance(x, dict) else x) for n in numbers(v)]

def unknown(text, known):
    """글에 나온 가격과 퍼센트 가운데 계산 자료에 없는 것. 가격은 0.6%, 퍼센트는 0.15 안이면 같은 값으로 본다."""
    bad = []
    for m in NUM.finditer(text):
        u = (m["u"] or "").replace(" ", "")
        if not (m["d"] or u in ("만원", "만", "원", "%", "%p", "달러")): continue
        v = float(m["n"].replace(",", "")) * (1e4 if u.startswith("만") else 1); dec = len(m["n"].split(".")[1]) if "." in m["n"] else 0
        tol = max(.15, .51 * 10 ** -dec) if u.startswith("%") else max(v * .006, .51 * 10 ** -dec if not u.startswith("만") else 0)
        if not any(abs(v - k) <= tol for k in known): bad.append(m.group().strip())
    return bad

def check(b, facts, today):
    """문제 목록을 돌려준다. 비어 있으면 통과."""
    E = []; say = E.append
    def text(v, name, lo, hi):
        if not isinstance(v, str) or not lo <= len(v.strip()) <= hi: say(f"{name}: {lo}~{hi}자 글이어야 한다 (지금 {len(v) if isinstance(v, str) else type(v).__name__})"); return
        if PUSH.search(v): say(f"{name}: 사라거나 팔라는 말을 빼야 한다 ({PUSH.search(v).group()})")
    def link(v, name, need):
        if not v and not need: return
        if not isinstance(v, str) or not re.match(r"https://[^\s/]+\.[^\s/]+/", v): say(f"{name}: https 원문 주소가 필요하다")
    if not isinstance(b, dict): return ["맨 바깥이 객체가 아니다"]
    text(b.get("headline"), "headline", 10, 80)
    M = b.get("market") or []
    if not 3 <= len(M) <= 6: say("market: 3~6개여야 한다")
    for i, m in enumerate(M):
        text(m.get("text"), f"market[{i}].text", 20, 220); link(m.get("url"), f"market[{i}].url", False)
        if m.get("url") and not m.get("source"): say(f"market[{i}].source: 출처 이름이 필요하다")
    if not 2 <= len(b.get("today") or []) <= 5: say("today: 2~5개여야 한다")
    for i, t in enumerate(b.get("today") or []): text(t, f"today[{i}]", 8, 140)
    N = b.get("news") or []; seen = set()
    if not 4 <= len(N) <= 9: say("news: 4~9개여야 한다")
    for i, n in enumerate(N):
        k = f"news[{i}]"; text(n.get("title"), k + ".title", 8, 70); text(n.get("why"), k + ".why", 20, 220); link(n.get("url"), k + ".url", True)
        if not n.get("source"): say(k + ".source: 언론사나 기관 이름이 필요하다")
        if n.get("effect") not in EFFECT: say(f"{k}.effect: {EFFECT} 중 하나")
        if not n.get("who") or any(w not in WHO for w in n["who"]): say(f"{k}.who: {WHO} 에서 고른다")
        try: age = (dt.date.fromisoformat(today) - dt.date.fromisoformat(n.get("date", ""))).days
        except ValueError: say(k + ".date: YYYY-MM-DD"); age = 0
        if not -1 <= age <= 4: say(f"{k}.date: 나흘이 넘은 기사({n.get('date')}). 최근 것으로 바꾼다")
        if n.get("url") in seen: say(k + ".url: 같은 주소가 두 번 나온다")
        seen.add(n.get("url"))
    for s, f in facts["stocks"].items():
        x = (b.get("stocks") or {}).get(s) or {}; text(x.get("chart"), f"stocks.{s}.chart", 80, 480); text(x.get("news"), f"stocks.{s}.news", 30, 300)
        if isinstance(x.get("chart"), str):
            bad = unknown(x["chart"], numbers(f))
            if bad: say(f"stocks.{s}.chart: 계산 자료에 없는 숫자 {bad}. dashboard_facts.json 의 값을 쓴다")
        if not any(f["name"] in (n.get("who") or []) for n in N): say(f"news: {f['name']} 관련 소식이 하나도 없다. 새 소식이 없으면 stocks.{s}.news 에 없다고 쓰고 who 에 넣을 시장 소식을 고른다")
    for i, t in enumerate(b.get("unsure") or []): text(t, f"unsure[{i}]", 5, 160)
    return E
