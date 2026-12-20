"""在内存构造中文控件与模拟设备，不触达游戏。"""
import io
import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"skills/auto-arknights-plus/scripts"))
from claim import Recognizer, run, TITLE


class FakeDevice:
    def __init__(self, states):
        self.frames = iter(states)
        self.actions = []
        self.current = "unknown"

    def screenshot(self):
        self.current = next(self.frames, self.current)
        return self.current

    def tap(self, *point):
        self.actions.append(point)

    @staticmethod
    def classify(value):
        return value


class TestFlow(unittest.TestCase):
    def execute(self, states, apply=True):
        device = FakeDevice(states)
        result = run(device, device, apply, lambda n: None)
        return result, device.actions

    def test_no_input(self):
        for states, flag in [(["unknown"], True), (["no_banner"], True),
                             (["ready", "unknown"], True), (["ready"], False),
                             (["uncertain"], True), (["loot"], True)]:
            self.assertEqual(self.execute(states, flag)[1], [])

    def test_once_only(self):
        for after in ("ready", "no_banner", "unknown", "uncertain"):
            result, actions = self.execute(["ready"]*2+[after])
            self.assertIsNone(result["claimed"])
            self.assertEqual(actions, [(1438, 212)])

    def test_stuck_popup(self):
        result, taps = self.execute(["ready"]*2+["loot"])
        self.assertIsNone(result["claimed"])
        self.assertEqual(len(taps), 2)

    def test_verified(self):
        for unit in ([], ["operator"]*4):
            result, actions = self.execute(["ready"]*2+unit+["loot"]*3+["no_banner"]*3)
            self.assertTrue(result["claimed"])
            self.assertEqual(len(actions), 3 if unit else 2)


@unittest.skipUnless(os.getenv("ARK_MAA_DIR") and os.getenv("ARK_TEST_FONT"), "指定 MAA 目录和测试中文字体")
class TestOcr(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = Recognizer(Path(os.environ["ARK_MAA_DIR"]))

    def render(self, state):
        from PIL import Image, ImageDraw, ImageFont
        pic = Image.new("RGB", (1600,900), "#232323")
        draw = ImageDraw.Draw(pic)
        def label(x,y,s,size):
            font = ImageFont.truetype(os.environ["ARK_TEST_FONT"],size)
            draw.text((2*x,2*y),s,fill="white",font=font,anchor="mm")
        if state == "loot":
            label(400,97,"获得物资",32)
        elif state == "operator":
            label(305,334,"天空盒",61)
            label(757,218,"重复获得",21)
        else:
            label(387,36,TITLE if state != "other" else "日常任务",24)
            if state != "empty":
                draw.rectangle((561,144,1552,282),fill="#be2437")
                draw.ellipse((1393,165,1486,258),fill="#1caec0")
                if state != "partial":
                    label(500,106,"当前有多个已完成待领取的任务",25)
                label(665,106,"一键领取",26)
        out = io.BytesIO()
        pic.save(out,format="PNG")
        return out.getvalue()

    def test_layout(self):
        for kind, want in [("other","unknown"), ("ready","ready"), ("empty","no_banner"),
                           ("partial","uncertain"), ("loot","loot"), ("operator","operator")]:
            with self.subTest(kind=kind):
                self.assertEqual(self.model.classify(self.render(kind)), want)
