"""读取当期清单，只显示下一批。--search 才查询作业站，不控制游戏。"""
import argparse
from pathlib import Path
import re
import sys

import find
from plan import grouped, read_rows
from preferences import load, location


def shortlist(row, box, cache):
    code, level = (row[k].strip() for k in ("关卡", "难度"))
    if level not in ("普通", "突袭"):
        return "特殊难度待核"
    stage = find.resolve(code)
    sid = stage["stageId"]
    if sid.startswith(("tough_", "easy_")) or sid.endswith("#f#"):
        return "环境待核"
    if sid not in cache:
        cache[sid] = find.api("copilot/query", levelKeyword=sid, page=1, limit=50,
                              orderBy="views", desc="true")["data"]
    excluded = set(re.findall(r"[0-9]+", row.get("作业号") or ""))
    choices = {}
    for key, item, _, team, missing, _, _ in find.candidates(cache[sid], sid, level == "突袭", box):
        number = str(item["id"])
        if (number in excluded or not re.fullmatch(r"[1-9][0-9]*", number)
                or not team or missing or (key[0] and level == "突袭")):
            continue
        choices[number] = key
    # 列表接口常省略动作和难度。查详情时再核验，不能直接开战。
    best = sorted(choices, key=choices.get)[:2]
    return " ".join("maa://" + n + (" 待核难度" if choices[n][0] else "") for n in best) or "本页无明确匹配，单查"


def report(groups, search=False, limit=4):
    yield " ".join(f"{name}{len(items)}" for name, items in groups.items() if items)
    for name in ("先试代理", "找作业", "核对现场", "先解锁"):
        items = groups[name][:limit]
        if items:
            break
    else:
        return
    if not search or name != "找作业":
        yield name + " " + "、".join(label[:48] for _, label in items)
        return
    roster = find.read("data/OperBoxData.json")
    box = {v["name"]: v for v in roster["own_opers"] if v.get("own")}
    if not roster.get("done") or not box:
        raise ValueError("未确认干员库，请先识别或用 find.py --no-roster")
    cache = {}
    for row, label in items:
        try:
            result = shortlist(row, box, cache)
        except (KeyError, TypeError, ValueError, OSError, AttributeError, IndexError) as exc:
            result = "单查 " + type(exc).__name__
        yield f"{label[:48]} {result}"


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("csv_file", type=Path)
    p.add_argument("--mode", required=True, choices=("new", "rerun"))
    p.add_argument("--proxy", choices=("first", "skip"))
    p.add_argument("--search", action="store_true")
    p.add_argument("--limit", type=int, default=4, choices=range(1, 9))
    args = p.parse_args()
    proxy = args.proxy or (load(location()) or {}).get("proxy", "first")
    groups = grouped(read_rows(args.csv_file), args.mode, proxy_first=proxy == "first")
    for line in report(groups, args.search, args.limit):
        print(line)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError) as exc:
        sys.exit(f"暂停批次，请核对清单及干员库。{str(exc)[:100]}")
