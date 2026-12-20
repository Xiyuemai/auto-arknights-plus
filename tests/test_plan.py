import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"skills/auto-arknights-plus/scripts"))
from plan import plan, COLUMNS
from find import match


def row(level="普通", result="待打", goal="通关"):
    return dict(zip(COLUMNS, ["TEST-1", level, goal, result, "", "", ""]))


class TestPlan(unittest.TestCase):
    def test_modes(self):
        rows = [row(), row("突袭")]
        self.assertEqual(len(plan(rows,"rerun")["先试代理"]), 1)
        self.assertEqual(len(plan(rows,"new")["找作业"]), 2)
        with self.assertRaises(ValueError):
            plan(rows*2,"new")

    def test_skip_retry(self):
        for result in ("代理失误", "无代理"):
            self.assertTrue(plan([row(result=result)],"rerun")["找作业"])
        self.assertTrue(plan([row(goal="累计")],"new")["跳过"])
        self.assertTrue(plan([row(result="二星",goal="三星")],"rerun")["找作业"])
        self.assertTrue(plan([row(result="三星",goal="特殊")],"rerun")["核对现场"])

    def test_roster(self):
        owned = {"甲":{"elite":2,"level":30},"乙":{"elite":1,"level":70}}
        self.assertTrue(match({"opers":[{"name":"甲","requirements":{"level":60}}]},owned)[0])
        self.assertTrue(match({"opers":[{"name":"乙","skill":3}]},owned)[0])
        slots = {"groups":[{"opers":[{"name":"甲"},{"name":"乙"}]},{"opers":[{"name":"甲"}]}]}
        self.assertEqual(match(slots,owned), ([],["乙","甲"]))
