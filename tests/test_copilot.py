"""MaaCore 单关入口的隔离测试，不调用真实设备。"""
from contextlib import nullcontext, redirect_stdout
import io
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/auto-arknights-plus/scripts"))
import copilot
import find
import route
import screen

STAGE = dict(code="XX-1", stageId="sample")


def job(**updates):
    content = dict(stage_name="sample", actions=[dict(type="Deploy", name="甲")],
                   opers=[dict(name="甲", skill=1)], minimum_required="v4.0.0")
    content.update(updates)
    return dict(type="PRTS", id=42, available=True, content=json.dumps(content))


def device():
    return Mock(client="Official", serial="127.0.0.1:5555", touch="MiniTouch", connection="General",
                adb="adb.exe", stone=False, auto=False)


class CopilotTest(unittest.TestCase):
    def test_reject_wrong_job(self):
        for row in (job(stage_name="wrong"), job(actions=[]), job(actions=[dict(type="Unknown")]),
                    job(difficulty=2), job(stage_name="sample#f#"), dict(job(), available=False),
                    dict(job(), id=43), dict(job(), type="other")):
            with self.assertRaises(ValueError):
                copilot.select(STAGE, 42, False, row)
        self.assertTrue(copilot.select(STAGE, 42, False, job())[2])
        with self.assertRaises(ValueError):
            copilot.select(STAGE, 42, True, job())
        self.assertFalse(copilot.select(STAGE, 42, True, job(difficulty=2))[2])

    def test_requirements(self):
        text = find.checks(dict(opers=[dict(name="甲", requirements=dict(module=2, skill_level=10))],
                                doc=dict(details="常规备注\n沙盘选择：左左")))
        self.assertIn("甲技10/模2", text)
        self.assertIn("沙盘选择：左左", text)

    def test_receipt(self):
        dev = device()
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            sign = copilot.stamp(dev, STAGE, 42, False, False, job())
            code = copilot.receipt(folder, sign)
            for flags in [(True, False, job()), (False, True, job()), (False, False, job(version=2))]:
                with self.assertRaises(ValueError):
                    copilot.receipt(folder, copilot.stamp(dev, STAGE, 42, *flags), code)
            with patch("copilot.time.time", return_value=10**10), self.assertRaises(ValueError):
                copilot.receipt(folder, sign, code)
            copilot.receipt(folder, sign, code)
            with self.assertRaises(ValueError):
                copilot.receipt(folder, sign, code)

    def test_dry_run_then_one_shot(self):
        dev = device()
        factory = Mock()
        factory.CallBackType = lambda cb: cb
        core = factory.return_value
        core.get_version.return_value = "v6.23.5"
        core.append_task.return_value = 1
        core.running.return_value = False
        def start():
            factory.call_args.kwargs["callback"](10002, b"{}", None)
            return True
        core.start.side_effect = start
        def call(*args):
            out = io.StringIO()
            argv = ["copilot.py", "XX-1", "--id", "42", *args]
            with patch.object(sys, "argv", argv), redirect_stdout(out):
                copilot.main()
            return out.getvalue()
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"LOCALAPPDATA":tmp}), \
                patch("copilot.maa_dir", return_value=Path(tmp)), patch("copilot.Device", return_value=dev), \
                patch("find.resolve", return_value=STAGE), patch("find.api", return_value=job()), \
                patch("copilot.exclusive", return_value=nullcontext()), patch("copilot.time.sleep"), \
                patch("copilot.load_core", return_value=(factory, 2)):
            code = re.search(r"预检码 (\w+)", call())[1]
            dev.require_game.assert_not_called()
            core.connect.assert_not_called()
            core.append_task.assert_not_called()
            core.start.assert_not_called()
            with patch("sys.stderr", io.StringIO()), self.assertRaises(SystemExit):
                call("--apply", code)
            self.assertIn("通关待核", call("--apply", code, "--squad-ready"))
            with self.assertRaises(ValueError):
                call("--apply", code, "--squad-ready")
            core.start.assert_called_once()
            core.connect.assert_called_once_with("adb.exe", dev.serial, "General")
            kind, params = core.append_task.call_args.args
            self.assertEqual(kind, "Copilot")
            self.assertEqual(params["loop_times"], 1)
            self.assertFalse(params["formation"])
            self.assertFalse(params["use_sanity_potion"])
            self.assertEqual(params["support_unit_usage"], 0)

    def test_stop_before_start(self):
        for reason in ("stone", "auto", "wrong_foreground", "connect", "append"):
            dev = device()
            core = Mock()
            if reason in ("stone", "auto"):
                setattr(dev, reason, True)
            elif reason == "wrong_foreground":
                dev.require_game.side_effect = ValueError()
            elif reason == "connect":
                core.connect.return_value = False
            else:
                core.append_task.return_value = 0
            with self.assertRaises(ValueError):
                copilot.run_once(core, dev, 2, {}, set())
            core.start.assert_not_called()

    def test_timeout_and_missing_callback(self):
        core = Mock()
        core.append_task.return_value = 1
        core.running.return_value = True
        with self.assertRaises(TimeoutError):
            copilot.run_once(core, device(), 2, {}, set(), limit=0)
        core.stop.assert_called_once()
        core.running.return_value = False
        for events in [set(), {10000, 10002}]:
            with patch("copilot.time.sleep"), self.assertRaises(ValueError):
                copilot.run_once(core, device(), 2, {}, events)

    def test_trial_is_separate(self):
        self.assertIn("关闭旧代理", route.next_step("B", None, trial=True))
        self.assertIn("不开战", route.next_step("B", None))
        with patch.object(sys, "argv", ["route.py", "--trial", "--mode", "new", "--tasks", "test.csv"]), \
                patch("sys.stderr", io.StringIO()), self.assertRaises(SystemExit):
            route.main()

    def test_frame_tag(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"LOCALAPPDATA":tmp}):
            target = Path(screen.save(b"test", "stage_detail"))
            self.assertIn("-stage_detail-", target.name)
            self.assertEqual(target.read_bytes(), b"test")
            with self.assertRaises(ValueError):
                screen.save(b"test", "../x")
