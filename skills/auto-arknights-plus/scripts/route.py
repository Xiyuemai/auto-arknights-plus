"""助手按实际可用的工具传参。只读选择能力路线，可同时检查任务清单，不执行游戏操作。"""
import argparse
from pathlib import Path
import sys
from plan import grouped, read_rows
from preferences import location, load


def route(view=False, desktop=False, adb=False):
    if view and desktop:
        return "A"
    if view and adb:
        return "B"
    return None


def next_step(lane, groups, trial=False):
    if lane not in ("A", "B"):
        raise ValueError("没有可用的游戏操作路线")
    job = ("先用 copilot.py 预检单关，再核实可编辑编队" if lane == "B"
           else "核对作业、难度及 MAA 预览")
    if trial:
        return "单关试抄，先确认目标和消耗，关闭旧代理。" + job
    if groups is None:
        return "未核本期清单，不开战"
    if not groups["先试代理"] and not groups["找作业"]:
        if groups["核对现场"] or groups["先解锁"]:
            return "仅待核或未解锁，不开战"
        return "无通关缺项，不试关、不刷次数，领奖状态另核"
    if groups["先试代理"]:
        return "复核未完成普通关、代理勾选×1、消耗和锁定编队"
    return job


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--trial", action="store_true", help="用户明确要单关试抄，与活动清单分开")
    p.add_argument("--view", action="store_true", help="助手能实际辨认当前画面")
    p.add_argument("--desktop", action="store_true", help="能控制 Windows 上的 MAA 和模拟器界面")
    p.add_argument("--adb", action="store_true", help="具备本机目标设备截图和触控通道")
    p.add_argument("--tasks", type=Path, help="已核对账号和期次的本地 CSV")
    p.add_argument("--mode", choices=("new", "rerun"))
    p.add_argument("--proxy", choices=("first", "skip"))
    args = p.parse_args()
    if args.trial and (args.tasks or args.mode or args.proxy):
        p.error("单关试抄不使用活动队列或旧代理")
    if bool(args.tasks) != bool(args.mode):
        p.error("--tasks 与 --mode 必须一起提供")
    lane = route(args.view, args.desktop, args.adb)
    if lane is None:
        reason = "无法核实画面" if not args.view else "缺少桌面控制或 ADB 触控"
        sys.exit(f"无法操作游戏，{reason}。仅查询时直接运行查询脚本。")
    groups = None
    if args.tasks:
        proxy = args.proxy or (load(location()) or {}).get("proxy", "first")
        groups = grouped(read_rows(args.tasks), args.mode, proxy_first=proxy == "first")
    print(lane, next_step(lane, groups, args.trial))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        sys.exit(f"无法确认清单，不开战。{str(exc)[:100]}")
