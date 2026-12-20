"""B 路线单关作业。默认仅预检，不接设备。--apply 需要最近一次预检码和已核实的编队画面。"""
import argparse
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

from device import Device, maa_dir
import find
from preferences import location


ACTIONS = {"Deploy", "SpeedUp", "Skill", "SkillUsage", "Retreat",
           "SkillDaemon", "BulletTime", "Output"}


def select(stage, number, raid, row):
    sid = stage["stageId"]
    if sid.endswith("#f#") or (raid and sid.startswith(("easy_", "tough_"))):
        raise ValueError("活动突袭用基础关卡号加 --raid，主线环境直接用对应 stageId")
    if row.get("id") != number or row.get("available") is not True or row.get("type") != "PRTS":
        raise ValueError("编号、可用性或作业类型不符")
    if not raid and json.loads(row["content"])["stage_name"].endswith("#f#"):
        raise ValueError("作业指向突袭地图，不用于普通关")
    match = next(find.candidates([row], sid, raid, None), None)
    if not match:
        raise ValueError("作业关卡或难度不匹配")
    key, _, content, team, *_ = match
    if raid and key[0]:
        raise ValueError("未标明适用突袭，换一份明确支持突袭的作业")
    actions = content.get("actions")
    if not team or not isinstance(actions, list) or not actions:
        raise ValueError("缺少干员或动作")
    if any(not isinstance(a, dict) or a.get("type", "Deploy") not in ACTIONS for a in actions):
        raise ValueError("包含未经适配的动作，换作业或用 MAA 窗口复核")
    return content, team, key[0]


def options(filename, formation):
    return dict(filename=str(filename), formation=formation, formation_index=0,
                support_unit_usage=0, add_trust=False, ignore_requirements=False,
                use_sanity_potion=False, loop_times=1)


def touch_mode(dev):
    if dev.auto or dev.stone:
        raise ValueError("MAA 自动运行或碎石开关未关闭")
    mode = str(dev.touch).lower()
    if mode not in ("minitouch", "maatouch", "adb") or not dev.connection:
        raise ValueError("未适配当前触控模式或连接配置，请用 MAA 窗口")
    return mode


def version(value):
    m = re.match(r"^[vV]?(\d+)\.(\d+)\.(\d+)", value)
    if not m:
        raise ValueError("无法核对核心或作业版本")
    return tuple(map(int, m.groups()))


def load_core(root, folder):
    if not all((root / file).is_file() for file in ("MaaCore.dll", "Python/asst/asst.py", "Python/asst/utils.py")):
        raise ValueError("缺少本机 MaaCore 或随附 Python 接口")
    sys.path.insert(0, str(root / "Python"))
    from asst.asst import Asst
    from asst.utils import InstanceOptionType
    if not Asst.load(path=root, user_dir=folder):
        raise ValueError("MaaCore 资源加载失败")
    return Asst, InstanceOptionType.touch_type


