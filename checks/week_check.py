"""주간 보고(/weekly-report) 대상 주의 데이터 상태를 본다. 표준 라이브러리만 쓴다.

- 주 = 월~금. 거래일 = 평일 중 checks/nyse_holidays.txt 에 없는 날.
- 거래일마다 data/daily/<날짜>/meta.json 이 있는지, stale 인지, 공개 기준일 이후인지 본다.
- 판정:
  - no-data   : 누락일 또는 stale 인 날이 있다 → CLAUDE.md 규칙 7 ("데이터 없음")
  - rehearsal : 데이터는 다 있지만 공개 전인 날이 하나라도 있다 (public_inception null 포함)
  - public    : 데이터가 다 있고 모든 거래일이 공개 기준일 이후다

인자: 주의 마지막 미국 거래일. 생략하면 data/daily 의 최신 완결 주.
  완결 주 = 최신 폴더가 그 주의 마지막 거래일이면 그 주, 아니면 그 전 주.
종료 코드: 0 = rehearsal 또는 public, 1 = no-data, 2 = 인자·휴장일 표 오류.

사용법: python checks/week_check.py [YYYY-MM-DD] [--data-root DIR] [--json]
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, timedelta
from pathlib import Path

from postlib import DATA_ROOT, DATE_ONLY_RE, load_meta, pre_public_reason, utf8_stdout

HOLIDAYS_FILE = Path(__file__).resolve().parent / "nyse_holidays.txt"


class WeekError(ValueError):
    pass


def load_holidays(path: Path = HOLIDAYS_FILE) -> set[date]:
    out = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            out.add(date.fromisoformat(line))
    return out


def week_days(any_day: date, holidays: set[date]) -> list[date]:
    """그 주(월~금)의 거래일. 휴장일 표에 그 해가 없으면 멈춘다."""
    years = {h.year for h in holidays}
    monday = any_day - timedelta(days=any_day.weekday())
    days = [monday + timedelta(days=i) for i in range(5)]
    missing_years = sorted({d.year for d in days} - years)
    if missing_years:
        raise WeekError(f"휴장일 표(checks/nyse_holidays.txt)에 {missing_years} 년이 없음")
    return [d for d in days if d not in holidays]


def folders(data_root: Path) -> list[date]:
    if not data_root.is_dir():
        return []
    return sorted(date.fromisoformat(p.name) for p in data_root.iterdir()
                  if p.is_dir() and DATE_ONLY_RE.match(p.name))


def pick_week(arg: str | None, data_root: Path, holidays: set[date]) -> list[date]:
    if arg:
        try:
            d = date.fromisoformat(arg)
        except ValueError as e:
            raise WeekError(f"날짜 형식이 YYYY-MM-DD가 아님: {arg}") from e
        days = week_days(d, holidays)
        if not days or d != days[-1]:
            raise WeekError(f"{arg}는 그 주의 마지막 미국 거래일이 아님 (마지막 거래일: {days[-1] if days else '없음'})")
        return days
    have = folders(data_root)
    if not have:
        raise WeekError(f"{data_root.as_posix()}에 날짜 폴더가 없음")
    latest = have[-1]
    days = week_days(latest, holidays)
    if latest == days[-1]:
        return days
    return week_days(latest - timedelta(days=latest.weekday() + 3), holidays)  # 그 전 주 금요일


def check_week(days: list[date], data_root: Path) -> dict:
    rows, missing, stale, pre_public = [], [], [], []
    for d in days:
        meta, err = load_meta(data_root / d.isoformat() / "meta.json")
        row = {"date": d.isoformat(), "meta": err is None}
        if err:
            missing.append(d.isoformat())
            row["error"] = err
        else:
            row["stale"] = meta.get("stale") is not False
            row["public_inception"] = meta.get("public_inception")
            row["pre_public"] = pre_public_reason(meta, d.isoformat())
            if row["stale"]:
                stale.append(d.isoformat())
            if row["pre_public"]:
                pre_public.append(d.isoformat())
        rows.append(row)
    mode = "no-data" if (missing or stale) else ("rehearsal" if pre_public else "public")
    monday = days[0] - timedelta(days=days[0].weekday())
    return {
        "week": [monday.isoformat(), (monday + timedelta(days=4)).isoformat()],
        "last_trading_day": days[-1].isoformat(),
        "trading_days": [d.isoformat() for d in days],
        "holidays": [(monday + timedelta(days=i)).isoformat() for i in range(5)
                     if (monday + timedelta(days=i)) not in days],
        "missing": missing,
        "stale": stale,
        "pre_public": pre_public,
        "mode": mode,
        "days": rows,
    }


def main(argv: list[str] | None = None) -> int:
    utf8_stdout()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("last_day", nargs="?")
    ap.add_argument("--data-root", default=str(DATA_ROOT))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        holidays = load_holidays()
        res = check_week(pick_week(a.last_day, Path(a.data_root), holidays), Path(a.data_root))
    except WeekError as e:
        print(f"week_check: 오류 — {e}")
        return 2
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"주: {res['week'][0]} ~ {res['week'][1]} (마지막 거래일 {res['last_trading_day']})")
        print(f"거래일: {', '.join(res['trading_days'])}")
        print(f"휴장일: {', '.join(res['holidays']) or '없음'}")
        print(f"누락: {', '.join(res['missing']) or '없음'}")
        print(f"stale: {', '.join(res['stale']) or '없음'}")
        print(f"공개 전: {', '.join(res['pre_public']) or '없음'}")
        print(f"모드: {res['mode']}")
    return 1 if res["mode"] == "no-data" else 0


if __name__ == "__main__":
    sys.exit(main())
