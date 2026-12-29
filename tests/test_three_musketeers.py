"""Offline contract checks. No model, skill execution or network access."""

from collections import Counter
from pathlib import Path
import re
import sys
import unittest

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
GUIDE = (SKILL / "SKILL.md").read_text(encoding="utf-8")
CHECKLIST = (SKILL / "references/checklist.md").read_text(encoding="utf-8")
CASES = (HERE / "three_musketeers_cases.md").read_text(encoding="utf-8")
INPUTS, RUBRIC = CASES.split("## 对照判据")
RUBRIC = RUBRIC.split("## 离线核对")[0]


def rows(text, columns):
    results = {}
    for line in text.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells[0] == "编号" or all(re.fullmatch(r":?-+:?", c) for c in cells):
            continue
        key = cells[0]
        if not re.fullmatch(r"T[0-9]+", key) or len(cells) != columns or not all(cells):
            raise ValueError(f"格式错误或缺列 {line}")
        if key in results:
            raise ValueError(f"重复编号 {key}")
        results[key] = cells[1]
    return results


def check_answers(text):
    actual = rows(text, 4)
    expected = rows(RUBRIC, 4)
    errors = []
    for key in sorted(actual.keys() | expected.keys()):
        if actual.get(key) != expected.get(key):
            errors.append(f"{key} 期望 {expected.get(key)}，得到 {actual.get(key)}")
    counts = Counter(actual.values())
    totals = (counts["成立"] + counts["部分成立"], counts["待验证"], counts["撤销"])
    summaries = re.findall(r"^有效发现 *(\d+)，待验证 *(\d+)，撤销 *(\d+) *$", text, re.M)
    if len(summaries) != 1 or tuple(map(int, summaries[0])) != totals:
        errors.append(f"汇总缺失、重复或不一致，应为 {totals}")
    if errors:
        raise ValueError("\n".join(errors))


class ReviewContract(unittest.TestCase):
    def test_entry_and_phases(self):
        self.assertTrue(GUIDE.startswith("---\nname: three-musketeers\ndescription: >-\n"))
        self.assertEqual(re.findall(r"^## Phase (\d+)", GUIDE, re.M), list("012345"))
        self.assertIn("允许零发现", GUIDE)
        self.assertNotRegex(GUIDE + CHECKLIST, r"300[-– ]|5-15|2000-4000|3×5|至少\s*\d+\s*个问题")

    def test_mode_links_and_release_checks(self):
        modes = re.findall(r"^\| (?:⚡ )?([^ |]+) \|", GUIDE.split("## Phase 1")[0], re.M)
        modes = set(modes) - {"模式"}
        self.assertEqual(len(modes), 6)
        for mode in modes:
            self.assertIn(f"## {mode}\n", CHECKLIST)
        self.assertIn("(references/checklist.md#发布前七项检查)", GUIDE)
        gates = CHECKLIST.split("## 发布前七项检查")[1].split("## ")[0]
        self.assertEqual(re.findall(r"^\| (\d+) ", gates, re.M), list("1234567"))

    def test_decisions_and_evidence(self):
        for pair in ("PM ↔ Arch", "QA ↔ PM", "QA ↔ Arch"):
            self.assertIn(pair, GUIDE)
        for decision in ("成立", "部分成立", "待验证", "撤销"):
            self.assertIn(f"| {decision} |", GUIDE)
        for rule in ("L3 或无证据", "概率未知", "建议 → 已采纳 → 已落地 → 验证通过"):
            self.assertIn(rule, GUIDE)

    def test_rubric_accounts_for_all_inputs(self):
        self.assertEqual(rows(INPUTS, 3).keys(), rows(RUBRIC, 4).keys())
        self.assertEqual(set(rows(RUBRIC, 4).values()), {"零发现", "成立", "部分成立", "待验证", "撤销"})
        check_answers(RUBRIC)

    def test_reject_bad_decisions_by_id(self):
        for key, wrong in (("T01", "成立"), ("T02", "成立"), ("T03", "成立"),
                           ("T04", "成立"), ("T05", "成立"), ("T06", "撤销"),
                           ("T07", "待验证"), ("T08", "成立"), ("T09", "撤销"), ("T10", "成立")):
            actual = rows(RUBRIC, 4)[key]
            changed = RUBRIC.replace(f"| {key} | {actual} |", f"| {key} | {wrong} |")
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                check_answers(changed)

    def test_reject_missing_duplicate_and_bad_totals(self):
        line = next(s for s in RUBRIC.splitlines() if s.startswith("| T01 "))
        for bad in (RUBRIC.replace(line, ""), RUBRIC + "\n" + line,
                    RUBRIC.replace("有效发现 4", "有效发现 5"), RUBRIC + "\n有效发现 4，待验证 4，撤销 1"):
            with self.assertRaises(ValueError):
                check_answers(bad)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--answers"]:
        if len(sys.argv) != 3:
            sys.exit("用法 python3 tests/test_three_musketeers.py --answers 答复.md")
        try:
            check_answers(Path(sys.argv[2]).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            sys.exit(str(exc))
        print("编号、裁决和汇总一致。请按判据复核证据、措辞与范围。")
    else:
        unittest.main()
