"""빌드된 exe의 시작 시간을 여러 번 재서 비교한다 (Windows 전용).

    python tools/bench_startup.py dist/dsm-ksw-project.exe --runs 5

매 실행마다 빈 LOCALAPPDATA를 써서 백그라운드가 없는 상태(콜드 스타트)로 시작하고,
상세 로그(KSW_VERBOSE=1)에 찍힌 단계별 시간을 모은다. 실행 중 Windows Defender
(MsMpEng) CPU 사용량도 성능 카운터로 같이 잰다. 끝나면 띄운 프로세스를 모두 끈다.

첫 번째 실행은 Defender가 아직 검사하지 않은 파일로 시작하도록 exe(또는 폴더)를
새 위치에 복사해서 쓴다. 그래서 1회차와 2회차 이후를 따로 보여준다.
"""

import argparse
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

FIRST_SCREEN = "첫 화면 표시 완료"
TIMEOUT = 90


def log_time(line: str) -> float:
    return datetime.strptime(line[:23], "%Y-%m-%d %H:%M:%S.%f").timestamp()


def seconds_in(lines: list[str], pattern: str) -> float | None:
    for line in lines:
        match = re.search(pattern + r"[^:]*: (\d+\.\d+)s", line)
        if match:
            return float(match.group(1))
    return None


def read_lines(path: Path) -> list[str]:
    try:
        return path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []


def start_defender_sampling(output: Path) -> subprocess.Popen:
    return subprocess.Popen(
        [
            "typeperf",
            r"\Process(MsMpEng)\% Processor Time",
            "-si",
            "1",
            "-o",
            str(output),
            "-f",
            "CSV",
            "-y",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def defender_cpu_seconds(output: Path) -> float | None:
    """typeperf CSV(1초 간격 % Processor Time)를 CPU 초로 바꾼다."""
    total = 0.0
    try:
        rows = output.read_text(encoding="utf-8", errors="ignore").splitlines()[1:]
    except OSError:
        return None
    for row in rows:
        try:
            total += float(row.split(",")[1].strip('"')) / 100
        except (IndexError, ValueError):
            pass
    return total


def kill_started(exe_dir: Path, since: float) -> None:
    script = (
        "Get-CimInstance Win32_Process | Where-Object { "
        f"$_.ExecutablePath -like '{exe_dir}\\*' -or "
        f"($_.Name -eq 'flet.exe' -and $_.CreationDate -gt "
        f"[DateTime]::FromFileTime({int((since + 11644473600) * 1e7)})) }} | "
        "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-Command", script],
        capture_output=True,
        timeout=30,
        check=False,
    )


def run_once(exe: Path, work: Path) -> dict:
    local_app_data = Path(tempfile.mkdtemp(dir=work))
    logs = local_app_data / "DSM-KSW" / "logs"
    env = {**os.environ, "LOCALAPPDATA": str(local_app_data), "KSW_VERBOSE": "1"}
    perf_csv = local_app_data / "defender.csv"

    sampler = start_defender_sampling(perf_csv)
    time.sleep(1.5)  # typeperf가 첫 샘플을 잡을 시간
    started = time.time()
    subprocess.Popen([str(exe)], env=env, cwd=str(exe.parent))
    app_lines: list[str] = []
    deadline = started + TIMEOUT
    while time.time() < deadline:
        app_lines = read_lines(logs / "app.log")
        if any(FIRST_SCREEN in line for line in app_lines):
            break
        time.sleep(0.1)
    else:
        kill_started(exe.parent, started)
        sampler.terminate()
        raise RuntimeError(f"{TIMEOUT}초 안에 첫 화면이 뜨지 않았습니다: {logs}")
    time.sleep(1.5)
    sampler.terminate()
    sampler.wait(timeout=10)
    kill_started(exe.parent, started)

    background_lines = read_lines(logs / "background.log")
    done = next(line for line in app_lines if FIRST_SCREEN in line)
    return {
        "첫 화면": log_time(done) - started,
        "앱 압축 풀기": seconds_in(app_lines, "exe 압축 풀기"),
        "백그라운드 대기": seconds_in(app_lines, "백그라운드 연결 끝"),
        "백그라운드 압축 풀기": seconds_in(background_lines, "exe 압축 풀기"),
        "Defender CPU": defender_cpu_seconds(perf_csv),
    }


def fmt(value: float | None) -> str:
    return "   -  " if value is None else f"{value:6.2f}"


def main() -> None:
    if sys.platform != "win32":
        raise SystemExit("Windows에서만 실행할 수 있습니다")
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("exe", type=Path)
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--label", default=None)
    args = parser.parse_args()

    source = args.exe.resolve()
    work = Path(tempfile.mkdtemp(prefix="ksw-bench-"))
    # Defender가 처음 보는 파일로 1회차를 시작하도록 새 위치에 복사한다
    if (source.parent / "_internal").is_dir():
        copied_dir = work / "app"
        shutil.copytree(source.parent, copied_dir)
        exe = copied_dir / source.name
    else:
        exe = work / "app" / source.name
        exe.parent.mkdir()
        shutil.copy2(source, exe)

    results = []
    for index in range(args.runs):
        result = run_once(exe, work)
        results.append(result)
        print(
            f"  {index + 1}회차  "
            + "  ".join(f"{key} {fmt(value)}" for key, value in result.items()),
            flush=True,
        )
        time.sleep(2)

    keys = list(results[0])
    later = results[1:] or results

    def median(key: str, rows: list[dict]) -> float | None:
        values = [row[key] for row in rows if row[key] is not None]
        return statistics.median(values) if values else None

    label = args.label or source.parent.name
    print(f"\n[{label}] 단위: 초")
    print(f"{'':12}" + "".join(f"{key:>14}" for key in keys))
    print(f"{'1회차(새 파일)':12}" + "".join(f"{fmt(results[0][k]):>14}" for k in keys))
    print(
        f"{'2회차~ 중앙값':12}" + "".join(f"{fmt(median(k, later)):>14}" for k in keys)
    )
    shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
