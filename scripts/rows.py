"""data/ 의 결과를 문서 그래프에 넣을 자바스크립트 배열로 출력한다."""
from pathlib import Path
import json, sys, math
S = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]  # 저장소 폴더
N = {"005930.KS":"삼성전자","000660.KS":"SK하이닉스","NVDA":"엔비디아","MU":"마이크론","TSM":"TSMC","009150.KS":"삼성전기"}
d = json.load(open(S / "data" / "dd50.json"))
X = lambda m: 40+(math.log2(m)-math.log2(.2))/(math.log2(5.6)-math.log2(.2))*680
out = []
for g, f in (("post", lambda t: t[1] >= "2010"), ("pre", lambda t: t[1] < "2010")):
    put = []
    for t in sorted(filter(f, d), key=lambda t: t[3]):
        x = X(1+t[3]); k = 0
        while any(abs(x-px) < 13 and k == pk for px, pk in put): k += 1
        put.append((x, k)); out.append(f"{{n:'{N.get(t[0],t[0])}',d:'{t[1][:7]}',g:'{g}',r:{round(t[3]*100)},dd:{round(t[2]*100)},k:{k}}}")
print("[" + ",".join(out) + "]")
for s, div in (("005930_KS", 1), ("000660_KS", 1), ("NVDA", 1)):
    j = json.load(open(S / "data" / f"chart_{s}.json")); w = [x for x in j["wk"] if x[0] >= "2025-09-25"]
    print(s, len(w), "[" + ",".join(f"{{d:'{a}',p:{(int(b) if b == int(b) else b)}}}" for a, b in w) + "]")
t = json.load(open(S / "data" / "crash.json", encoding="utf8"))
print("[" + ",".join(f"{{n:'{x[0]}',a:{x[1]:.2f},k:{x[2]},w:{x[4]:.1f}}}" for x in sorted(t, key=lambda x: -x[1])) + "]")
