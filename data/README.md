# 데이터 계약 (v2)

비공개 엔진(value-trader)이 매일 이 폴더로 내보내는 공개용 JSON의 형식이다.
에이전트는 이 파일들만 숫자 출처로 쓴다 (CLAUDE.md 절대 규칙 2).
필드를 바꾸면 이 문서도 같은 PR에서 고친다. v1은 2026-10-23~27 실제 export와 대조해 맞췄다.
v2는 `risk.json`·`market.json`을 2026-11-30 실제 export와 엔진의 계약 수정안에 맞춰 넣었다.
`risk.json`의 `ex_ante.var_variants`는 엔진에 2026-12-02 추가됐다. 2026-11-30 파일에는 없다.

## 위치
```
data/daily/YYYY-MM-DD/      날짜 = 미국 거래일 (뉴욕 기준)
  meta.json                 export됨
  positions.json            export됨
  trades.json               export됨
  pnl.json                  export됨
  flags.json                export됨
  risk.json                 export됨
  market.json               export됨
data/backtests/<slug>/      백테스트 결과 (운영자가 넣음)
```
`market.json`이 없는 날은 시황 글(market)을 쓰지 않는다(규칙 7). `risk.json`이 없는 날은 리스크 숫자를 쓰지 않는다.

## 공개 기준일 (CLAUDE.md 절대 규칙 9)
- 공개 전 데이터는 이 레포에 커밋하지 않는다. CI(`checks/data_guard.py`)가 PR에서 막는다.
- 공개 전 판정: `meta.json`에 `public_inception`이 없거나 `null`이거나, `notes`에 `pre_public`이 있거나, `date`가 `public_inception`보다 앞선다.
- 공개 전 기간의 글에는 수익률·손익·비중을 쓰지 않는다(`checks/content_lint.py`, compliance 검사 항목 10). 구축기는 운용 숫자 없이 쓸 수 있다.

## 공통 규칙
- 단위는 키 접미사로 표시한다.
  - `_pct`: 퍼센트 (1.23 = 1.23%)
  - `_pctp`: 퍼센트포인트
  - `_bp`: bp
  - `_x`: 배수
  - `_lvl`: 지수·환율·금리 등의 수준값
  - `_days`: 일수
- 금액·수량 필드는 넣지 않는다. 엔진이 내보내기 전에 제거한다.
- 값을 만들 수 없으면 `null`로 둔다. 짧은 기간으로 대신 계산하지 않는다.
- 시각은 ISO 8601 + 오프셋으로 쓴다 (`2026-10-21T16:05:00+09:00`).
- 배열 순서가 곧 리포트 표시 순서다.
- **값이 `null`이면 사유가 `flags.json`의 `data_issues`에 있다** (아래 "null과 사유"). 에이전트는 `null`을 추정해 채우지 않고
  "산출 불가"라고 쓰며, 사유 코드를 함께 적는다.
- **가상 장부(vt shadow)는 공개 JSON에 넣지 않는다.** 가상 장부의 포지션·체결·손익은 어느 파일에도 들어가지 않고, `positions.sleeve`에도 shadow 값은 없다.

## meta.json
```json
{
  "date": "2026-11-02",
  "generated_at": "2026-11-03T06:30:00+09:00",
  "engine_version": "value-trader@abc1234",
  "markets": ["US"],
  "data_asof": { "US": "2026-11-02" },
  "stale": false,
  "public_inception": "2026-11-02",
  "notes": ["inception:2026-10-23"]
}
```
- `stale`: `data_asof`가 미국 시장의 직전 거래일보다 오래되면 true다. 미국 휴장일은 거래일로 세지 않는다.
- `public_inception`: 공개 기준일(`YYYY-MM-DD`). 이 날짜부터의 데이터만 공개한다. 정해지지 않았으면 `null`이다.
  초기 export(2026-10-23)에는 이 필드가 없다. 필드가 없으면 공개 전으로 본다.
