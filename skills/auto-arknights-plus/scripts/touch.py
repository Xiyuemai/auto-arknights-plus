"""仅适用于已读图核对的本机 ADB 路线。原图坐标，默认预览，--apply 只执行一步。"""
import argparse
import subprocess
import sys
from device import Device, maa_dir
from screen import size


def step(dev, dimensions, coords, apply=False):
    w, h = dimensions
    if len(coords) not in (2, 4) or any(not (0 <= x < w and 0 <= y < h)
                                        for x, y in zip(coords[::2], coords[1::2])):
        raise ValueError("原图坐标越界")
    if dev.stone or dev.auto:
        raise ValueError("请检查碎石和自动运行设置")
    if size(dev.screenshot()) != (w, h):
        raise ValueError("原图尺寸变化，请重新看图")
    if not apply:
        return "仅预览，页面语义和按钮仍需助手核实"
    if len(coords) == 2:
        dev.tap(*coords)
    else:
        dev.require_game()
        dev.run("shell", "input", "swipe", *map(str, coords), "550")
    return "已发送一次输入，核实页面变化后再操作"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--size", nargs=2, type=int, required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--tap", nargs=2, type=int)
    group.add_argument("--swipe", nargs=4, type=int)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    try:
        print(step(Device(maa_dir()), args.size, args.tap or args.swipe, args.apply))
    except (OSError, KeyError, TypeError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc) if isinstance(exc, ValueError) else "输入结果未确认，请检查现场，不要重试")
