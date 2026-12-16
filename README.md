# 반도체 매수 구간과 유의 종목

삼성전자, SK하이닉스, 엔비디아를 얼마에 사야 하는지 시나리오로 계산한 분석과 코드다. 이익 예상치와 배수를 바꾸면 내 가정으로 다시 계산할 수 있다.

*Scenario-based buy zones for Samsung Electronics, SK hynix and NVIDIA, with the Python scripts that compute them. Documents are in Korean.*

> **투자 권유가 아니다.** 개인이 공부하며 만든 자료이고 2026년 12월 16일 값이다. 구간은 예측이 아니라 가정에서 나온 숫자다. 투자 판단과 손실은 투자자 본인의 책임이다.

## 2026년 12월 16일 결과

| 종목 | 기준 가격 | 1차 소액 | 핵심 구간 | 공포 구간 |
|---|---|---|---|---|
| 삼성전자 | 169,600원 | 155,000\~170,000원 | **135,000\~155,000원** | 115,000\~135,000원 |
| SK하이닉스 | 1,126,000원 | 930,000\~1,030,000원 | **800,000\~930,000원** | 600,000\~800,000원 |
| 엔비디아 | $119.22 | $95\~105 | **$80\~95** | $55\~80 |

국내 가격은 12/16 09:48 장중, 엔비디아는 12/15 종가다. 이익 예상치가 12월 15일과 같아 구간은 그대로다. 삼성전자는 1차 구간의 위쪽 끝에 걸려 있고, 첫 매수는 12월 18일 [마이크론 실적](docs/buy-zones.md#마이크론-실적을-읽는-기준)을 확인한 뒤로 잡았다.

![세 종목의 매수 구간](docs/charts/01-overview.png)

구간은 가정에 민감하다. 확률을 비관적으로(30/35/35%) 바꾸면 핵심 구간의 기준가는 삼성전자 147,600원 → 136,700원, SK하이닉스 903,000원 → 796,000원, 엔비디아 $93 → $83로 내려간다. 계산 방식까지 바꾼 결과는 [가정을 바꾸면](docs/buy-zones.md#가정을-바꾸면)에 있다.

- [매수 구간 문서](docs/buy-zones.md): 계산 근거, 유의 종목 20개, 실행 계획, 한계. [PDF](docs/buy-zones.pdf)와 [워드](docs/buy-zones.docx)도 있다.
- [시장 분석](docs/market-analysis.md): 시황, 차트 분석, 종목별 새 소식과 메모리 가격 전망
- [인계서](HANDOFF.md): 다음 일정, 계산 방법, 다시 계산하는 순서, 약한 부분

## 직접 계산하기

Python 3만 있으면 되고(3.12에서 확인) 계산에는 따로 설치할 것이 없다. 그래프를 다시 그리는 `charts.py`는 matplotlib, `codex/zones.py`는 numpy를 쓴다. 시세는 실행할 때 야후 파이낸스에서 받는다.

```bash
git clone https://github.com/CHO-kr/semiconductor-buy-zones
cd semiconductor-buy-zones
python -X utf8 scripts/scen.py    # 시나리오별 적정가와 구간 기준가
python -X utf8 scripts/zones.py   # 이동평균, 거래량 분포, 도달 확률
python -X utf8 scripts/final.py   # 구간별 기대수익, 분할 매수 평균가, 가정별 민감도
```

현황판도 만들 수 있다. 세 종목의 현재가와 구간, 이동평균·거래량·RSI 차트, 지지와 저항, 시나리오 적정가, 지수, 수급, 유의 종목, 일정, 공시를 한 화면에 그린다. 실행할 때마다 값을 새로 받는다.

```bash
python -X utf8 scripts/dashboard.py   # data/dashboard.html 을 만든다. 브라우저로 열면 된다
```

시황, 뉴스, 차트 분석 글은 Claude Code에 "[scripts/dashboard-update.md](scripts/dashboard-update.md)대로 현황판을 갱신해줘"라고 하면 새로 써서 싣는다. 출처와 날짜가 없거나 차트 분석의 숫자가 계산값과 다르면 싣지 않는다.

내 가정으로 바꾸려면 [scripts/inputs.json](scripts/inputs.json)을 고친다.

| 항목 | 뜻 |
|---|---|
| `weights` | 시나리오 A/B/C의 확률 |
| `profit_cut` | 시나리오마다 이익이 예상보다 줄어드는 비율 |
| `eps_next`, `bps_now` | 내년 예상 주당순이익, 올해 말 예상 주당순자산 |
| `per`, `pbr_avg`, `pbr_low` | 적정가 계산에 쓰는 배수 |
| `per_test`, `pbr_low_test` | 민감도 표에서 대신 넣어 볼 배수 |
| `zones`, `tranche` | 매수 구간과 회차별 금액 비중 |
| `stop`, `watch`, `events` | 현황판에 나오는 구간을 버리는 조건, 유의 종목, 일정 |

## 계산 방법

1. 이익이 예상대로 나올 때, 40% 적을 때, 70% 적을 때의 적정가를 구한다.
2. 세 값을 확률 40%, 35%, 25%로 평균한다.
3. 기대수익이 20%, 35%, 50%가 되는 가격을 1차, 핵심, 공포 구간의 위쪽 끝으로 잡고 최근 저점과 거래가 몰린 가격에 맞춰 옮긴다.

같은 주제를 Claude와 Codex가 따로 계산해 비교했다. 삼성전자와 엔비디아는 핵심 구간이 겹쳤고 SK하이닉스는 겹치지 않았다. 코덱스의 보고서와 코드는 [codex/](codex/)에 있다.

## 폴더

| 폴더 | 내용 |
|---|---|
| `docs/` | 문서와 그래프 |
| `scripts/` | 계산 스크립트와 입력값 |
| `codex/` | 코덱스가 따로 조사한 보고서, 맡긴 과제, 코드 |
| `data/` | 실행하면 결과가 저장되는 곳. 시세 원본은 올리지 않았다 |

Claude Code로 열면 `CLAUDE.md`를 자동으로 읽는다. "인계서 읽고 이어서 해줘"라고 하면 된다.

## 라이선스

- 코드(`scripts/`, `codex/*.py`): [MIT](LICENSE)
- 문서와 그래프(`docs/`, `codex/*.md`, `HANDOFF.md`, `README.md`): [CC BY 4.0](LICENSE-docs.md)
- 시세와 예상치의 권리는 각 제공처에 있다. 스크립트로 받은 자료를 쓸 때는 제공처의 이용 조건을 따른다.

틀린 숫자나 계산 오류는 이슈로 알려 주면 고친다.