- `notes`: 문자열 배열. 알려진 값:
  - `pre_public`: 공개 전 데이터. 커밋하지 않는다.
  - `inception:YYYY-MM-DD`: 운용 측정 시작일. `pnl.since_inception`의 기준일이다. 공개 기준일(`public_inception`)과 다르다.
  - `baseline:<방식>`: 손익 기준점을 잡은 방식. 실제 값은 `baseline:openings`(측정 시작일)이고, 그날 `pnl`의 수익률은 모두 `null`이다.
  - 그 밖의 문자열은 사람용 메모다. 에이전트는 숫자 출처로 쓰지 않는다.

## positions.json
```json
{
  "as_of": "2026-11-02T16:00:00-05:00",
  "rows": [
    {
      "symbol": "SPY", "name": "SPDR S&P 500 ETF Trust", "sleeve": "core", "currency": "USD",
      "weight_pct": 60.0, "target_weight_pct": 62.0, "drift_pctp": -2.0,
      "ret_since_entry_pct": 1.2, "manual": false
    },
    {
      "symbol": "ABC", "name": "Example Corp", "sleeve": "discovery", "currency": "USD",
      "weight_pct": 3.0, "target_weight_pct": 3.0, "drift_pctp": 0.0,
      "ret_since_entry_pct": -0.5, "manual": false
    },
    {
      "symbol": "XYZ", "name": "Example Holdings", "sleeve": "manual", "currency": "USD",
      "weight_pct": 5.0, "target_weight_pct": null, "drift_pctp": null,
      "ret_since_entry_pct": -10.0, "manual": true
    }
  ],
  "cash_weight_pct": 32.0
}
```
- `sleeve` 값 (엔진 설정 기준):
  - `core`: `targets`의 종목. 목표 비중으로 자동 운용하는 핵심 슬리브.
  - `discovery`: `discovery_sleeve`의 종목. 투자위원회 승인을 거쳐 편입하는 개별 종목 슬리브.
  - `manual`: `manual_symbols`의 종목. 운영자가 직접 관리하는 보유. 엔진이 목표 비중을 두지 않아 `target_weight_pct`·`drift_pctp`가 `null`이다.
  - `other`: `targets`·`discovery_sleeve`·`manual_symbols` 어디에도 없는 보유.
- 슬리브 소속은 이 `sleeve` 값으로 판단한다. `trades.reason_code`로 판단하지 않는다.
- `manual`: 운영자가 직접 관리하는 보유면 true. `sleeve: "manual"`과 같이 쓴다.
- `weight_pct`가 0인 행이 있을 수 있다(목표 비중은 있으나 아직 보유하지 않은 종목). 이때 `ret_since_entry_pct`는 `null`이다.

## trades.json
```json
{
  "rows": [
    { "symbol": "SPY", "side": "BUY", "weight_chg_pctp": 2.1, "reason_code": "core_rebalance", "plan_id": "P-20261102-01" }
  ]
}
```
- 체결이 없는 날은 `"rows": []`다.
- `reason_code`는 종목 분류가 아니라 **주문 출처** 기준이다. 슬리브 소속 여부는 `reason_code`가 아니라 `positions.json`의 `sleeve`로 판단한다.
  - 시스템 원장(orders)에 없는 주문: 항상 `manual_external`이다. 매매 차단 중에는 앱에서 낸 매매가 전부 여기에 들어간다(슬리브 종목 매수 포함).
  - 시스템 주문일 때만 종목에 따라 나뉜다.
    - `core_rebalance`: `targets` 종목
    - `sleeve_buy`: `discovery_sleeve` 종목
    - `manual`: 그 외 종목
- 새 코드를 쓰면 여기에 추가한다.

