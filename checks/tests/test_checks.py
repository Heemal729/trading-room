"""검사 스크립트 자체 테스트. 가짜 글(fixtures/content)과 가짜 데이터(fixtures/data)만 쓴다.

실행: python -m unittest discover -s checks/tests -v
"""
from __future__ import annotations

import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import content_lint  # noqa: E402
import data_guard  # noqa: E402
import numbers_match  # noqa: E402
import week_check  # noqa: E402

REPO = HERE.parent.parent
FIX = HERE / "fixtures"
DATA = FIX / "data" / "daily"
PASS_POST = FIX / "content" / "journal" / "2026-10-20-fixture-pass.md"
FAIL_POST = FIX / "content" / "journal" / "2026-10-20-fixture-FAIL.md"


def run(mod, *args: str) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = mod.main(list(args))
    return code, out.getvalue()


def codes(output: str, level: str = "ERROR") -> list[str]:
    return re.findall(rf"{level} \[([A-Za-z-]+)]", output)


class NumbersMatchTest(unittest.TestCase):
    def test_pass_post(self):
        code, out = run(numbers_match, "--data-root", str(DATA), str(PASS_POST))
        self.assertEqual(code, 0, out)
        self.assertEqual(codes(out), [], out)

    def test_fail_post(self):
        code, out = run(numbers_match, "--data-root", str(DATA), str(FAIL_POST))
        self.assertEqual(code, 1, out)
        found = codes(out)
        self.assertIn("mismatch", found)  # -0.48 vs -0.84
        self.assertIn("key", found)  # [symbol=TSLA] 없음
        self.assertGreaterEqual(found.count("no-source"), 4)  # 18.3%, 120, 512.40, 1,240
        self.assertIn("sign", codes(out, "WARN"))  # 0.84 vs -0.84

    def test_missing_data_dir(self):
        code, out = run(numbers_match, "--data-root", str(FIX / "nowhere"), str(PASS_POST))
        self.assertEqual(code, 1, out)
        self.assertIn("meta", codes(out))


def run_post(mod, body: str, *extra: str) -> tuple[int, str]:
    """2026-10-20 날짜의 임시 글을 만들어 검사한다 (가짜 데이터 fixtures/data 사용)."""
    with tempfile.TemporaryDirectory() as d:
        post = Path(d) / "2026-10-20-risk-market-paths.md"
        post.write_text(
            "---\ntitle: 'x'\ndate: 2026-10-20\ndesk: 'Risk'\naiDrafted: true\n"
            "reviewedBy: '구동섭'\ndescription: 'x'\n---\n\n" + body,
            encoding="utf-8",
        )
        return run(mod, "--data-root", str(DATA), *extra, str(post))


