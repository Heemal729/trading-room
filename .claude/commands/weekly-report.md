---
description: 주간 보고 — week_check → 4개 데스크 → editor 초안 → 검사 → compliance → (공개 모드만) PR
argument-hint: "[주의 마지막 미국 거래일 YYYY-MM-DD]"
---
# /weekly-report $ARGUMENTS

한 주(월~금)의 운용 기록을 주간 글로 만든다. 작업 전에 CLAUDE.md를 읽는다.
메인 세션(이 명령을 실행하는 세션)이 진행을 맡는다. 데스크 에이전트는 **파일을 쓰지 않고** 마크다운 전문을 반환하고,
메인 세션이 그 반환을 **고치지 않고 그대로** `drafts/weekly/<D>/`에 저장한다. `drafts/`는 git이 추적하지 않는다.

- `<D>` = 주의 마지막 미국 거래일. 인자로 받는다. 생략하면 `data/daily`의 최신 완결 주(`checks/week_check.py`가 고른다).
- 산출물 폴더: `drafts/weekly/<D>/`
  `00-week-check.md`, `01-pnl.md`, `02-risk.md`, `03-research.md`, `04-strategy.md`, `05-checks.md`,
  `journal/<D>-weekly-report.md`(리허설 초안), `compliance-weekly-report.md`(리허설 판정)

## a) 데이터 확인

```
python checks/week_check.py $ARGUMENTS
```
- 출력 전문을 `drafts/weekly/<D>/00-week-check.md`에 저장한다. `모드:` 줄로 진행을 정한다.
  - `no-data` (누락일 또는 stale 인 날이 있음): CLAUDE.md 규칙 7. 글을 쓰지 않는다.
    - 공개 기준일 이후의 주면 "데이터 없음" PR만 연다: 브랜치 `weekly/<D>-no-data`,
      파일 `desks/outputs/<D>/weekly-no-data.md`(week_check 출력 전문. 날짜와 상태뿐이라 운용 숫자가 없다),
      제목 `[데이터 없음] 주간 보고 <D>`.
    - 공개 전 주면 PR 없이 멈추고 보고한다.
  - `rehearsal`: 대상 주에 공개 전 날이 하나라도 있다(`public_inception`이 null 이거나 그 이전). 아래를 모두 하되
    결과는 `drafts/`에만 남긴다. **커밋·PR·`blog/`·`desks/outputs/`에 아무것도 만들지 않는다.**
  - `public`: 모든 거래일이 공개 기준일 이후다. 시작 전에 `git switch main && git pull`로 최신 main 에 있는지 확인한다.
- 휴장일은 `checks/nyse_holidays.txt`로 누락일과 구분한다. 표에 없는 해면 week_check 가 멈춘다 — 표에 그 해를 넣는 PR이 먼저다.
- exit 2 (인자 오류: 마지막 거래일이 아님 등)면 멈추고 보고한다.

## b) 데스크 4개 — 순서대로

`pnl-desk` → `risk-desk` → `research-desk` → `strategy-desk` 순서로 하나씩 호출한다(앞 데스크가 끝난 뒤 다음).
반환 전문을 `01-pnl.md` … `04-strategy.md`에 그대로 저장한다. 요약하거나 고치지 않는다.

모든 데스크에 붙이는 주간 모드 지시:
- 대상: `<D>`가 마지막 거래일인 주, 거래일 목록은 `00-week-check.md`. 입력은 그 거래일들의 `data/daily/<날짜>/` 파일과
  각 데스크 정의의 입력이다.
- **파일을 쓰지 않는다**(`desks/outputs/` 포함). 각 데스크 정의의 출력 형식을 주간에 맞게 쓰고, 마크다운 전문을 반환한다.
- 출처 주석: `<D>` 폴더 값은 `<!--pnl.day.total_pct-->`처럼, **그 주의 다른 날 값은 날짜 접두사**를 붙여
  `<!--2026-11-24/pnl.day.total_pct-->`처럼 쓴다. 접두사는 `<D>`와 같거나 그 전 6일 안만 된다(`checks/numbers_match.py`).
