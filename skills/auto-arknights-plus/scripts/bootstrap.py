"""MuMu 12 启动辅助。默认只查配置与实例；--start 才启动，绝不点击登录、战斗或队列。"""
import argparse
import json
import re
import subprocess
import sys
import time
from device import Device, maa_dir, running_root


def instance(records, serial):
    if not isinstance(records, dict):
        raise ValueError("MuMu 实例信息格式异常")
    matches = [v for v in records.values() if isinstance(v, dict)
               and f"{v.get('adb_host_ip')}:{v.get('adb_port')}" == serial]
    if len(matches) != 1 or not str(matches[0].get("index", "")).isdigit():
        raise ValueError("无法从 MAA 端口唯一确定 MuMu 实例，请核对配置或手动启动")
    vm = matches[0]
    if any(type(vm.get(k)) is not bool for k in ("is_process_started", "is_android_started")):
        raise ValueError("无法核实 MuMu 启动状态")
    return vm


def command(*args):
    return subprocess.check_output(list(map(str, args)), timeout=15, stderr=subprocess.PIPE)


def prepare(root, dev, start=False):
    manager = dev.adb.parent.parent / "nx_main/MuMuManager.exe"
    if dev.connection != "MuMuEmulator12" or not manager.is_file():
        raise ValueError("仅支持使用自带 ADB 的 MuMu 12，其他配置请沿用原启动方式")

    def inspect():
        return instance(json.loads(command(manager, "info", "-v", "all")), dev.serial)

    def check_maa():
        active = running_root()
        if active and active.resolve() != root.resolve():
            raise ValueError("运行中的 MAA 与目标安装目录不一致")
        return bool(active)

    vm = inspect()
    index = str(vm["index"])
    active = check_maa()
    print(f"MuMu {index} 安卓就绪={vm['is_android_started']} MAA运行={active} 区服={dev.client}")
    if dev.stone or dev.auto or (not active and dev.starts_emulator):
        raise ValueError("先核对碎石、启动后自动运行和自动启动模拟器设置")
    if not start:
        return
    if not vm["is_process_started"] and not vm["is_android_started"]:
        command(manager, "control", "-v", index, "launch")
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        vm = inspect()
        if str(vm["index"]) != index:
            raise ValueError("实例已变化，暂停")
        if vm["is_android_started"]:
            try:
                command(dev.adb, "connect", dev.serial)
                if dev.run("shell", "getprop", "sys.boot_completed").strip() == b"1":
                    break
            except subprocess.CalledProcessError:
                pass
        time.sleep(3)
    else:
        raise ValueError("安卓或 ADB 就绪超时")

    focus = dev.run("shell", "dumpsys window | grep mCurrentFocus").decode(errors="replace")
    found = re.search(r"\s([\w.]+)/", focus)
    package = found[1] if found else ""
    if package != dev.package:
        if not re.search(r"(?:^|\.)(?:launcher\d*|lawnchair)$", package, re.I):
            raise ValueError("安卓前台不是目标游戏或已知桌面，先核实现场")
        command(manager, "control", "-v", index, "app", "launch", "-pkg", dev.package)
        for _ in range(20):
            time.sleep(2)
            try:
                dev.require_game()
                break
            except (ValueError, subprocess.CalledProcessError):
                pass
        else:
            raise ValueError("游戏未到前台，检查启动和登录")
    if not check_maa():
        subprocess.Popen([str(root / "MAA.exe")], cwd=root)
        for _ in range(15):
            time.sleep(2)
            if check_maa():
                break
        else:
            raise ValueError("MAA 未启动，检查本机权限")
    dev.require_game()
    print("已确认 MAA 进程、ADB 和游戏前台，仍需核对队列、登录、账号和活动")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--start", action="store_true")
    args = p.parse_args()
    try:
        root = maa_dir()
        prepare(root, Device(root), args.start)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc) if isinstance(exc, ValueError) else "启动检查暂停，请核对 MAA 配置及 MuMu 管理器")