class RiskMarketPathsTest(unittest.TestCase):
    """계약 v2의 risk.json·market.json 키경로를 numbers_match가 읽는지 (가짜 값 fixture)."""

    def test_v2_paths_resolve(self):
        body = (
            "단일종목 비중 18.2%<!--risk.limits[id=single_name_max].value_pct-->, "
            "한도 20.0%<!--risk.limits[id=single_name_max].limit_pct-->, 주의.\n"
            "사전 추정 VaR(95%<!--risk.ex_ante.var.conf_pct-->, 1일): "
            "holdings_historical 250일 -9.8%<!--risk.ex_ante.var.var_pct-->, "
            "60일 -12.0%<!--risk.ex_ante.var_variants[method=holdings_historical].var_pct-->, "
            "holdings_ewma(λ 0.94<!--risk.ex_ante.var_variants[method=holdings_ewma].lambda_x-->) "
            "-13.1%<!--risk.ex_ante.var_variants[method=holdings_ewma].var_pct-->.\n"
            "같은 값을 다른 선택자로: -12.0%<!--risk.ex_ante.var_variants[window_days=60].var_pct-->, "
            "-13.1%<!--risk.ex_ante.var_variants[1].var_pct-->.\n"
            "전일 EWMA -12.9%<!--risk.prev.ex_ante.var_variants[method=holdings_ewma].var_pct-->.\n"
            "실현 변동성 18.3%<!--risk.vol.realized_20d_pct-->, 낙폭 창 30일.\n"
            "반도체(SOXX) 1.8%<!--market.sectors[name=반도체 (SOXX)].chg_pct-->, "
            "WTI(USO) -1.2%<!--market.commodities[name=WTI (USO)].chg_pct-->, "
            "환율 1,385.2원<!--market.fx[pair=USDKRW].rate_lvl-->, "
            "S&P 500(SPY) 200일 고점 대비 -3.1%<!--market.indices[symbol=SPY].from_high_200d_pct-->.\n"
        )
        code, out = run_post(numbers_match, body)
        self.assertEqual(code, 0, out)
        self.assertEqual(codes(out), [], out)

    def test_v2_path_errors(self):
        body = (
            "없는 방법 -13.1%<!--risk.ex_ante.var_variants[method=holdings_garch].var_pct-->.\n"  # key
            "60일 -12.5%<!--risk.ex_ante.var_variants[method=holdings_historical].var_pct-->.\n"  # mismatch
            "전일 60일 -11.0%<!--risk.prev.ex_ante.var_variants[method=holdings_historical].var_pct-->.\n"  # null 값
            "필수소비재 0.3%<!--market.sectors[name=필수소비재 (XLP)].chg_pct-->.\n"  # null 값
            "금리 4.12%<!--market.rates[0].yield_pct-->.\n"  # v2에서 삭제 → key
            "λ 0.94 표기.\n"  # 출처 없는 숫자
            "200거래일 고점 대비 -3.1%<!--market.indices[0].from_high_200d_pct-->.\n"  # 200이 출처 없는 숫자
        )
        code, out = run_post(numbers_match, body)
        self.assertEqual(code, 1, out)
        found = codes(out)
        self.assertEqual(found.count("key"), 2, out)
        self.assertEqual(found.count("mismatch"), 3, out)  # 값 불일치 1 + null 인용 2
        self.assertEqual(found.count("no-source"), 2, out)  # 0.94, 200
        self.assertIn("숫자가 아님", out)


