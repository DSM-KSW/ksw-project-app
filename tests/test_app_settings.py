"""앱 설정 저장과 자동 실행 등록(레지스트리 대신 가짜 winreg)을 확인한다."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import app_settings
import debug_log


class SettingsFileTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        patch = mock.patch.object(
            app_settings, "SETTINGS_PATH", Path(directory.name) / "s.json"
        )
        patch.start()
        self.addCleanup(patch.stop)

    def test_defaults(self):
        self.assertEqual(
            app_settings.load(), {"close_to_background": True, "verbose_log": False}
        )

    def test_save_and_load(self):
        app_settings.save(app_settings.CLOSE_TO_BACKGROUND, False)
        app_settings.save(app_settings.VERBOSE_LOG, True)
        self.assertEqual(
            app_settings.load(), {"close_to_background": False, "verbose_log": True}
        )

    def test_broken_file_falls_back_to_defaults(self):
        app_settings.SETTINGS_PATH.write_text("{oops", encoding="utf-8")
        self.assertTrue(app_settings.load()["close_to_background"])


class FakeWinreg:
    HKEY_CURRENT_USER = "HKCU"
    REG_SZ = 1

    def __init__(self):
        self.values = {}

    def _key(self):
        test = self

        class Key:
            def __enter__(self):
                return test

            def __exit__(self, *args):
                return False

        return Key()

    def OpenKey(self, root, path):
        return self._key()

    def CreateKey(self, root, path):
        return self._key()

    def QueryValueEx(self, key, name):
        if name not in self.values:
            raise FileNotFoundError(name)
        return self.values[name], self.REG_SZ

    def SetValueEx(self, key, name, reserved, kind, value):
        self.values[name] = value

    def DeleteValue(self, key, name):
        if name not in self.values:
            raise FileNotFoundError(name)
        del self.values[name]


class AutostartTests(unittest.TestCase):
    def setUp(self):
        self.winreg = FakeWinreg()
        patches = [
            mock.patch.dict(sys.modules, {"winreg": self.winreg}),
            mock.patch.object(app_settings.sys, "platform", "win32"),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    def test_enable_registers_background_only_command(self):
        self.assertFalse(app_settings.autostart_enabled())
        app_settings.set_autostart(True)
        self.assertTrue(app_settings.autostart_enabled())
        command = self.winreg.values[app_settings.RUN_VALUE]
        self.assertTrue(command.endswith("--background"))

    def test_disable_removes_entry(self):
        app_settings.set_autostart(True)
        app_settings.set_autostart(False)
        self.assertFalse(app_settings.autostart_enabled())
        app_settings.set_autostart(False)  # 이미 없어도 오류 없음


class DebugLogTests(unittest.TestCase):
    def tearDown(self):
        debug_log._state["path"] = None

    def test_off_writes_nothing(self):
        with tempfile.TemporaryDirectory() as directory:
            with mock.patch.dict("os.environ", {"KSW_VERBOSE": ""}):
                debug_log.init("app", Path(directory), False)
            debug_log.log("hello")
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_on_writes_timed_lines(self):
        with tempfile.TemporaryDirectory() as directory:
            debug_log.init("app", Path(directory), True)
            with debug_log.span("단계"):
                pass
            text = (Path(directory) / "app.log").read_text(encoding="utf-8")
            debug_log._state["path"] = None
        self.assertIn("단계 시작", text)
        self.assertRegex(text, r"단계 끝: \d+\.\d\ds")


if __name__ == "__main__":
    unittest.main()
