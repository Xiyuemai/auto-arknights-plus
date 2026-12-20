"""优先沿用正在运行的 MAA 的当前配置，也支持明确指定安装路径。"""
import json
import os
from pathlib import Path
import re
import subprocess

PACKAGES = {"Official": "com.hypergryph.arknights", "Bilibili": "com.hypergryph.arknights.bilibili"}


def running_root():
    if os.name != "nt":
        return None
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    command = ("[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false);"
               "Get-Process -Name MAA -ErrorAction SilentlyContinue | "
               "ForEach-Object { if ($_.Path) { $_.Path } else { '?' } }; exit 0")
    try:
        paths = subprocess.check_output([str(shell), "-NoProfile", "-NonInteractive",
                                         "-Command", command], timeout=10, encoding="utf-8",
                                         creationflags=subprocess.CREATE_NO_WINDOW).splitlines()
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("无法检查运行中的 MAA，请指定 ARK_MAA_DIR") from exc
    if len(paths) > 1:
        raise ValueError("存在多个 MAA 进程，先核对目标实例，不自动选择")
    if paths and paths[0] == "?":
        raise ValueError("无法确认已有 MAA 路径，不重复启动")
    if paths:
        return Path(paths[0]).parent
    return None


def maa_dir():
    value = os.getenv("ARK_MAA_DIR")
    root = Path(value).expanduser().resolve() if value else running_root()
    if root is None:
        raise ValueError("请打开已连好模拟器的 MAA，或设置 ARK_MAA_DIR 指向 MAA.exe 所在目录")
    if not (root / "MAA.exe").is_file():
        raise ValueError("ARK_MAA_DIR 下没有 MAA.exe")
    return root


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


class Device:
    def __init__(self, root):
        config = read(root / "config/gui.new.json")
        profile = config["Configurations"][config["Current"]]
        gui = profile["Gui"]
        conn = gui["ConnectSettings"]
        self.client = gui["RuntimeSettings"]["ClientType"]
        if self.client not in PACKAGES:
            raise ValueError("本版本仅适配简中官服与 B 服")
        self.package = PACKAGES[self.client]
        self.serial = conn["Address"]
        if not re.fullmatch(r"127\.0\.0\.1:[1-9]\d{0,4}", self.serial) or int(self.serial.split(":")[1]) > 65535:
            raise ValueError("请在 MAA 选定本机模拟器的 127.0.0.1 端口")
        self.touch = conn.get("TouchMode")
        self.connection = conn.get("Config")
        self.starts_emulator = gui.get("StartUpSettings", {}).get("StartEmulator", False)
        self.stone = any(t.get("UseStone") for t in profile.get("TaskQueue", []))
        self.auto = gui.get("StartUpSettings", {}).get("RunDirectly", False)
        self.adb = Path(os.environ.get("ARK_ADB") or conn["AdbPath"])
        if not self.adb.is_absolute() or not self.adb.is_file() or self.adb.name.lower() != "adb.exe":
            raise ValueError("请设置 ARK_ADB 为已核对的 adb.exe 绝对路径")
        if self.adb.resolve() != Path(conn["AdbPath"]).resolve():
            raise ValueError("ARK_ADB 与 MAA 的 ADB 路径不一致，核对实例后再运行")

    def run(self, *args):
        return subprocess.check_output([str(self.adb), "-s", self.serial, *args],
                                       timeout=12, stderr=subprocess.PIPE)

    def require_game(self):
        if self.run("get-state").strip() != b"device":
            raise ValueError("设备未在线，请从 MAA 连接目标模拟器")
        info = self.run("shell", "dumpsys window | grep mCurrentFocus").decode(errors="replace")
        if not re.search(r"\s" + re.escape(self.package) + r"/", info):
            raise ValueError("前台并非配置指定的游戏，请检查区服、登录与弹窗")

    def screenshot(self):
        self.require_game()
        return self.run("exec-out", "screencap", "-p")

    def tap(self, x, y):
        self.require_game()
        self.run("shell", "input", "tap", str(int(x)), str(int(y)))
