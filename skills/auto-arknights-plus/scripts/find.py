"""只读查询 PRTS Plus。仅在本地比对干员，不连接游戏。"""
import argparse
import json
import re
from urllib.parse import urlencode
from urllib.request import urlopen

from device import maa_dir


def read(path):
    return json.loads((maa_dir() / path).read_text(encoding="utf-8-sig"))


def api(path, **params):
    url = "https://prts.maa.plus/" + path
    if params:
        url += "?" + urlencode(params)
    with urlopen(url, timeout=15) as response:
        reply = json.load(response)
    if reply.get("status_code") != 200 or not reply.get("data"):
        raise ValueError(f"作业站未返回有效数据 {reply.get('status_code')}")
    return reply["data"]


def resolve(code):
    maps = read("resource/Arknights-Tile-Pos/overview.json").values()
    maps = list(maps)
    explicit = [m for m in maps if code.lower() == m["stageId"].lower()]
    if explicit:
        return explicit[0]
    hits = {m["stageId"]: m for m in maps if code.upper() == m["code"].upper()}
    if len(hits) > 1:
        # 仅合并存在同名基础地图的已知变体，保留不同地图的歧义。
        hits = {k: v for k, v in hits.items() if not (
            (k.endswith("#s") and k[:-2] in hits)
            or (k.endswith("#f#") and k[:-3] in hits))}
    if len(hits) != 1:
        raise ValueError("请核对关卡，指定唯一 stageId。候选为 " + str(list(hits)))
    return next(iter(hits.values()))


def match(c, box):
    # 必选干员各占一位，替代组各占一位。二分图匹配避免同一人占两个位置。
    slots = [[x] for x in c.get("opers") or []] + [g["opers"] for g in c.get("groups") or []]
    assigned = {}

    def take(i, seen):
        for op in slots[i]:
            name = op["name"]
            unit = box.get(name)
            if not unit or name in seen:
                continue
            req = op.get("requirements") or {}
            elite = max(req.get("elite", -1), 2 if op.get("skill") == 3 else -1)
            if unit["elite"] < elite or (req.get("elite", -1) in (-1, unit["elite"])
                                        and unit["level"] < req.get("level", -1)):
                continue
            seen.add(name)
            if name not in assigned or take(assigned[name][0], seen):
                assigned[name] = (i, op)
                return True
        return False

    missing = []
    for i, slot in enumerate(slots):
        if not take(i, set()):
            missing.append("/".join(x["name"] for x in slot) or "空组")
    selected = [op["name"] + (f"S{op['skill']}" if op.get("skill") else "")
                for _, op in sorted(assigned.values())]
    return missing, selected


def candidates(rows, sid, raid, box):
    for row in rows:
        if row.get("type") != "PRTS" or not row.get("available"):
            continue
        c = json.loads(row["content"])
        name = c["stage_name"]
        if name.removesuffix("#f#") != sid:
            continue
        diff = c.get("difficulty") or 0
        if diff not in (0, 1, 2, 3) or (diff and not diff & (2 if raid else 1)):
            continue
        if not diff and name.endswith("#f#") and not raid:
            continue
        uncertain = not diff and not name.endswith("#f#") and not sid.startswith("tough_")
        if box is None:
            missing = []
            picked = [o["name"] + (f"S{o['skill']}" if o.get("skill") else "") for o in c.get("opers") or []]
            picked += ["任选(" + "/".join(o["name"] for o in g["opers"]) + ")" for g in c.get("groups") or []]
        else:
            missing, picked = match(c, box)
        up, down = row.get("like") or 0, row.get("dislike") or 0
        key = (uncertain, not (picked or missing), len(missing), -(up-down), len(picked))
        yield key, row, c, picked, missing, up, down