## pnl.json
```json
{
  "day":             { "total_pct": -0.84, "local_pct": -0.84, "fx_pct": 0.0, "benchmark": { "symbol": "SPY", "ret_pct": -0.60 }, "excess_pctp": -0.24 },
  "mtd":             { "total_pct": null },
  "ytd":             { "total_pct": null },
  "since_inception": { "total_pct": 1.20, "local_pct": 1.20, "fx_pct": 0.0, "benchmark": { "symbol": "SPY", "ret_pct": 1.50 }, "excess_pctp": -0.30 },
  "contrib": [
    { "symbol": "ABC", "contrib_bp": -45 },
    { "symbol": "SPY", "contrib_bp": -20 }
  ],
  "residual_bp": 1
}
```
- 기간: `day`, `mtd`, `ytd`, `since_inception`. 값을 만들 수 있으면 `total_pct`, `local_pct`, `fx_pct`, `benchmark`, `excess_pctp`를 모두 넣고, 없으면 `{ "total_pct": null }`만 둔다(예: 기간 시작일이 측정 시작일보다 앞선 `mtd`·`ytd`).
- 벤치마크는 `SPY`다.
- `since_inception`의 기준일은 `meta.notes`의 `inception:`이다.
- `contrib`: 종목별 기여도. 측정 시작일처럼 손익이 없는 날은 `[]`다.
- `residual_bp`: 기여도 합과 `day.total_pct`의 차이(현금, 비용, 반올림). 손익이 없는 날은 `null`이다. 에이전트가 직접 맞추지 않는다.

## risk.json
```json
{
  "limits": [
    { "id": "single_name_max", "metric": "단일종목 비중", "value_pct": 18.2, "limit_pct": 20.0, "usage_pct": 91.0, "status": "주의" },
    { "id": "sector_max", "metric": "섹터 비중", "value_pct": null, "limit_pct": 25.0, "usage_pct": null, "status": null },
    { "id": "drawdown_30d_max", "metric": "30일 낙폭", "value_pct": 4.2, "limit_pct": 25.0, "usage_pct": 16.8, "status": "정상" },
    { "id": "daily_loss_max", "metric": "일간 손실", "value_pct": 0.8, "limit_pct": 10.0, "usage_pct": 8.0, "status": "정상" }
  ],
  "concentration": { "top1_pct": 32.4, "top5_pct": 60.1, "hhi_x": 0.14 },
  "drawdown": { "current_pct": -4.2, "max_pct": -12.5, "window_days": 30 },
  "vol": { "method": "realized", "realized_20d_pct": 18.3 },
  "beta": { "method": "realized", "vs": "SPY", "beta_x": 1.12 },
  "var": { "method": "realized", "conf_pct": 95, "horizon_days": 1, "var_pct": -2.1 },
  "ex_ante": {
    "method": "holdings_historical", "window_days": 250,
    "vol": { "annual_pct": 95.1 },
    "beta": { "vs": "SPY", "beta_x": 3.4 },
    "var": { "conf_pct": 95, "horizon_days": 1, "var_pct": -9.8 },
    "var_variants": [
      { "method": "holdings_historical", "window_days": 60, "conf_pct": 95, "horizon_days": 1, "var_pct": -12.0 },
      { "method": "holdings_ewma", "window_days": 250, "lambda_x": 0.94, "conf_pct": 95, "horizon_days": 1, "var_pct": -13.1 }
    ]
  },
  "leveraged": [
    { "symbol": "XYZ", "leverage_x": 3.0, "weight_pct": 4.0, "vol_drag_20d_pct": -1.8 }
  ],
  "prev": null
}
```
- `limits`: 한도마다 한 행. `value_pct` ÷ `limit_pct` = `usage_pct`. `id` 값: `single_name_max`, `sector_max`,
  `drawdown_30d_max`, `daily_loss_max`. `metric`은 사람이 읽는 이름이다.
  - `status` 값: `정상`(사용률 80% 미만), `주의`(80% 이상 100% 미만), `위반`(100% 이상).
  - 값을 잴 수 없는 한도는 `value_pct`·`usage_pct`·`status`가 `null`이다 (예: `sector_max` → `risk_limit_unmeasured`).
    한도가 있다는 사실은 숨기지 않으므로 `limit_pct`는 남는다.
  - `drawdown_30d_max`·`daily_loss_max`의 `value_pct`는 크기(양수)다. 손실이 없는 날 일간 손실은 0이다.
