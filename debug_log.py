"""상세 로그: 설정에서 켜면 시작 단계별 시간을 %LOCALAPPDATA%\\DSM-KSW\\logs에 남긴다.

어느 부분이 느린지 보려고 만든 것이라, 각 줄에 이 프로세스가 생긴 뒤 지난 시간(+초)을 붙인다.
환경 변수 KSW_VERBOSE=1로도 켤 수 있다.
"""

import ctypes
import os
import sys
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

MAX_LOG_BYTES = 1024 * 1024

_state = {"path": None, "role": "", "start": time.time()}


def _process_creation_time(pid: int) -> float | None:
    """Windows 프로세스가 만들어진 시각(epoch 초). 못 구하면 None."""
    if sys.platform != "win32":
        return None
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    handle = kernel32.OpenProcess(0x1000, False, pid)  # QUERY_LIMITED_INFORMATION
    if not handle:
        return None
    try:
        times = [ctypes.c_ulonglong() for _ in range(4)]
        if not kernel32.GetProcessTimes(handle, *(ctypes.byref(t) for t in times)):
            return None
        # FILETIME(1601년부터 100ns 단위) → epoch 초
        return times[0].value / 10_000_000 - 11_644_473_600
    finally:
        kernel32.CloseHandle(handle)


def enabled() -> bool:
    return _state["path"] is not None


def init(role: str, log_dir: Path, enabled_by_setting: bool) -> None:
    """role: "app" 또는 "background". 꺼져 있으면 아무것도 하지 않는다."""
    if not (enabled_by_setting or os.environ.get("KSW_VERBOSE") == "1"):
        _state["path"] = None
        return
    created = _process_creation_time(os.getpid())
    if created is not None:
        _state["start"] = created
    log_dir.mkdir(parents=True, exist_ok=True)
    path = log_dir / f"{role}.log"
    if path.exists() and path.stat().st_size > MAX_LOG_BYTES:
        path.replace(path.with_suffix(".old.log"))
    _state["path"] = path
    _state["role"] = role

    log(f"===== 시작 ({' '.join(sys.argv[1:]) or '창 모드'}) =====")
    meipass = getattr(sys, "_MEIPASS", None)
    # 단일 exe만 임시 폴더에 풀린다 (폴더 빌드는 exe 옆 _internal을 그대로 쓴다)
    onefile = meipass is not None and not Path(meipass).is_relative_to(
        Path(sys.executable).parent
    )
    if onefile:
        # 단일 exe는 부트로더(부모)가 압축을 푼 뒤 파이썬(자식)을 띄운다
        parent_created = _process_creation_time(os.getppid())
        if created is not None and parent_created is not None:
            log(
                f"exe 압축 풀기(부트로더 시작 → 파이썬 시작): {created - parent_created:.2f}s"
            )
    if created is not None:
        log(f"파이썬 시작 → 로그 준비: {time.time() - created:.2f}s")


def log(message: str) -> None:
    path = _state["path"]
    if path is None:
        return
    now = time.time()
    stamp = datetime.fromtimestamp(now).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
    line = f"{stamp} [{_state['role']} {os.getpid()}] +{now - _state['start']:6.2f}s  {message}\n"
    try:
        with open(path, "a", encoding="utf-8") as file:
            file.write(line)
    except OSError:
        pass


@contextmanager
def span(name: str):
    """걸린 시간을 재서 남긴다: with debug_log.span("flet 불러오기"): ..."""
    started = time.perf_counter()
    log(f"{name} 시작")
    try:
        yield
    finally:
        log(f"{name} 끝: {time.perf_counter() - started:.2f}s")
