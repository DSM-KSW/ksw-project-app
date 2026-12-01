"""프론트 앱 설정: 창을 닫을 때 동작과 Windows 시작 시 자동 실행."""

import json
import subprocess
import sys

import backend_client
from backend import ipc

SETTINGS_PATH = ipc.DATA_DIR / "app_settings.json"
LOG_DIR = ipc.DATA_DIR / "logs"

# 창을 닫아도 백그라운드(리매핑)는 계속 실행할지. 끄면 창을 닫을 때 백그라운드도 끈다.
CLOSE_TO_BACKGROUND = "close_to_background"
# 시작 단계별 시간 등을 LOG_DIR에 남길지 (느린 부분 찾기용)
VERBOSE_LOG = "verbose_log"
DEFAULTS = {CLOSE_TO_BACKGROUND: True, VERBOSE_LOG: False}

# 자동 실행은 레지스트리 Run 항목 자체가 설정값이다 (따로 저장하지 않는다)
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE = "DSM-KSW"


def load() -> dict:
    try:
        saved = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        saved = {}
    if not isinstance(saved, dict):
        saved = {}
    return {key: saved.get(key, default) for key, default in DEFAULTS.items()}


def save(key: str, value) -> None:
    settings = load()
    settings[key] = value
    SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS_PATH.write_text(json.dumps(settings), encoding="utf-8")


def _autostart_command() -> str:
    return subprocess.list2cmdline(backend_client.background_command())


def autostart_enabled() -> bool:
    if sys.platform != "win32":
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.QueryValueEx(key, RUN_VALUE)
        return True
    except OSError:
        return False


def set_autostart(enabled: bool) -> None:
    """컴퓨터를 켤 때 창 없이 백그라운드(리매핑)만 실행하도록 등록/해제한다."""
    if sys.platform != "win32":
        raise RuntimeError("자동 실행은 Windows에서만 설정할 수 있습니다")
    import winreg

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
        if enabled:
            winreg.SetValueEx(key, RUN_VALUE, 0, winreg.REG_SZ, _autostart_command())
        else:
            try:
                winreg.DeleteValue(key, RUN_VALUE)
            except FileNotFoundError:
                pass


def refresh_autostart() -> None:
    """exe를 옮겼을 수 있으니, 켜져 있으면 지금 실행 파일 경로로 다시 등록한다.
    (소스로 실행할 때는 빌드된 exe의 등록을 덮어쓰지 않도록 건너뛴다)"""
    if getattr(sys, "frozen", False) and autostart_enabled():
        set_autostart(True)