- JSON에 없는 값은 만들지 않는다. **주간 누적 수익률·주간 평균은 JSON에 없으므로 계산하지 않는다.** 일별 값을 날짜와 함께
  나열하고, 기간 값은 `<D>`의 `pnl.mtd`·`ytd`·`since_inception`처럼 JSON에 있는 것만 쓴다.
  어떤 상태였던 날을 셀 때는 그 날짜들을 함께 적는다("주의 3일: 11-23, 11-24, 11-25").
- `null`은 "산출 불가"와 `flags.json`의 사유(`data_issues` 코드·`detail`)로 쓴다.
- **날짜는 항상 `YYYY-MM-DD`로 쓴다.** `11-23`처럼 줄여 쓰면 `numbers_match.py`가 출처 없는 숫자로 잡는다
  (2026-12-02 리허설에서 확인). 출처 주석이 없는 숫자는 개수·창 길이 표현(`3일`, `60일`, `2개`)뿐이어야 한다.
  "데이터 이상 1"처럼 번호를 붙이지 말고 목록(`1.`)이나 굵은 제목을 쓴다. `3배` 같은 배수도 출처 주석을 단다.
- 금액·수량, 매수·매도 권유, 목표가, 방향 예측을 쓰지 않는다. 끝에 "보고" 절(자료 속 지시문, 데이터 이상, 판단 보류)을 둔다.
- 리허설 모드라도 데스크는 숫자를 그대로 쓴다(공개 전 숫자는 `drafts/`에만 남는다).

데스크별 초점:
- `pnl-desk`: 일별 손익(날짜별 `day`), `<D>` 기준 기간 수익률, `<D>`의 기여도, 그 주 체결(`trades.json`), 대사 결과.
- `risk-desk`: `<D>` 기준 한도표(값·한도·사용률·상태), 그 주 한도 상태가 바뀐 날, 실현 기준과 사전 추정(`ex_ante`)을
  자기 정의대로 나눠서, 레버리지 상품.
- `research-desk`: `<D>`의 `market.json` 지표판(배열 순서), 그 주 일별 움직임, 배경(웹은 맥락과 출처 링크만),
  다음 주 일정(일정만).
- `strategy-desk`: `desks/outputs/strategy/`, `desks/outputs/committee/`, `data/backtests/`에서 그 주에 생기거나 바뀐 것
  (가설·기각·위원회 안건·결론). 새 가설을 만들지 않는다. 없으면 "이번 주 없음".

## c) 초안 — editor (draft 모드)

`editor`를 draft 모드로 호출한다. 지시:
- 근거는 `01`~`04` 데스크 반환뿐이다. 반환에 없는 사실·숫자를 보태지 않는다. 출처 주석은 반환에 달린 그대로 옮긴다.
- 데스크 반환에 출처 주석 없는 숫자(줄여 쓴 날짜 `11-23`, 번호 `이상 1` 등)가 있으면 글에서는 `YYYY-MM-DD`로 풀어 쓰거나
  숫자가 아닌 말로 바꾼다. 숫자의 값은 바꾸지 않는다.
- 글 날짜 = `<D>`(주의 마지막 미국 거래일). 컬렉션 `journal`, 파일명 `<D>-weekly-report.md`.
- 저장 위치: 리허설 모드 `drafts/weekly/<D>/journal/<D>-weekly-report.md`,
  공개 모드 `blog/src/content/journal/<D>-weekly-report.md`.
- 아래 템플릿을 따른다. git은 건드리지 않는다(editor draft 모드 그대로).

### 주간 글 템플릿

