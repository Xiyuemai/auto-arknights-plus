import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/auto-arknights-plus/scripts"))
import batch
import claim
import watch
from plan import grouped


def task(code="XX-1", level="普通", result="待打", jobs=""):
    return dict(关卡=code, 难度=level, 任务要求="三星", 结算=result, 作业号=jobs)


def candidate(n, difficulty=None, skill=1):
    data = dict(stage_name="sample", opers=[dict(name="甲", skill=skill)])
    if difficulty is not None:
        data["difficulty"] = difficulty
    return dict(type="PRTS", available=True, id=n, content=json.dumps(data))


class BatchTest(unittest.TestCase):
    def test_proxy_first(self):
        rows = [task("XX-" + str(i)) for i in range(12)] + [task("XX-EX-1", result="无代理")]
        with patch("find.read", side_effect=AssertionError("代理轮不联网查库")):
            lines = list(batch.report(grouped(rows, "rerun"), search=True))
            self.assertEqual(len(lines), 2)
            self.assertEqual(lines[1].count("XX-"), 4)
            self.assertNotIn("EX", lines[1])
        self.assertIn("找作业13", next(batch.report(grouped(rows, "new"))))

    def test_search(self):
        rows = [task(result="代理失误", jobs="10 11"), task(level="突袭"), task("XX-2", result="三星")]
        box = dict(done=True, own_opers=[dict(name="甲", own=True, elite=1, level=60)])
        catalog = [candidate(10, 1), candidate(11, 1), candidate(12, 2), candidate(13, 1, 3),
                   candidate(14), candidate(15, 1), candidate(16)]
        with patch("find.read", return_value=box), patch("find.resolve", return_value={"stageId": "sample"}), \
                patch("find.api", return_value={"data": catalog}) as api:
            lines = list(batch.report(grouped(rows, "rerun"), search=True))
            self.assertEqual(api.call_count, 1)
            self.assertEqual(len(lines), 3)
            self.assertTrue(lines[1].endswith("maa://15 maa://14 待核难度"))
            self.assertTrue(lines[2].endswith("maa://12"))

    def test_no_replay(self):
        rows = [task(result="作业失败", jobs="10"), task("XX-2", result="未解锁")]
        lines = list(batch.report(grouped(rows, "new"), search=True))
        self.assertIn("核对现场", lines[1])
        self.assertNotIn("maa://", lines[1])

    def test_delta(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "test.log"
            log.write_bytes(b"_callback | AllTasksCompleted\n")
            mark = watch.cursor(log)
            self.assertIn("到时", watch.watch(log, mark, 0))
            with log.open("ab") as f:
                f.write(b"_callback | TaskChainCompleted\n_callback | AllTasksCompleted\n")
            self.assertIn("队列结束 已结束任务链1", watch.watch(log, mark, 0))
            mark = watch.cursor(log)
            with log.open("ab") as f:
                f.write(b"_callback | SubTaskError\n_callback | AllTasksCompleted\n")
            self.assertIn("异常", watch.watch(log, mark, 0))
            log.write_bytes(b"")
            self.assertIn("轮换", watch.watch(log, mark, 0))


CONFIG = dict(size=[1280, 720], title=["活动任务清单", 300, 60, 520, 106],
              notice=["已完成待领取", 250, 220, 470, 266], button=["一键领取", 900, 220, 1050, 266])


class LayoutTest(unittest.TestCase):
    def test_bounds(self):
        for changes in (dict(title=["另一活动清单", 300, 60, 520, 106]),
                        dict(button=["一键领取", 900, 200, 1300, 248]),
                        dict(button=["确认购买", 900, 200, 1050, 248]),
                        dict(button=["一键领取", 300, 60, 450, 100]),
                        dict(notice=["暂无可领取", 250, 220, 470, 266]),
                        dict(tap=[3, 5])):
            with self.assertRaises(ValueError):
                claim.ActivityLayout({**CONFIG, **changes}, "活动任务清单")

    def test_tap(self):
        layout = claim.ActivityLayout(CONFIG, "活动任务清单")
        for states, apply, clicks in [(["ready", "unknown"], True, 0), (["unknown"], True, 0),
                                      (["ready"]*2, False, 0), (["ready"]*2, True, 1)]:
            dev = Mock()
            layout.classify = Mock(side_effect=states)
            result = claim.claim_activity(dev, None, layout, apply, lambda _: None)
            self.assertEqual(dev.tap.call_count, clicks)
            if clicks:
                dev.tap.assert_called_once_with(975, 243)
                self.assertIsNone(result["claimed"])
                self.assertEqual(result["page"], "manual_review")

    @unittest.skipUnless(os.getenv("ARK_MAA_DIR") and os.getenv("ARK_TEST_FONT"), "需中文模型与字体")
    def test_other_page(self):
        from PIL import Image, ImageDraw, ImageFont
        font = ImageFont.truetype(os.environ["ARK_TEST_FONT"], 32)
        model = claim.Recognizer(Path(os.environ["ARK_MAA_DIR"]))
        layout = claim.ActivityLayout(CONFIG, "活动任务清单")
        for kind in ("ready", "wrong_size", "unknown"):
            img = Image.new("RGB", (1280, 720 if kind != "wrong_size" else 800), "#111111")
            draw = ImageDraw.Draw(img)
            for key in ("title", "notice", "button"):
                text, x, y, r, b = CONFIG[key]
                if kind == "unknown" and key == "title":
                    text = "其他任务清单"
                draw.text(((x+r)//2, (y+b)//2), text, font=font, anchor="mm", fill="white")
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            self.assertEqual(layout.classify(model, buf.getvalue()), kind)
