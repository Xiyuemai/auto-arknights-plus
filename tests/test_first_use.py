import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"skills/auto-arknights-plus/scripts"))
import preferences as prefs
import find
from plan import COLUMNS, plan
from doctor import roster_status


class FirstUse(unittest.TestCase):
    def test_first_then_later(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "prefs.json"
            def call(*args):
                out = io.StringIO()
                with patch("preferences.location",return_value=path), patch.object(sys,"argv",["preferences.py",*args]), contextlib.redirect_stdout(out):
                    prefs.main()
                return out.getvalue()
            self.assertIn("如较长时间未识别干员，则建议重新进行干员识别，以适配更多作业。",call())
            self.assertFalse(path.exists())
            call("save")
            self.assertNotIn(prefs.REMINDER,call())
            self.assertEqual(prefs.load(path)["medicine"], "allow")
            self.assertEqual(prefs.load(path)["claim"], "auto")
            call("save","--medicine","never")
            call("save","--proxy","skip")
            values = prefs.load(path)
            self.assertEqual(values["medicine"],"never")
            self.assertEqual(values["proxy"],"skip")
            row = dict(zip(COLUMNS, ["TEST-1","普通","通关","待打","","",""]))
            self.assertEqual(len(plan([row],"rerun",proxy_first=values["proxy"]=="first")["找作业"]),1)
            path.write_text("{}",encoding="utf-8")
            with self.assertRaises(ValueError):
                call()

    def test_verify_scan(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "data/OperBoxData.json"
            path.parent.mkdir()
            with self.assertRaises(ValueError):
                roster_status(root)
            box = dict(done=True,source="local",own_opers=[dict(own=True)],syncTime="2026-03-02T10:20:19.2364620+08:00")
            path.write_text(json.dumps(box))
            self.assertIn("1 名",roster_status(root,"none"))
            self.assertIn("1 名",roster_status(root,"2026-03-02T10:20:18+08:00"))
            with self.assertRaises(ValueError):
                roster_status(root,box["syncTime"])
            box["done"]=False
            path.write_text(json.dumps(box))
            with self.assertRaises(ValueError):
                roster_status(root,"none")

    def test_skip_scan(self):
        record = dict(type="PRTS",available=True,id=1,content=json.dumps(dict(stage_name="sample",opers=[dict(name="甲",skill=2)])))
        out=io.StringIO()
        with patch("find.resolve",return_value=dict(stageId="sample",code="XX",name="test")), \
             patch("find.read",side_effect=AssertionError("不可读干员库")), \
             patch("find.api",return_value=dict(data=[record],has_next=False)), \
             patch.object(sys,"argv",["find.py","XX","--no-roster"]), contextlib.redirect_stdout(out):
            find.main()
        self.assertIn("甲S2",out.getvalue())
        self.assertIn("未核对持有和练度",out.getvalue())