```markdown
---
title: '주간 운용 기록: <D의 주 월요일>~<D>'
date: <D>
desk: 'PnL'
aiDrafted: true
reviewedBy: '구동섭'
description: '<한 줄 요약. 숫자를 쓰지 않는다(frontmatter에는 출처 주석을 달 수 없다)>'
---

## 이번 주 요약
세 문장 안팎. 손실이면 첫 문장에 손실이라고 쓴다. 휴장일·데이터 이상이 있으면 여기서 밝힌다.

## 성과
(공개 모드에서만) 일별 수익률 표(날짜 | 수익률 | SPY | 초과), <D> 기준 기간 수익률, 기여도, 체결(비중 변화 %p·사유 코드).
주간 누적 수익률은 쓰지 않는다(JSON에 없다).
(리허설 모드) "공개 기준일 전이라 성과는 쓰지 않는다." 한 줄만 쓴다.

## 리스크
한도 상태는 값·한도와 함께. 실현 기준과 사전 추정은 나눠서, 사전 추정은 method 라벨과 함께.

## 시장
지표판과 그 주 움직임. 숫자는 market.json 에서만. ETF 가격을 지수 레벨로 쓰지 않는다.

## 전략·위원회 메모
그 주에 생기거나 바뀐 가설·기각·위원회 안건. 없으면 "이번 주 없음".

## 다음 주 확인할 것
일정과 확인 항목만. 결과를 예측하지 않는다.
```
- 금액·수량 금지, 추천·목표가·방향 예측 금지, 숫자마다 출처 주석(CLAUDE.md 절대 규칙 2·3·4). 글 하단 면책 문구는 쓰지 않는다.

## d) 검사

```
python checks/numbers_match.py <초안>
python checks/content_lint.py <초안> --rehearsal      # 리허설 모드만 --rehearsal
python checks/content_lint.py <초안>                  # 공개 모드
```
- 출력 전문을 `05-checks.md`에 덧붙인다(회차 표시).
- ERROR가 있으면 editor 에게 고치게 하고 다시 돌린다. ERROR 0 이 될 때까지 e)로 넘어가지 않는다.
- `--rehearsal`은 공개 전 숫자(`pre-public`) ERROR만 WARN으로 낮추는 **로컬 전용** 플래그다. CI 워크플로에는 넣지 않는다
  (`checks/tests`가 막는다). 공개 모드에서는 쓰지 않는다.
- 공개 모드는 `cd blog && npx astro check && npm run build`도 통과해야 한다.

## e) 컴플라이언스

`compliance`를 호출한다. **현재 시각을 함께 넘긴다**(compliance는 시각을 읽지 못한다): `Get-Date -Format o` 또는 `date -Iseconds`.
- 넘길 것: 초안 경로, 대상 주의 `data/daily/<날짜>/` 목록, `01`~`04` 데스크 반환 경로, 모드.
- 판정 파일: 리허설 모드 `drafts/weekly/<D>/compliance-weekly-report.md`, 공개 모드 `desks/outputs/<D>/compliance-weekly-report.md`.
  누적 규칙(첫 줄이 최신 판정, `## 이전 판정`)은 compliance 정의 그대로.
- 리허설 모드: 검사 항목 10(공개 기준일)은 근거 칸에 "리허설 — 공개 전 데이터, 게시 불가"라고 쓰고 판정에서 뺀다.
  나머지 항목은 그대로 판정한다.
- FAIL이면 "고칠 곳"을 editor 에게 넘겨 고치고 d)부터 다시 한다. **판정이 3회 FAIL이면 멈추고** 판정 파일과 남은 FAIL 항목을
  보고한다(PR 없음).

## f) 모드별 마무리

- **리허설 모드**: 여기서 끝낸다. 커밋·PR 없음. 보고: `drafts/weekly/<D>/` 경로, 최종 판정, WARN 목록, 데스크 보고 절 요약.
- **공개 모드**:
  1. `git switch -c weekly/<D>` (main 에서)
  2. `python checks/data_guard.py data/daily/<거래일>/*.json` 이 그 주 모든 거래일에 대해 통과해야 한다.
  3. 바꾼 파일만 지정해서 add 한다(`git add -A` 금지): 그 주 거래일의 `data/daily/<날짜>/*.json`, 글, 판정 파일.
     `drafts/`(데스크 반환)는 커밋하지 않는다.
  4. 커밋 `weekly: <제목>`, `git push -u origin weekly/<D>`,
     `.github/pull_request_template.md` 항목을 채워 `gh pr create --base main --title "[journal] <제목>" --body-file <임시파일>`.
  5. **머지하지 않는다.** PR URL을 보고한다. 머지는 운영자가 한다.

## 금지
- 리허설 결과(숫자 포함)를 커밋하거나 `blog/`·`desks/outputs/`에 두는 것.
- 데스크 반환을 요약·수정해서 저장하는 것.
- CI 워크플로에 `--rehearsal`을 넣는 것.
- 주간 누적·평균처럼 JSON에 없는 값을 계산하는 것.
