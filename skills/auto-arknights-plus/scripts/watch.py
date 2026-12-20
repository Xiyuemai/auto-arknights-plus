"""只读 MAA 当前日志增量。启动批次前取游标，启动后 --after 游标 等待一条摘要。"""
import argparse
import re
import sys
import time
from device import maa_dir


def cursor(path):
    st = path.stat()
    return f"{st.st_ino}-{st.st_size}"


def watch(path, mark, seconds, pause=time.sleep):
    inode, offset = map(int, mark.split("-"))
    end = time.monotonic() + seconds
    completed = 0
    warning = ""
    tail = b""
    while True:
        st = path.stat()
        if st.st_ino != inode or st.st_size < offset:
            return "日志已轮换，核对现场"
        if st.st_size - offset > 8 * 1024 * 1024:
            return "日志增量异常，核对现场"
        with path.open("rb") as f:
            f.seek(offset)
            data = f.read(st.st_size - offset)
        offset += len(data)
        *lines, tail = (tail + data).split(b"\n")
        if len(tail) > 1024 * 1024:
            return "日志格式异常，核对现场"
        for line in lines:
            match = re.search(rb"_callback \| (\w+)", line)
            if not match:
                continue
            event = match[1]
            # 编队页预探测失败可能由 BattleStartAll 接续。其他异常仍提前提醒。
            if (event == b"SubTaskError" and re.search(rb'"taskchain"\s*:\s*"Copilot"', line)
                    and re.search(rb'"first"\s*:\s*\[\s*"BattleStartPre"\s*\]', line)):
                warning = " 曾出现 BattleStartPre 探测错误"
                continue
            if event in (b"TaskChainError", b"TaskChainStopped", b"InternalError", b"InitFailed",
                         b"SubTaskError") or re.search(
                    rb'"(?:what|task)"\s*:\s*"(?:Disconnect|Reconnecting|PrtsErrorConfirm|CopilotActionError|MissionFailed)"', line):
                return f"异常待核 {event.decode()} 已结束任务链{completed}"
            if event == b"TaskChainCompleted":
                completed += 1
            if event == b"AllTasksCompleted":
                return f"队列结束 已结束任务链{completed}{warning} 请核对结算"
        if time.monotonic() >= end:
            return f"到时待核 已结束任务链{completed}{warning} 游标 {inode}-{offset-len(tail)}"
        pause(min(5, max(0, end - time.monotonic())))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--after", help="只看此游标后的回调，缺省仅打印新游标")
    p.add_argument("--seconds", default=720, type=int)
    args = p.parse_args()
    if not 1 <= args.seconds <= 900 or (args.after is not None and not re.fullmatch(r"\d+-\d+", args.after)):
        p.error("核对游标和等待时间（1～900 秒）")
    try:
        log = maa_dir() / "debug/asst.log"
        print(watch(log, args.after, args.seconds) if args.after else cursor(log))
    except FileNotFoundError:
        sys.exit("未找到 debug/asst.log，核对 MAA 实例与日志目录。ADB 独立代理无需此监控")
    except (OSError, ValueError):
        sys.exit("日志不可用，请检查 MAA 和队列")