- `concentration`: 보유 종목의 총계좌 대비 비중(`positions.weight_pct`와 같은 기준) 1위·상위 5개 합, HHI = Σ(비중 소수)².
  현금은 순위에 넣지 않는다.
- **실현 기준** (`drawdown`·`vol`·`beta`·`var`): 계좌의 **실제 일별 수익률**(입출금 보정)로 계산한다.
  `vol`·`beta`·`var`에는 `method: "realized"`가 붙는다. `drawdown`은 같은 기준이지만 `method` 키가 없고 `window_days`(달력일)가 있다.
  - 표본: `vol` 연속 20거래일, `beta`·`var` 연속 60거래일, `drawdown` 30일 창의 모든 거래일.
    수익률이 `null`인 날(예: 설명 안 되는 현금 변동)이 끼면 연속이 끊긴다.
  - `vol.realized_20d_pct`: 일 로그수익률 표본표준편차 × √252 (연율). `var`: 히스토리컬 95%·1일, 경험분위 하단.
- **사전 추정** `ex_ante` (`method: "holdings_historical"`): **현재 보유 수량 × 과거 수정종가 + 현금**으로 만든 가상 가치 열
  (최근 `window_days` 거래일)의 연율 변동성·SPY 베타·VaR다. 실제로 겪은 수익률이 아니라 "지금 들고 있는 것을 과거에도 들고
  있었다면"의 추정이다. 보유가 바뀌면 다음 날 값이 바뀐다. 실현 기준과 섞어 쓰지 않는다.
  - 관행: `vol`은 로그수익률, `beta`·`var`는 단순수익률, `var`는 경험분위 하단(nearest-rank, 250개면 작은 쪽 13번째).
    수량을 고정한다(비중을 매일 맞추지 않는다). 종가는 수정주가라 분할·병합이 반영돼 있다.
  - `var_variants`: 같은 가치 열의 창 길이 변형. `method`로 구분한다.
    - `holdings_historical` + `window_days: 60`: 최근 60개 수익률의 경험분위 하단.
    - `holdings_ewma` + `lambda_x`: EWMA 변동성(평균 0, 최근 수익률에 큰 가중)에 정규분포 95% 분위를 곱한 값.
    - 250일 값이 최근 위험을 덜 반영하는지 보려는 것이다. 250일 값과 나란히 읽는다.
  - 보유 종목 **전부**에 종가가 있는 날만 쓴다. 그런 날이 `window_days + 1`개가 안 되면 `vol`·`beta`·`var`·`var_variants`
    값이 모두 `null`이다 (`risk_sample_short`, 예: 상장 기간이 짧은 종목). SPY 종가만 빠지면 `beta`만 `null`이다.
    `var_variants`의 60일 값은 수익률이 60개 미만이면 `null`이다.
- `leveraged`: 레버리지·인버스 상품 보유. `vol_drag_20d_pct`는 최근 20거래일 변동성 드래그 근사 −(L−1)/(2L)·Σr²다.
  수익률 예측이 아니다. 배수를 모르면 `leverage_x`와 `vol_drag_20d_pct`가 `null`이다 (`risk_leverage_unknown`).
- `prev`: 바로 전 거래일의 같은 구조(`prev` 제외). 전 거래일 export가 없으면 `null`이다.

## market.json
출처는 증권사 API의 일봉·환율뿐이다. 미국 지수·원자재 시세는 받을 수 없어 ETF 종가를 쓴다.
```json
{
  "indices": [
    { "symbol": "SPY", "name": "S&P 500 (SPY)", "close_lvl": 580.1, "chg_pct": 0.42, "from_high_200d_pct": -3.1, "above_ma200": true }
  ],
  "fx": [
    { "pair": "USDKRW", "rate_lvl": 1385.2, "chg_pct": 0.15 }
  ],
  "commodities": [
    { "name": "WTI (USO)", "price_lvl": 71.3, "chg_pct": -1.2 }
  ],
  "sectors": [
    { "name": "반도체 (SOXX)", "chg_pct": 1.8 }
  ]
}
```
- `close_lvl`·`price_lvl`은 **지수·원자재 레벨이 아니라 ETF 가격**이다. 글에 지수 레벨로 쓰지 않는다.
  `name` 괄호 안이 실제로 잰 ETF다.