class ContentLintTest(unittest.TestCase):
    def test_pass_post(self):
        code, out = run(content_lint, "--data-root", str(DATA), str(PASS_POST))
        self.assertEqual(code, 0, out)

    def test_fail_post(self):
        code, out = run(content_lint, "--data-root", str(DATA), str(FAIL_POST))
        self.assertEqual(code, 1, out)
        errors = set(codes(out))
        expected_errors = {
            "filename", "frontmatter", "desk", "aiDrafted", "reviewedBy", "date",
            "money-usd", "money-krw", "shares",
        }
        self.assertEqual(expected_errors - errors, set(), out)
        # 권유·예측·보장 표현은 문맥 판단이 필요해 WARN이다
        self.assertEqual({"recommend", "forecast", "guarantee"} - set(codes(out, "WARN")), set(), out)
        self.assertEqual({"recommend", "forecast", "guarantee"} & errors, set(), out)

    def test_no_false_positive_on_common_phrases(self):
        ok = [
            "불확실성이 커졌다.",
            "수익률이 목표가 아니다.",
            "3주 연속 하락했다.",
            "원·달러 환율을 본다.",
            "통제 3원칙을 적용했다.",
            "비중은 15~20% 범위다.",
            "~~취소~~와 ~~또 취소~~",
            "15\\~20%와 30\\~40%",
            "`a~b` 코드 안의 `c~d`",
        ]
        # 레포 안에 파일을 만들지 않는다. 컬렉션 폴더 이름 검사 때문에 journal/ 아래에 둔다.
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d) / "journal"
            tmp.mkdir()
            for i, line in enumerate(ok):
                post = tmp / f"2026-10-20-tmp-{i}.md"
                post.write_text(PASS_POST.read_text(encoding="utf-8") + "\n" + line + "\n", encoding="utf-8")
                code, out = run(content_lint, "--data-root", str(DATA), str(post))
                self.assertEqual(code, 0, f"{line!r}\n{out}")
                self.assertEqual(codes(out, "WARN"), [], f"{line!r}\n{out}")

    def _lint_tmp(self, collection: str, name: str, body: str, data_root: Path = DATA) -> tuple[int, str]:
        head = PASS_POST.read_text(encoding="utf-8").split("## 손익 요약")[0]
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d) / collection
            tmp.mkdir()
            post = tmp / name
            post.write_text(head.replace("2026-10-20", name[:10]) + body + "\n", encoding="utf-8")
            return run(content_lint, "--data-root", str(data_root), str(post))

    def test_pre_public_numbers_error(self):
        # 2026-10-21 가짜 데이터는 pre_public이다
        code, out = self._lint_tmp("journal", "2026-10-21-tmp-pre.md", "오늘은 1.11%<!--pnl.day.total_pct--> 올랐다.")
        self.assertEqual(code, 1, out)
        self.assertIn("pre-public", codes(out), out)

    def test_pre_public_buildlog_without_numbers_ok(self):
        code, out = self._lint_tmp("buildlog", "2026-10-21-tmp-build.md", "수익률과 비중은 공개 기준일 이후에 쓴다.")
        self.assertEqual(code, 0, out)
        self.assertEqual(codes(out, "WARN"), [], out)

    def test_pre_public_words_warn(self):
        code, out = self._lint_tmp("buildlog", "2026-10-21-tmp-words.md", "비중 한도는 20%<!--memo-->로 정했다.")
        self.assertEqual(code, 0, out)
        self.assertIn("pre-public-words", codes(out, "WARN"), out)

    def test_no_meta_means_pre_public(self):
        code, out = self._lint_tmp("journal", "2026-10-20-tmp-nometa.md", "오늘은 -0.84%<!--pnl.day.total_pct--> 손실이다.", FIX / "nowhere")
        self.assertEqual(code, 1, out)
        self.assertIn("pre-public", codes(out), out)

    def test_single_tilde_warn(self):
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d) / "journal"
            tmp.mkdir()
            post = tmp / "2026-10-20-tmp-tilde.md"
            post.write_text(PASS_POST.read_text(encoding="utf-8") + "\n비중은 15~20%와 30~40%다.\n", encoding="utf-8")
            code, out = run(content_lint, "--data-root", str(DATA), str(post))
            self.assertEqual(code, 0, out)  # WARN은 실패가 아니다
            self.assertEqual(codes(out, "WARN"), ["single-tilde"], out)

    def test_pre_public_and_single_tilde_both_reported(self):
        # 두 검사는 서로 독립이다. 공개 전 글에서도 물결표 WARN이 같이 나와야 한다.
        code, out = self._lint_tmp("journal", "2026-10-21-tmp-both.md", "오늘은 1.11%<!--pnl.day.total_pct--> 올랐다. 범위는 15~20%와 30~40%다.")
        self.assertEqual(code, 1, out)
        self.assertIn("pre-public", codes(out), out)
        self.assertIn("single-tilde", codes(out, "WARN"), out)


