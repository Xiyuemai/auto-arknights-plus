import contextlib
import io
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/auto-arknights-plus/scripts"
sys.path.insert(0, str(SCRIPTS))
import bootstrap
import doctor
import find
import route
import screen
import touch
from plan import grouped


def task(done="待打"):
    return dict(关卡="XX-1", 难度="普通", 任务要求="通关", 结算=done)


class TestCapabilities(unittest.TestCase):
    def test_routes(self):
        self.assertEqual(route.route(True, True, True), "A")
        self.assertEqual(route.route(True, False, True), "B")
        self.assertEqual(route.route(True, True, False), "A")
        for tools in [(False, True, True), (False, False, True), (False, True, False),
                      (False, False, False), (True, False, False)]:
            self.assertIsNone(route.route(*tools))
        with self.assertRaises(ValueError):
            route.next_step(None, grouped([task()], "rerun"))
        for mode, state in (("new", "待打"), ("rerun", "无代理"), ("rerun", "代理失误")):
            items = grouped([task(state)], mode)
            self.assertIn("copilot.py", route.next_step("B", items))
            self.assertIn("预览", route.next_step("A", items))

    def test_unavailable_control_stops_before_planning(self):
        for flags in ([], ["--desktop"], ["--adb"], ["--view"]):
            args = ["route.py", *flags, "--tasks", "sample.csv", "--mode", "rerun"]
            with patch.object(sys, "argv", args), patch("route.read_rows") as read, \
                    patch("route.load") as load, self.assertRaises(SystemExit) as stop:
                route.main()
            self.assertTrue(stop.exception.code)
            read.assert_not_called()
            load.assert_not_called()

    def test_no_practice_on_complete(self):
        rows = [task("三星"), dict(关卡="次数", 难度="普通", 任务要求="累计", 结算="待打")]
        for lane in ("A", "B"):
            self.assertIn("不试关", route.next_step(lane, grouped(rows, "rerun")))
            for state in ("待核", "未解锁", "作业失败"):
                self.assertIn("不开战", route.next_step(lane, grouped([task(state)], "rerun")))

    def test_variants(self):
        data = {s: dict(code="TEST", stageId=s) for s in ("main_x", "main_x#s", "main_x#f#")}
        with patch("find.read", return_value=data):
            self.assertEqual(find.resolve("TEST")["stageId"], "main_x")
            self.assertEqual(find.resolve("main_x#s")["stageId"], "main_x#s")
            data["another"] = dict(code="TEST", stageId="other")
            with self.assertRaises(ValueError):
                find.resolve("TEST")

    def test_preference_processes(self):
        with tempfile.TemporaryDirectory() as temp:
            def call(*args):
                return subprocess.check_output([sys.executable, "-B", str(SCRIPTS/"preferences.py"), *args],
                    encoding="utf-8", env=dict(os.environ, LOCALAPPDATA=temp, PYTHONUTF8="1"))
            first = call("--status")
            self.assertIn("建议重新", first)
            self.assertNotIn("吗？", first)
            self.assertEqual(list(Path(temp).iterdir()), [])
            call("save", "--medicine", "never")
            self.assertIn("不用理智药", call("--status"))

    def test_optional_ocr(self):
        with tempfile.TemporaryDirectory() as tmp, patch("doctor.maa_dir", return_value=Path(tmp)), \
                patch("doctor.Device") as create, patch("doctor.read", return_value={"map":1}), \
                patch("doctor.roster_status", return_value="ok"), \
                patch("claim.Recognizer", side_effect=ImportError), contextlib.redirect_stdout(io.StringIO()):
            (Path(tmp)/"MaaCore.dll").touch()
            create.return_value.auto = create.return_value.stone = False
            for options, expected in [([], 0), (["--strict"], 1)]:
                with patch.object(sys, "argv", ["doctor.py", *options]):
                    self.assertEqual(doctor.main(), expected)
            create.return_value.stone = True
            with patch.object(sys, "argv", ["doctor.py"]):
                self.assertEqual(doctor.main(), 1)


class TestAdb(unittest.TestCase):
    def test_point(self):
        self.assertEqual(screen.point((1600,900), (1080,600,540,300)), (800,450))
        for bad in [(0,600,0,0), (900,900,150,200), (1080,600,1080,20)]:
            with self.assertRaises(ValueError):
                screen.point((1600,900), bad)

    def test_touch(self):
        dev = Mock(auto=False, stone=False)
        dev.screenshot.return_value = b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR" + struct.pack(">II",1280,720)
        touch.step(dev, (1280,720), (200,200))
        for dims, pos in [((800,600), (1,1)), ((1280,720), (1280,32)), ((1280,720), (0,1,-2,3))]:
            with self.assertRaises(ValueError):
                touch.step(dev, dims, pos, True)
        dev.tap.assert_not_called()
        dev.run.assert_not_called()
        touch.step(dev, (1280,720), (20,20), True)
        dev.tap.assert_called_once_with(20,20)
        dev.stone = True
        with self.assertRaises(ValueError):
            touch.step(dev, (1280,720), (20,20), True)

    def test_bootstrap(self):
        vm = dict(index=3, adb_host_ip="127.0.0.1", adb_port=5555, is_process_started=False,
                  is_android_started=False)
        root = Path.cwd()
        dev = Mock(adb=root/"shell/adb.exe", connection="MuMuEmulator12", serial="127.0.0.1:5555",
                   auto=False, stone=False, starts_emulator=False, package="test.game")
        with self.assertRaises(ValueError):
            bootstrap.instance({"3":vm, "4":vm},dev.serial)
        with patch.object(Path, "is_file", return_value=True), patch("bootstrap.running_root") as current, \
                patch("bootstrap.command") as cmd, patch("bootstrap.subprocess.Popen") as spawn, \
                patch("bootstrap.time.sleep"), contextlib.redirect_stdout(io.StringIO()):
            current.return_value = None
            cmd.return_value = json.dumps({"3":vm})
            bootstrap.prepare(root,dev)
            self.assertEqual(cmd.call_count,1)
            self.assertEqual(cmd.call_args.args[1:3],("info","-v"))
            spawn.assert_not_called()
            dev.run.assert_not_called()
            ready = json.dumps({"3":dict(vm, is_process_started=True, is_android_started=True)})
            cmd.side_effect = [cmd.return_value, b"",ready,b"",b""]
            current.side_effect = [None,None,root]
            dev.run.side_effect = [b"1",b"focus u0 com.android.launcher3/Home"]
            bootstrap.prepare(root,dev,True)
            spawn.assert_called_once()
            self.assertEqual(cmd.call_args.args[-3:],("launch","-pkg","test.game"))
            cmd.reset_mock()
            cmd.side_effect = [ready,ready,b""]
            current.side_effect = [root,root]
            dev.run.side_effect = [b"1",b"focus u0 test.game/Main"]
            bootstrap.prepare(root,dev,True)
            spawn.assert_called_once()
            self.assertNotIn("launch",str(cmd.call_args_list))
