"""엔비디아가 최근에 낸 SEC 공시를 나열한다. 문서를 고치기 전에 임원 변동, 제출 지연, 정정 공시를 빠뜨리지 않았는지 본다."""
import json, os, sys, urllib.request, datetime as dt
CIK = 1045810  # 엔비디아
FORM = {"10-Q": "분기보고서", "10-K": "연간보고서", "NT 10-Q": "분기보고서 제출 지연", "NT 10-K": "연간보고서 제출 지연", "8-K": "수시공시"}
ITEM = {"1.01": "중요 계약", "1.05": "사이버 사고", "2.02": "실적", "2.06": "자산 손상", "3.01": "상장 유지 요건", "4.01": "감사인 변경", "4.02": "재무제표 신뢰 철회", "5.02": "임원·이사 변동", "5.07": "주주총회 결과", "7.01": "공정공시", "8.01": "기타 중요 사항"}
LOOK = {"1.05", "2.06", "3.01", "4.01", "4.02", "5.02"}  # 본문을 꼭 읽어야 하는 항목

def recent(asof, days):
    """asof 까지 days 일 동안의 공시. flag 가 참이면 본문을 꼭 읽을 것."""
    u = f"https://data.sec.gov/submissions/CIK{CIK:010d}.json"
    r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=60))["filings"]["recent"]
    start = (dt.date.fromisoformat(asof) - dt.timedelta(days=days)).isoformat(); out = []
    for form, day, acc, doc, items in zip(r["form"], r["filingDate"], r["accessionNumber"], r["primaryDocument"], r["items"]):
        fixed = form.endswith("/A"); base = form[:-2] if fixed else form  # /A 는 정정 공시
        if base not in FORM or not start <= day <= asof: continue
        code = [i for i in items.split(",") if i and i != "9.01"]
        out.append(dict(id=acc, date=day, form=form, flag=bool(LOOK & set(code) or base.startswith("NT") or fixed),
                        title=FORM[base] + (" 정정" if fixed else "") + (": " + ", ".join(ITEM.get(i, i) for i in code) if code else ""),
                        url=f"https://www.sec.gov/Archives/edgar/data/{CIK}/{acc.replace('-', '')}/{doc}"))
    return out

if __name__ == "__main__":
    ASOF = os.environ.get("ASOF") or dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date().isoformat()  # 기준일(한국)
    DAYS = int(sys.argv[1]) if len(sys.argv) > 1 else 60  # 며칠 전까지 볼지
    print(f"엔비디아 공시, {ASOF}까지 {DAYS}일 (!는 본문을 꼭 읽을 것)")
    for f in recent(ASOF, DAYS): print("!" if f["flag"] else " ", f["date"], f["form"], f["title"]); print("   ", f["url"])
