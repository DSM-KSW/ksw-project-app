"""Start the persistent Windows remapper and send it JSON calls."""

import os
import subprocess
import sys
import threading
import time
from pathlib import Path

_startup_lock = threading.Lock()


def _ipc():
    from backend import ipc

    return ipc


def _ping():
    try:
        return _ipc().request("ping").get("ok") is True
    except (OSError, EOFError, ConnectionError):
        return False


# onefile exe는 시작할 때마다 임시 폴더에 압축을 풀어서 워커가 뜨는 데
# 몇 초(첫 실행·백신 검사 시 더)가 걸린다. 그래서 넉넉하게 기다린다.
def ensure_background(timeout=30.0):
    """Reconnect if possible, otherwise launch a windowless independent child."""
    if sys.platform != "win32":
        raise RuntimeError("리매핑 백엔드는 Windows에서만 실행됩니다")
    if _ping():
        return
    with _startup_lock:
        if _ping():
            return
        if getattr(sys, "frozen", False):
            command = [sys.executable, "--background"]
        else:
            windowless_python = Path(sys.executable).with_name("pythonw.exe")
            command = [
                str(
                    windowless_python if windowless_python.exists() else sys.executable
                ),
                "-B",
                str(Path(__file__).resolve().parent / "main.py"),
                "--background",
            ]
        process = subprocess.Popen(
            command,
            # onefile 빌드에서는 __file__이 부모의 임시 압축 해제 폴더라서,
            # 부모가 종료될 때 지워질 수 있도록 exe 옆 폴더를 cwd로 쓴다.
            cwd=str(
                Path(sys.executable).resolve().parent
                if getattr(sys, "frozen", False)
                else Path(__file__).resolve().parent
            ),
            env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"}
            if getattr(sys, "frozen", False)
            else os.environ.copy(),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW,
        )
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if _ping():
                return
            if process.poll() is not None:
                raise RuntimeError(
                    f"백그라운드 시작 실패 (종료 코드 {process.returncode})"
                )
            time.sleep(0.05)
        raise TimeoutError("백그라운드 연결 시간이 초과되었습니다")


def call(operation, **parameters):
    ensure_background()
    try:
        response = _ipc().request(operation, **parameters)
    except (OSError, EOFError, ConnectionError):
        ensure_background()
        response = _ipc().request(operation, **parameters)
    if not response.get("ok"):
        raise RuntimeError(response.get("error", "백그라운드 요청 실패"))
    return response


def set_binding(keys, output, mouse=None):
    return call("set_binding", binding={"keys": keys, "mouse": mouse, "output": output})


def delete_binding(keys, mouse=None):
    return call("delete_binding", source={"keys": keys, "mouse": mouse})


def list_bindings():
    return call("list_bindings")["bindings"]


# 실제 키보드로 누른 조합 받기. poll을 계속 불러야 캡처가 유지된다.
def capture_start():
    call("capture_start")


def capture_poll():
    """{"state": "waiting"|"held"|"captured"|"cancelled"|"idle", "keys": [VK]}"""
    response = call("capture_poll")
    return {"state": response["state"], "keys": response["keys"]}


def capture_cancel():
    call("capture_cancel")
