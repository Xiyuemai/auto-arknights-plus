"""离线自检，--live 额外检查当前已连接的设备。不启动游戏，不发送触控。"""
import argparse
from datetime import datetime
import re
import struct
import subprocess
import sys
from device import Device, maa_dir, read


def parse_time(value):
    # .NET 时间戳可含七位小数，兼容 Python 3.10。
    value = re.sub(r"\.(\d+)", lambda m: "." + m[1][:6].ljust(6, "0"), value)
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def roster_status(root, before=None):
    path = root / "data/OperBoxData.json"
    if not path.is_file():
        raise ValueError("暂无干员记录，可由助手使用 MAA 干员识别")
    box = read(path)
    count = sum(bool(o.get("own")) for o in box["own_opers"])
    if not box.get("done") or not count:
        raise ValueError("识别未完成或名单为空")
    stamp = box.get("syncTime")
    if before is not None:
        if not stamp or box.get("source") != "local":
            raise ValueError("未确认本次 MAA 本地扫描结果")
        current = parse_time(stamp)
        if before != "none" and current <= parse_time(before):
            raise ValueError("同步时间没有更新，不能沿用上次完成记录")
    return f"{count} 名干员，识别时间 {stamp or '未知'}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--strict", action="store_true", help="将可选 OCR 缺失视为检查失败")
    parser.add_argument("--verify-after", metavar="原同步时间", help="仅校验识别结果，首次无文件时用 none")
    args = parser.parse_args()
    root = maa_dir()
    if sys.version_info < (3, 10):
        raise ValueError("请使用 Python 3.10 或更新版本")
    issues = []

    def probe(name, func, optional=False):
        try:
            print(f"[通过] {name}  {func()}")
        except (ValueError, OSError, KeyError, TypeError, ImportError, RuntimeError,
                AttributeError, subprocess.SubprocessError) as e:
            if optional and not args.strict:
                print(f"[可选不可用] {name}  {type(e).__name__}，见 setup.md 的图像识别步骤")
                return
            issues.append(name)
            msg = "检查设备连接、ADB 授权和前台游戏" if isinstance(e, subprocess.SubprocessError) else str(e)
            print(f"[待处理] {name}  {msg[:120]}")

    if args.verify_after is not None:
        probe("本次干员识别", lambda: roster_status(root, args.verify_after))
        return int(bool(issues))

    def roster():
        maps = read(root / "resource/Arknights-Tile-Pos/overview.json")
        if not maps:
            raise ValueError("本地地图为空")
        return roster_status(root) + "，请核对是否属于当前账号"

    def model():
        from claim import Recognizer
        Recognizer(root)
        return "本地中文 OCR 已加载"

    def control():
        dev = Device(root)
        if dev.stone or dev.auto:
            raise ValueError("请检查碎石与启动后自动运行开关，关闭后再交给助手操作")
        if not (root / "MaaCore.dll").is_file():
            raise ValueError("请检查 MAA 安装目录内的 MaaCore.dll")
        return f"{dev.client}，{dev.serial}，触控 {dev.touch}。请在 MAA 实测触控和截图"

    def live():
        raw = Device(root).screenshot()
        if not raw.startswith(b"\x89PNG\r\n\x1a\n") or len(raw) < 24:
            raise ValueError("截图不是 PNG")
        w, h = struct.unpack(">II", raw[16:24])
        extra = "" if (w, h) == (1600, 900) else "，不使用固定领奖脚本"
        return f"游戏包在前台，截图 {w}×{h}{extra}。大厅、登录、弹窗与队伍均未核实"

    probe("作业匹配", roster)
    probe("控制配置", control)
    probe("本地 OCR", model, optional=True)
    if args.live:
        probe("在线检查", live)
    return int(bool(issues))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError) as exc:
        sys.exit(str(exc))
