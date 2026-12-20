"""默认未许之地，其他活动需指定已核对的布局和标题。默认只读，明确 --apply 才会领取。"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

from device import Device, maa_dir

# 相对 800×450 标注，原始截图必须正好是 1600×900。
TITLE = "浮空舱检修单"
REGIONS = {
    "title": [(342, 27, 434, 46), (344, 30, 430, 44), (340, 25, 440, 47)],
    "claim": [(634, 95, 699, 121), (632, 97, 697, 116)],
    "notice": [(391, 92, 612, 121), (395, 94, 613, 118)],
    "reward": [(354, 83, 448, 111), (361, 86, 440, 108)],
    "unit": [(238, 308, 375, 361), (239, 311, 363, 358)],
    "duplicate": [(721, 208, 795, 230), (724, 211, 790, 227), (704, 209, 784, 229)],
}


class Recognizer:
    def __init__(self, root):
        import cv2
        import numpy as np
        import onnxruntime as ort
        self.cv = cv2
        self.np = np
        folder = root / "resource/PaddleOCR/rec"
        self.keys = [""] + (folder / "keys.txt").read_text("utf-8-sig").splitlines() + [" "]
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        try:
            self.net = ort.InferenceSession(str(folder / "inference.onnx"), opts,
                                            providers=["CPUExecutionProvider"])
        except Exception as exc:
            raise ValueError("无法加载 MAA 中文识别模型，检查本地资源") from exc
        self.input = self.net.get_inputs()[0].name
        if self.net.get_outputs()[0].shape[-1] != len(self.keys):
            raise ValueError("字典和模型版本不匹配")

    def decode(self, raw):
        image = self.cv.imdecode(self.np.frombuffer(raw, self.np.uint8), 1)
        if image is None or image.shape[:2] != (900, 1600):
            raise ValueError("只支持 1600×900 的游戏截图")
        return image

    def read(self, crop):
        width = round(crop.shape[1] * 48 / crop.shape[0])
        x = self.cv.resize(crop, (width, 48)).astype("float32") / 127.5 - 1
        probs = self.net.run(None, {self.input: x.transpose(2, 0, 1)[None]})[0][0]
        seq = probs.argmax(1)
        indexes = [i for i, k in enumerate(seq) if k and (not i or k != seq[i-1])]
        if not indexes or probs[indexes].max(axis=1).mean() < 0.86:
            return ""
        return "".join(self.keys[seq[i]] for i in indexes).replace(" ", "")

    def classify(self, raw):
        image = self.decode(raw)

        def match(key, text):
            for x, y, right, bottom in REGIONS[key]:
                if text in self.read(image[2*y:2*bottom, 2*x:2*right]):
                    return True
            return False

        if match("reward", "获得物资"):
            return "loot"
        if match("unit", "天空盒") and match("duplicate", "重复获得"):
            return "operator"
        if not match("title", TITLE):
            return "unknown"
        button = match("claim", "一键领取")
        notice = match("notice", "已完成待领取")
        # 同时核对红色任务横幅和青色圆形按钮，避免弹窗遮罩下误点。
        red = image[184:239, 935:1070]
        blue = image[163:263, 1390:1490]
        banner = ((red[:, :, 2] > 140) & (red[:, :, 1] < 117)).mean() > 0.35
        circle = ((blue[:, :, 0] > 120) & (blue[:, :, 1] > 110)
                  & (blue[:, :, 2] < 105)).mean() > 0.09
        if button and notice and banner and circle:
            return "ready"
        if button or notice or banner or circle:
            return "uncertain"
        return "no_banner"


class ActivityLayout:
    """只接受本机核实过的三个文字框，点击位置只能是领取文字中心。"""
    def __init__(self, config, expected):
        if not isinstance(config, dict) or set(config) != {"size", "title", "notice", "button"}:
            raise ValueError("布局字段不匹配")
        size = config["size"]
        if (not isinstance(size, list) or len(size) != 2 or
                not all(type(n) is int and 360 <= n <= 7680 for n in size)):
            raise ValueError("原图尺寸无效")
        self.size = tuple(size)
        self.boxes = []
        for key in ("title", "notice", "button"):
            item = config[key]
            if (not isinstance(item, list) or len(item) != 5 or not isinstance(item[0], str)
                    or not all(type(v) is int for v in item[1:])):
                raise ValueError("需要文字和四个整数坐标")
            text, x, y, r, b = item
            if (not (0 <= x < r <= size[0] and 0 <= y < b <= size[1])
                    or not 8 <= b-y <= size[1]/6 or not 1 <= (r-x)/(b-y) <= 24):
                raise ValueError("识别框越界或比例异常")
            if key == "title" and (text != expected or len(text.strip()) < 4):
                raise ValueError("活动任务页标题不一致或过短")
            if key == "notice" and (not any(t in text for t in ("待领取", "可领取", "可以领取"))
                                    or any(t in text for t in ("无", "没有", "不可", "未达", "尚未", "不能"))):
                raise ValueError("缺少待领取提示")
            if key == "button" and (text not in ("一键领取", "全部领取")
                                    or r-x > size[0]/4 or b-y > size[1]/8):
                raise ValueError("仅支持明确的批量领取按钮")
            for _, left, top, right, bottom in self.boxes:
                if max(x, left) < min(r, right) and max(y, top) < min(b, bottom):
                    raise ValueError("识别框不能重叠")
            self.boxes.append(item)
        self.point = ((x+r)//2, (y+b)//2)

    def classify(self, model, raw):
        image = model.cv.imdecode(model.np.frombuffer(raw, model.np.uint8), 1)
        if image is None or image.shape[:2][::-1] != self.size:
            return "wrong_size"
        for text, x, y, r, b in self.boxes:
            if model.read(image[y:b, x:r]) != text:
                return "unknown"
        return "ready"


def claim_activity(device, model, layout, apply=False, pause=time.sleep):
    page = layout.classify(model, device.screenshot())
    if page == "ready":
        pause(.45)
        if layout.classify(model, device.screenshot()) != page:
            page = "unstable"
    if page == "ready" and apply:
        device.tap(*layout.point)
        # 各活动结算页不同，不能假定成功或点击后续弹窗。
        return {"page": "manual_review", "claimed": None, "clicks": 1}
    return {"page": page, "claimed": False, "clicks": 0}


def run(device, model, apply=False, pause=time.sleep):
    def observe():
        return model.classify(device.screenshot())

    def stable():
        first = observe()
        pause(.45)
        return first if observe() == first else "unstable"

    initial = stable()
    if initial != "ready" or not apply:
        return {"page": initial, "claimed": False, "clicks": 0}
    device.tap(1438, 212)
    clicks = 1
    unit_seen = loot_seen = False
    for _ in range(16):
        pause(1.3)
        state = observe()
        if state == "operator" and not unit_seen and not loot_seen and stable() == state:
            device.tap(808, 548)
            unit_seen = True
            clicks += 1
        elif state == "loot" and not loot_seen and stable() == state:
            device.tap(800, 802)
            loot_seen = True
            clicks += 1
        elif state == "no_banner" and loot_seen and stable() == state:
            return {"page": "verified", "claimed": True, "clicks": clicks}
    return {"page": "manual_review", "claimed": None, "clicks": clicks}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="在当前已核对的任务页点击一次领取")
    mode.add_argument("--image", type=Path, help="离线识别一张截图，不调用 ADB")
    parser.add_argument("--layout", type=Path, help="本地活动领奖布局 JSON")
    parser.add_argument("--title", help="现场核实的完整任务页标题，必须与布局一致")
    args = parser.parse_args()
    if (args.layout is None) != (args.title is None):
        parser.error("--layout 和 --title 必须同时提供")
    layout = None
    if args.layout:
        layout = ActivityLayout(json.loads(args.layout.read_text("utf-8-sig")), args.title)
    root = maa_dir()
    model = Recognizer(root)
    if args.image:
        raw = args.image.read_bytes()
        page = layout.classify(model, raw) if layout else model.classify(raw)
        report = {"page": page, "clicks": 0}
    else:
        dev = Device(root)
        if args.apply and (dev.auto or dev.stone):
            raise ValueError("核对 MAA 自动运行与碎石开关后再继续")
        report = claim_activity(dev, model, layout, args.apply) if layout else run(dev, model, args.apply)
    print(json.dumps(report, ensure_ascii=False))
    if args.apply:
        return 0 if report["page"] == "verified" else 2
    return 0 if report["page"] in ("ready", "no_banner") else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except subprocess.SubprocessError:
        sys.exit("设备无响应或 ADB 未连接，请查看当前画面。不要盲目重试。")
    except (ImportError, ValueError, OSError, KeyError) as exc:
        sys.exit(f"暂停，请核对现场和依赖。{exc}")
