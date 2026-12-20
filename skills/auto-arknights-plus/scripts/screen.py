"""检查 ADB 原图。默认只报尺寸。可私存一帧或在内存读指定文字框，不自动点击。"""
import argparse
from datetime import datetime
import re
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from device import Device, maa_dir
from preferences import location


def size(raw):
    if len(raw) < 24 or not raw.startswith(b"\x89PNG\r\n\x1a\n") or raw[12:16] != b"IHDR":
        raise ValueError("无法识别 PNG")
    w, h = struct.unpack(">II", raw[16:24])
    if not w or not h:
        raise ValueError("空图片")
    return w, h


def point(original, preview):
    w, h = original
    pw, ph, x, y = preview
    if not (0 <= x < pw and 0 <= y < ph) or abs(pw*h/(ph*w)-1) > .02:
        raise ValueError("坐标越界或画面比例变化，检查裁切和黑边")
    return x*w//pw, y*h//ph


def save(raw, tag="frame"):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", tag):
        raise ValueError("截图标签限 1～40 个字母、数字、下划线或短横线")
    prefix = datetime.now().strftime("%Y%m%d-%H%M%S-") + tag + "-"
    base = location().parent / "runs"
    base.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile(prefix=prefix, suffix=".png", dir=base, delete=False) as f:
        f.write(raw)
        return f.name


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--image", type=Path, help="只用本地 PNG，不连接设备")
    p.add_argument("--save", action="store_true", help="在私有 runs 目录新建一张原图")
    p.add_argument("--tag", help="与 --save 同用，使用简短页面标签")
    p.add_argument("--point", nargs=4, type=int, metavar=("预览宽", "预览高", "X", "Y"))
    p.add_argument("--region", nargs=4, type=int, action="append", metavar=("左", "上", "右", "下"))
    args = p.parse_args()
    if args.tag and not args.save:
        p.error("--tag 需同时传 --save")
    if args.image and args.save:
        p.error("离线图片无需重复保存")
    raw = args.image.read_bytes() if args.image else Device(maa_dir()).screenshot()
    w, h = size(raw)
    print(f"{w}×{h} 页面未判定")
    if args.point:
        print("原图坐标", *point((w, h), args.point))
    if args.save:
        print(save(raw, args.tag or "frame"))
    if args.region:
        from claim import Recognizer
        model = Recognizer(maa_dir())
        image = model.cv.imdecode(model.np.frombuffer(raw, model.np.uint8), 1)
        if image is None or image.shape[:2] != (h, w):
            raise ValueError("图片解码失败")
        for x, y, r, b in args.region:
            if not (0 <= x < r <= w and 0 <= y < b <= h and 0.3 <= (r-x)/(b-y) <= 40):
                raise ValueError("请指定原图内单行文字框")
            print("候选文字", model.read(image[y:b, x:r])[:64] or "UNKNOWN")


if __name__ == "__main__":
    try:
        main()
    except ImportError:
        sys.exit("可选 OCR 不可用，可省略 --region 并用读图工具查看原图")
    except (OSError, KeyError, TypeError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc) if isinstance(exc, ValueError) else "检查截图、ADB 和当前游戏前台")
