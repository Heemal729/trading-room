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


if __name__ == "__main__":
    unittest.main()