class DataGuardTest(unittest.TestCase):
    """PR이 공개 전 데이터를 추가·변경하면 실패해야 한다."""

    def test_pre_public_data_fails(self):
        code, out = run(data_guard, "--data-root", str(DATA), "data/daily/2026-10-21/pnl.json", "data/daily/2026-10-21/meta.json")
        self.assertEqual(code, 1, out)
        self.assertEqual(codes(out), ["pre-public"], out)  # 날짜당 한 번

    def test_public_data_passes(self):
        code, out = run(data_guard, "--data-root", str(DATA), "data/daily/2026-10-20/pnl.json")
        self.assertEqual(code, 0, out)

    def test_non_data_files_ignored(self):
        code, out = run(data_guard, "--data-root", str(DATA), "blog/src/content/buildlog/2026-10-21-x.md", "data/README.md")
        self.assertEqual(code, 0, out)

    def test_files_from_list(self):
        with tempfile.TemporaryDirectory() as d:
            lst = Path(d) / "changed.txt"
            lst.write_text("data/daily/2026-10-20/meta.json\ndata/daily/2026-10-21/pnl.json\n", encoding="utf-8")
            code, out = run(data_guard, "--data-root", str(DATA), "--files-from", str(lst))
        self.assertEqual(code, 1, out)
        self.assertEqual(codes(out), ["pre-public"], out)

    def test_edge_cases(self):
        cases = {
            "missing-field": ({"date": "2026-10-23", "stale": False, "notes": []}, "pre-public"),
            "before-inception": ({"date": "2026-10-23", "public_inception": "2026-11-02", "notes": []}, "pre-public"),
            "bad-format": ({"date": "2026-10-23", "public_inception": "11/02", "notes": []}, "pre-public"),
            "no-meta": (None, "meta"),
        }
        for label, (meta, expected) in cases.items():
            with self.subTest(label), tempfile.TemporaryDirectory() as d:
                day = Path(d) / "2026-10-23"
                day.mkdir()
                if meta is not None:
                    (day / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
                code, out = run(data_guard, "--data-root", d, "data/daily/2026-10-23/positions.json")
                self.assertEqual(code, 1, out)
                self.assertEqual(codes(out), [expected], out)

    def test_outside_date_folder_fails(self):
        code, out = run(data_guard, "--data-root", str(DATA), "data/daily/notes.json")
        self.assertEqual(code, 1, out)
        self.assertEqual(codes(out), ["data-path"], out)


def temp_post(d: str, name: str, body: str, collection: str = "journal") -> Path:
    folder = Path(d) / collection
    folder.mkdir(parents=True, exist_ok=True)
    post = folder / name
    date = name[:10]
    post.write_text(
        f"---\ntitle: 'x'\ndate: {date}\ndesk: 'PnL'\naiDrafted: true\n"
        f"reviewedBy: '구동섭'\ndescription: 'x'\n---\n\n{body}",
        encoding="utf-8",
    )
    return post


class DatedKeyTest(unittest.TestCase):
    """주간 글의 날짜 접두사 출처 주석 <!--YYYY-MM-DD/키경로-->."""

    def test_dated_key_resolves_in_that_folder(self):
        with tempfile.TemporaryDirectory() as d:
            post = temp_post(d, "2026-10-21-weekly-report.md",
                             "월요일 -0.84%<!--2026-10-20/pnl.day.total_pct-->, 화요일 1.11%<!--pnl.day.total_pct-->.\n")
            code, out = run(numbers_match, "--data-root", str(DATA), str(post))
        self.assertEqual(code, 0, out)
        self.assertEqual(codes(out), [], out)

    def test_dated_key_mismatch_and_range(self):
        with tempfile.TemporaryDirectory() as d:
            post = temp_post(d, "2026-10-21-weekly-report.md",
                             "틀린 값 -0.85%<!--2026-10-20/pnl.day.total_pct-->.\n"
                             "범위 밖 1.0%<!--2026-10-13/pnl.day.total_pct-->.\n"
                             "글 날짜 뒤 1.0%<!--2026-10-22/pnl.day.total_pct-->.\n")
            code, out = run(numbers_match, "--data-root", str(DATA), str(post))
        self.assertEqual(code, 1, out)
        found = codes(out)
        self.assertEqual(found.count("mismatch"), 1, out)
        self.assertEqual(found.count("date-range"), 2, out)

    def test_dated_key_checks_that_days_pre_public(self):
        """글 날짜(10-20)는 공개 후여도, 접두사 날짜(10-21)가 공개 전이면 막는다."""
        with tempfile.TemporaryDirectory() as d:
            post = temp_post(d, "2026-10-20-x.md", "1.11%<!--2026-10-21/pnl.day.total_pct-->\n")
            code, out = run(content_lint, "--data-root", str(DATA), str(post))
        self.assertEqual(code, 1, out)
        self.assertIn("pre-public", codes(out), out)


class RehearsalFlagTest(unittest.TestCase):
    """--rehearsal 은 로컬 리허설 전용: pre-public ERROR만 WARN으로 낮춘다."""

    BODY = "화요일 1.11%<!--pnl.day.total_pct-->.\n"  # 2026-10-21 은 공개 전 fixture

    def test_without_flag_pre_public_is_error(self):
        with tempfile.TemporaryDirectory() as d:
            post = temp_post(d, "2026-10-21-weekly-report.md", self.BODY)
            code, out = run(content_lint, "--data-root", str(DATA), str(post))
        self.assertEqual(code, 1, out)
        self.assertIn("pre-public", codes(out), out)

    def test_flag_downgrades_only_pre_public(self):
        with tempfile.TemporaryDirectory() as d:
            post = temp_post(d, "2026-10-21-weekly-report.md", self.BODY)
            code, out = run(content_lint, "--data-root", str(DATA), "--rehearsal", str(post))
            self.assertEqual(code, 0, out)
            self.assertNotIn("pre-public", codes(out), out)
            self.assertIn("pre-public", codes(out, "WARN"), out)
            money = temp_post(d, "2026-10-21-money.md", self.BODY + "평가액 $1,240 였다.\n")
            code, out = run(content_lint, "--data-root", str(DATA), "--rehearsal", str(money))
        self.assertEqual(code, 1, out)
        self.assertIn("money-usd", codes(out), out)  # 다른 규칙은 그대로 ERROR

    def test_ci_workflows_never_use_rehearsal(self):
        workflows = sorted((REPO / ".github" / "workflows").glob("*.y*ml"))
        self.assertTrue(workflows, "워크플로 파일을 찾지 못함")
        for wf in workflows:
            self.assertNotIn("--rehearsal", wf.read_text(encoding="utf-8"), wf.name)
        checks_yml = (REPO / ".github" / "workflows" / "checks.yml").read_text(encoding="utf-8")
        self.assertIn("checks/content_lint.py", checks_yml)  # 검사 자체는 CI에 그대로 있다


class WeekCheckTest(unittest.TestCase):
    """주간 데이터 상태: 휴장일과 누락일 구분, stale, 공개 여부, 기본 주 선택."""

    def make(self, d: str, days: list[str], public_inception: str | None = None, stale: str | None = None) -> Path:
        root = Path(d)
        for day in days:
            (root / day).mkdir(parents=True)
            notes = [] if public_inception else ["pre_public"]
            meta = {"date": day, "stale": day == stale, "public_inception": public_inception, "notes": notes}
            (root / day / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
        return root

    THANKSGIVING = ["2026-11-23", "2026-11-24", "2026-11-25", "2026-11-27"]

    def test_holiday_is_not_missing_and_pre_public_is_rehearsal(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.make(d, self.THANKSGIVING)
            res = week_check.check_week(week_check.pick_week("2026-11-27", root, week_check.load_holidays()), root)
        self.assertEqual(res["holidays"], ["2026-11-26"])
        self.assertEqual(res["missing"], [])
        self.assertEqual(res["mode"], "rehearsal")

    def test_public_week(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.make(d, self.THANKSGIVING, public_inception="2026-11-02")
            code, out = run(week_check, "2026-11-27", "--data-root", str(root))
        self.assertEqual(code, 0, out)
        self.assertIn("모드: public", out)

    def test_week_straddling_inception_is_rehearsal(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.make(d, self.THANKSGIVING, public_inception="2026-11-25")
            res = week_check.check_week(week_check.pick_week("2026-11-27", root, week_check.load_holidays()), root)
        self.assertEqual(res["pre_public"], ["2026-11-23", "2026-11-24"])
        self.assertEqual(res["mode"], "rehearsal")

    def test_missing_or_stale_day_is_no_data(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.make(d, ["2026-11-23", "2026-11-25", "2026-11-27"])
            code, out = run(week_check, "2026-11-27", "--data-root", str(root))
        self.assertEqual(code, 1, out)
        self.assertIn("누락: 2026-11-24", out)
        with tempfile.TemporaryDirectory() as d:
            root = self.make(d, self.THANKSGIVING, stale="2026-11-24")
            code, out = run(week_check, "2026-11-27", "--data-root", str(root))
        self.assertEqual(code, 1, out)
        self.assertIn("모드: no-data", out)

    def test_default_picks_latest_complete_week(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.make(d, self.THANKSGIVING + ["2026-11-30"])  # 11-30(월)만 있는 주는 미완결
            days = week_check.pick_week(None, root, week_check.load_holidays())
        self.assertEqual(days[-1].isoformat(), "2026-11-27")

    def test_bad_last_day_or_unknown_year(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.make(d, self.THANKSGIVING)
            code, out = run(week_check, "2026-11-26", "--data-root", str(root))  # 휴장일
            self.assertEqual(code, 2, out)
            code, out = run(week_check, "2031-01-10", "--data-root", str(root))  # 표에 없는 해
            self.assertEqual(code, 2, out)
            self.assertIn("휴장일 표", out)


if __name__ == "__main__":
    unittest.main()
