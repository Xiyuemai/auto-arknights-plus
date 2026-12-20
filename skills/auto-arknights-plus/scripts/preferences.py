"""首次提示与本机偏好。只在用户确认后执行 save，不操作游戏。"""
import argparse
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

REMINDER = "如较长时间未识别干员，则建议重新进行干员识别，以适配更多作业。"
OPTIONS = {
    "medicine": {"allow": "可按需用理智药", "never": "不用理智药", "ask": "用药前询问"},
    "claim": {"auto": "自动领活动任务奖励", "leave": "奖励留给用户", "ask": "领奖前询问"},
    "proxy": {"first": "复刻先试旧代理，失败换作业", "skip": "复刻直接找作业"},
    "squad": {"4": "优先第四队", "1": "优先第一队", "2": "优先第二队",
              "3": "优先第三队", "ask": "编队前询问"},
    "scope": {"clear": "只做通关任务，不刷累计次数", "ask": "每次核对任务范围"},
    "monitor": {"batch": "每10～15分钟或异常时检查", "stage": "每关检查"},
}
DEFAULTS = {k: next(iter(v)) for k, v in OPTIONS.items()}


def location():
    base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".config")
    return base / "auto-arknights-plus" / "preferences.json"


def load(path):
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if (not isinstance(data, dict) or set(data) != set(OPTIONS) or
            any(not isinstance(v, str) or v not in OPTIONS[k] for k, v in data.items())):
        raise ValueError("偏好文件内容异常，请核对后再继续，不自动采用默认设置")
    return data


def save(path, values):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as f:
        json.dump(values, f, ensure_ascii=False, indent=2)
    Path(f.name).replace(path)


def summary(values):
    return "，".join(v[values[k]] for k,v in OPTIONS.items()) + "。不碎石、不兑换商店物品，覆盖已有队伍前先确认。"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--status", action="store_true", help="只读显示偏好，不发起设置")
    cmds = parser.add_subparsers(dest="action")
    change = cmds.add_parser("save", help="首次确认后保存，已有配置只改指定项")
    for k, v in OPTIONS.items():
        change.add_argument("--"+k, choices=list(v))
    args = parser.parse_args()
    if args.status and args.action:
        parser.error("--status 不可与 save 同用")
    path = location()
    values = load(path)
    if args.action == "save":
        changes = {k:getattr(args,k) for k in OPTIONS if getattr(args,k) is not None}
        values = {**(values or DEFAULTS), **changes}
        save(path, values)
    if values is None:
        print(REMINDER)
        print("默认设置为" + summary(DEFAULTS))
        if not args.status:
            print("现在要我用 MAA 识别干员吗？这些默认偏好需要修改吗？")
    else:
        print("已保存的偏好为" + summary(values))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        sys.exit(str(exc))