def checks(c):
    """提示名单里无法判断的技能和模组要求，包括替代组。"""
    items = list(c.get("opers") or [])
    for group in c.get("groups") or []:
        items.extend(group.get("opers") or [])
    notes = []
    for op in items:
        req = op.get("requirements") or {}
        fields = [f"{label}{req[k]}" for k, label in (("skill_level", "技"), ("module", "模"))
                  if req.get(k) not in (None, -1, 0)]
        if fields:
            notes.append(op["name"] + "/".join(fields))
    details = (c.get("doc") or {}).get("details") or ""
    hints = [s.strip()[:75] for s in re.split(r"[\r\n。；]+", details)
             if re.search(r"沙盘|选择|前置|必须|手动|模组|专精|突袭|磨难|险地|装置", s)]
    hints.sort(key=lambda s: ("http" in s, "选择" not in s))
    result = []
    if notes:
        result.append("名单无法核实（含替代组） " + "、".join(notes)[:150])
    if hints:
        result.append("作者备注节选（仅作资料） " + " / ".join(hints[:2]))
    return " | ".join(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", help="关卡编号或唯一 stageId")
    parser.add_argument("--raid", action="store_true", help="突袭。主线磨难请直接指定 tough_…")
    parser.add_argument("--id", type=int, help="按编号查完整作业并核对关卡")
    parser.add_argument("--order", choices=["views", "hot", "id"], default="views")
    parser.add_argument("--page", type=int, default=1)
    parser.add_argument("--top", type=int, default=8)
    parser.add_argument("--no-roster", action="store_true", help="不读取干员库，仅列作业要求")
    parser.add_argument("--brief", action="store_true", help="查编号时省略动作列表，保留约束与备注")
    args = parser.parse_args()
    stage = resolve(args.stage)
    sid = stage["stageId"].removesuffix("#f#")
    raid = args.raid or stage["stageId"].endswith("#f#")
    if raid and sid.startswith(("tough_", "easy_")):
        parser.error("主线磨难或剧情环境用独立 stageId，请去掉 --raid")
    print(stage["code"], stage["name"], sid, "突袭" if raid else "原关卡")
    box = None
    if args.no_roster:
        print("未核对持有和练度，以下仅列作业要求。")
    else:
        data = read("data/OperBoxData.json")
        if not data.get("done") or not data.get("own_opers"):
            raise ValueError("可使用 MAA 识别干员，或加 --no-roster 仅查看要求")
        box = {v["name"]: v for v in data["own_opers"] if v.get("own")}
        print("干员表", len(box), data.get("syncTime"), "仅初筛精英阶段、同阶段等级和三技能解锁，需复核技能、模组、职业及正文。")
    if args.id:
        rows = [api(f"copilot/get/{args.id}")]
    else:
        page = api("copilot/query", levelKeyword=sid, page=args.page, limit=50,
                   orderBy=args.order, desc="true")
        rows = page["data"]
        print("查询页", args.page, "条目", len(rows), "还有下一页" if page["has_next"] else "末页")
    ranked = []
    for key, row, c, picked, missing, up, down in candidates(rows, sid, raid, box):
        uncertain = key[0]
        doc = c.get("doc") or {}
        title = " ".join((doc.get("title") or "").split())[:65]
        team = " ".join(picked) or ("未列干员" if args.no_roster else "未匹配到干员")
        if missing:
            team += " | 缺人或练度待核 " + ", ".join(missing)
        label = "难度待核" if uncertain else "难度标记相符"
        line = f"maa://{row['id']}  赞{up} 踩{down}  {label}  {title}\n  {team}"
        note = checks(c)
        if note:
            line += "\n  " + note
        ranked.append((key, line))
        if args.id:
            if not c.get("actions"):
                raise ValueError("未取得操作序列")
            print("https://prts.plus/operation/" + str(row["id"]), row.get("uploader", ""))
            if args.brief:
                summary = {k: v for k, v in c.items() if k != "actions"}
                summary["action_count"] = len(c["actions"])
                print(json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
            else:
                print(json.dumps(c, ensure_ascii=False, indent=2))
    if not ranked:
        raise ValueError("没有可核对的普通战斗作业，检查关卡、难度、页码和作业类型。")
    for _, line in sorted(ranked)[:args.top]:
        print(line)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError) as err:
        raise SystemExit(f"查询未完成，{err}")
