"""按本期任务清单生成待办，不连接设备，不消耗理智。"""
import argparse
import csv
from pathlib import Path
import sys
from preferences import location, load

COLUMNS = ("关卡", "难度", "任务要求", "结算", "方式", "作业号", "说明")


def grouped(rows, mode, *, proxy_first=True):
    queue = {"先解锁": [], "核对现场": [], "先试代理": [], "找作业": [], "已完成": [], "跳过": []}
    seen = set()
    for i, row in enumerate(rows, 2):
        code, level, goal, result, method, job, note = [str(row.get(k) or "").strip() for k in COLUMNS]
        key = (code, level)
        if not code or not level or key in seen:
            raise ValueError(f"第 {i} 行缺少关卡或难度，或重复。合并同关同难度的要求")
        seen.add(key)
        if goal in ("累计", "剧情", "教学"):
            group = "跳过"
        elif goal not in ("通关", "三星", "特殊"):
            raise ValueError(f"第 {i} 行任务要求未知，请用 通关、三星、特殊、剧情、教学、累计")
        elif result == "任务已达成" or (goal != "特殊" and
                (result == "三星" or (goal == "通关" and result in ("二星", "通关")))):
            group = "已完成"
        elif result == "未解锁":
            group = "先解锁"
        elif goal == "特殊" or result in ("待核", "作业失败"):
            group = "核对现场"
        elif result not in ("待打", "二星", "通关", "无代理", "代理失误"):
            raise ValueError(f"第 {i} 行结算不明确，先填待核")
        elif (mode == "rerun" and proxy_first and level == "普通" and result == "待打"
              and method != "找作业"):
            group = "先试代理"
        else:
            group = "找作业"
        extra = f" 换掉 {job}" if result == "作业失败" and job else ""
        queue[group].append((row, f"{code} {level} {goal}{extra}"))
    if not seen:
        raise ValueError("清单为空，请先核对活动页")
    return queue


def plan(rows, mode, *, proxy_first=True):
    groups = grouped(rows, mode, proxy_first=proxy_first)
    return {k: [label for _, label in v] for k, v in groups.items()}


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as fp:
        rows = csv.DictReader(fp)
        if not set(COLUMNS).issubset(rows.fieldnames or []):
            raise ValueError("请按清单模板填写")
        return list(rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv_file", type=Path)
    p.add_argument("--mode", choices=("new", "rerun"), required=True)
    p.add_argument("--proxy", choices=("first", "skip"), help="只覆盖本次的旧代理偏好")
    args = p.parse_args()
    try:
        rows = read_rows(args.csv_file)
        proxy = args.proxy or (load(location()) or {}).get("proxy", "first")
        for name, group in plan(rows, args.mode, proxy_first=proxy == "first").items():
            summary = "、".join(group) if name not in ("已完成", "跳过") else ""
            print(name, len(group), summary)
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