- 고점·이동평균 계열은 **창 길이를 이름에 드러낸다.**
  - `from_high_200d_pct`: 최근 200거래일 고점 대비. 전고점(역사적 고점)이 아니다. (이전 이름 `from_high_pct`는 없앴다)
  - `above_ma200`: 종가가 200거래일 단순평균 위인가.
- `fx`: 미국 정규장 마감 시각의 참고 환율(중간값). 체결 환율이 아니다.
- 금리는 이 계약에 없다. **금리는 research-room이 다룬다.** (`rates` 절은 v2에서 삭제했다)
- 값을 받지 못한 칸은 `null`이다 (`market_missing`).

## null과 사유
값이 `null`이면 같은 날 `flags.json`의 `data_issues`에 사유가 있다. 글과 데스크 산출물에서는 "산출 불가"라고 쓰고
사유 코드와 `detail`의 표본 수를 함께 적는다. 짧은 기간으로 대신 계산하거나 다른 날 값을 가져오지 않는다.

| 상황 | `null`이 되는 값 | `data_issues.code` | `detail` 예 |
|---|---|---|---|
| 실현 표본 부족 | `vol`·`beta`·`var`·`drawdown`, 그 한도 행 | `risk_sample_short` | `vol 20d: 17/20 거래일` |
| 사전 추정 표본 부족 | `ex_ante`의 값 전부 | `risk_sample_short` | `ex_ante 250d: XYZ 0/251 일봉` |
| SPY 종가 부족 | `ex_ante.beta.beta_x` | `risk_sample_short` | `ex_ante beta 250d: SPY 일봉 부족` |
| 잴 자료가 없는 한도 | 그 `limits` 행의 `value_pct`·`usage_pct`·`status` | `risk_limit_unmeasured` | `sector_max: ...` |
| 레버리지 배수 모름 | `leveraged[].leverage_x`·`vol_drag_20d_pct` | `risk_leverage_unknown` | |
| 시황 값 수신 실패 | 그 `market.json` 칸 | `market_missing` | |
| 레버리지 상품 일봉 부족 | `leveraged[].vol_drag_20d_pct` | `risk_sample_short` | `XYZ vol_drag 20d: 12/20 거래일` |

## flags.json
```json
{
  "reconciliation": { "status": "OK", "detail": "" },
  "data_issues": [
    { "code": "corporate_action", "detail": "XYZ: share count ratio_x=0.25, cost preserved" }
  ]
}
```
- `reconciliation.status`: `OK` 또는 `MISMATCH`. 브로커 잔고와 원장의 대사 결과다.
- `MISMATCH`인 날 손익 글은 숫자가 확정치가 아니라고 밝혀야 한다 (compliance 검사 항목 9).
- `data_issues[].code` 값:
  - `price_missing`: 종가 누락. `detail`에 대체 방법(예: 전일가 사용)을 적는다.
  - `corporate_action`: 분할·병합 같은 기업 행위. `detail`에 비율(`ratio_x`)과 원가 처리를 적는다. 수량은 넣지 않는다.
  - `risk_sample_short`: 표본 부족으로 `risk.json` 값이 `null`. `detail`에 지표와 표본 수.
  - `risk_limit_unmeasured`: 잴 자료가 없는 한도.
  - `risk_leverage_unknown`: 레버리지 배수를 모르는 종목.
  - `market_missing`: 시황 값을 받지 못해 `null`.
- 문제가 없는 날은 `"data_issues": []`다.

## 위 예시 숫자
이 문서의 숫자와 종목(ABC, XYZ 등)은 형식 예시일 뿐 실제 값이 아니다. 에이전트는 이 문서의 숫자를 인용하지 않는다.
