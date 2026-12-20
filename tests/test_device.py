import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"skills/auto-arknights-plus/scripts"))
from device import Device, maa_dir


class TestDevice(unittest.TestCase):
    def test_missing_root(self):
        with patch.dict(os.environ, {"ARK_MAA_DIR": ""}), patch("device.running_root", return_value=None):
            with self.assertRaises(ValueError):
                maa_dir()

    def profile(self, address="127.0.0.1:5555", client="Official", path="adb.exe", explicit=True):
        adb = str(Path("adb.exe").resolve())
        gui = {"ConnectSettings": {"Address": address, "AdbPath": str(Path(path).resolve())},
               "RuntimeSettings": {"ClientType": client}}
        cfg = {"Current": "a", "Configurations": {"a": {"Gui": gui}}}
        with patch("device.read", return_value=cfg), patch.dict(os.environ, {"ARK_ADB":adb if explicit else ""}), \
                patch.object(Path, "is_file", return_value=True):
            return Device(Path("."))

    def test_bad_settings(self):
        for params in ({"address":"192.0.2.1:5555"}, {"address":"127.0.0.1:65536"},
                       {"client":"unknown"}, {"path":"other/adb.exe"}):
            with self.assertRaises(ValueError):
                self.profile(**params)

    def test_current_maa(self):
        with patch.dict(os.environ, {"ARK_MAA_DIR": ""}), patch("device.running_root", return_value=Path.cwd()), patch.object(Path, "is_file", return_value=True):
            self.assertEqual(maa_dir(), Path.cwd())

    def test_default_adb(self):
        self.assertEqual(self.profile(explicit=False).adb, Path("adb.exe").resolve())

    def test_wrong_foreground(self):
        dev = self.profile()
        with patch.object(dev, "run", side_effect=[b"device",b"mCurrentFocus=Window{a u0 com.hypergryph.arknights.bilibili/Test}"]) as run:
            with self.assertRaises(ValueError):
                dev.tap(20,30)
            self.assertEqual(run.call_count,2)