@contextmanager
def exclusive(base):
    # 使用操作系统锁，进程退出后自动释放。不能检测其他程序发起的战斗。
    import msvcrt
    with (base / "copilot.lock").open("a+b") as fp:
        fp.seek(0)
        try:
            msvcrt.locking(fp.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise ValueError("已有单关脚本运行，检查现场") from exc
        try:
            yield
        finally:
            fp.seek(0)
            msvcrt.locking(fp.fileno(), msvcrt.LK_UNLCK, 1)


def stamp(dev, stage, number, raid, formation, content):
    values = [dev.client, dev.serial, str(dev.adb), dev.connection, dev.touch,
              stage["stageId"], number, raid, formation, content]
    raw = json.dumps(values, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


def receipt(base, fingerprint, code=None):
    # 仅存时间和预检内容摘要，复核时再查当前版本。消费后无法重放。
    if code is None:
        with tempfile.NamedTemporaryFile(dir=base, prefix="review-", suffix=".txt", mode="w",
                                         encoding="ascii", delete=False) as f:
            f.write(fingerprint)
            return Path(f.name).stem[7:]
    if not re.fullmatch(r"[a-z0-9_]{8}", code):
        raise ValueError("预检码格式不符")
    path = base / f"review-{code}.txt"
    if not path.is_file() or not 0 <= time.time() - path.stat().st_mtime <= 900:
        raise ValueError("预检码不存在、过期或已使用，请重新预检")
    if path.read_text("ascii") != fingerprint:
        raise ValueError("设备、关卡、编队选项或作业已变化，请重新预检")
    path.unlink()


def verdict(events):
    # 单关独立实例。BattleStartPre 可能先报 SubTaskError，随后由其他步骤完成任务链。
    # 只判断任务链结束情况，不能从回调推断通关或星级。
    if {0, 1, 10000, 10004} & events or 10002 not in events:
        return False, f"任务链异常或未确认完成，核对现场，不自动重试。events={sorted(events)}"
    note = "曾出现 SubTaskError。" if 20000 in events else ""
    return True, note + "任务链结束，通关待核。检查游戏结算和任务页，不自动重试。"


def save_result(base, events, completed):
    # 只留最近一次执行状态，不写设备、账号、回调正文或游戏截图。
    state = "任务链完成" if completed else "任务链异常或未确认完成"
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {state}，通关待核。events={sorted(events)}"
    try:
        (base / "last_result.txt").write_text(line + "\n", encoding="utf8")
    except OSError:
        print("未能写入本次摘要，请以本次输出和现场为准。", file=sys.stderr)


def run_once(core, dev, option, params, events, limit=900):
    mode = touch_mode(dev)
    dev.require_game()
    if not core.set_instance_option(option, mode):
        raise ValueError("核心拒绝触控模式")
    if not core.connect(str(dev.adb), dev.serial, dev.connection):
        raise ValueError("MaaCore 连接失败")
    task_id = core.append_task("Copilot", params)
    if not task_id or task_id < 0:
        raise ValueError("核心未接受作业")
    dev.require_game()
    if not core.start():
        raise ValueError("核心未启动，先核实画面")
    deadline = time.monotonic() + limit
    try:
        while core.running():
            if time.monotonic() >= deadline:
                raise TimeoutError("等待超时")
            time.sleep(.5)
    finally:
        if core.running():
            core.stop()
    time.sleep(.5)
    ok, message = verdict(events.copy())
    if not ok:
        raise ValueError(message)
    print(message)


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("stage")
    p.add_argument("--id", required=True, type=int)
    p.add_argument("--raid", action="store_true")
    p.add_argument("--formation", action="store_true", help="经过授权才可重新编排当前队伍")
    p.add_argument("--apply", metavar="预检码")
    p.add_argument("--squad-ready", action="store_true", help="已核实目标关卡、难度、可编辑编队、理智和其他控制端空闲")
    args = p.parse_args()
    if args.id <= 0 or (args.apply is not None) != args.squad_ready:
        p.error("使用正整数编号；执行时 --apply 和 --squad-ready 必须同时提供")
    root = maa_dir()
    dev = Device(root)
    touch_mode(dev)
    stage = find.resolve(args.stage)
    row = find.api(f"copilot/get/{args.id}")
    content, team, uncertain = select(stage, args.id, args.raid, row)
    title = " ".join(str((content.get("doc") or {}).get("title", "")).split())[:80]
    print(stage["code"], "突袭" if args.raid else stage["stageId"], f"maa://{args.id}",
          "难度待核" if uncertain else "难度标记相符", title)
    print("重编当前队（需授权，未核编队）" if args.formation else "沿用当前队（未核编队）",
          "请核对作业要求", " ".join(team)[:240],
          "动作", len(content["actions"]), find.checks(content))
    fingerprint = stamp(dev, stage, args.id, args.raid, args.formation, content)
    base = location().parent / "runs" / "copilot"
    base.mkdir(parents=True, exist_ok=True)
    events = set()
    with exclusive(base):
        Asst, option = load_core(root, base)

        @Asst.CallBackType
        def callback(msg, data, arg):
            events.add(msg)

        core = Asst(callback=callback)
        try:
            current = core.get_version()
            if version(current) < version(content.get("minimum_required") or "0.0.0"):
                raise ValueError("MaaCore 低于作业要求的最低版本")
            if args.apply is None:
                code = receipt(base, fingerprint)
                print(f"MaaCore {current} 已加载，未连接设备。预检码 {code}，15 分钟内单次有效。")
                return
            receipt(base, fingerprint, args.apply)
            with tempfile.TemporaryDirectory(dir=base) as folder:
                path = Path(folder) / "copilot.json"
                path.write_text(json.dumps(content, ensure_ascii=False, allow_nan=False), encoding="utf8")
                completed = False
                try:
                    run_once(core, dev, option, options(path, args.formation), events)
                    completed = True
                finally:
                    save_result(base, events.copy(), completed)
        finally:
            del core


if __name__ == "__main__":
    try:
        main()
    except (ImportError, OSError, ValueError, TypeError, KeyError, AttributeError,
            subprocess.SubprocessError) as exc:
        msg = str(exc) if isinstance(exc, (ValueError, TimeoutError)) else type(exc).__name__
        sys.exit(f"暂停，检查画面和本机环境，不要盲目重试。{msg[:140]}")
