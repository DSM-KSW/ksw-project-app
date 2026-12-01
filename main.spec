# -*- mode: python ; coding: utf-8 -*-
# PyInstaller 빌드 설정: `pyinstaller main.spec` -> dist/dsm-ksw-project.exe (단일 파일)
#
# 시작 속도 실험용 스위치 (환경 변수):
#   KSW_ONEDIR=1  단일 exe 대신 폴더(dist/dsm-ksw-project/)로 빌드한다.
#                 실행마다 임시 폴더에 압축을 푸는 비용이 없다.
#   KSW_SLIM=0    기본으로 빼는, 앱이 쓰지 않는 라이브러리(PIL, pydantic, tkinter 등)를 다시 넣는다.
# 측정 결과는 tools/STARTUP_BENCHMARK.md 참고.
import os
import urllib.request

import flet_desktop
from PyInstaller.utils.hooks import collect_submodules

# flet_desktop은 실행 시 flet_desktop/app/<archive>가 있으면 그걸 쓰고,
# 없으면 GitHub Releases에서 클라이언트를 내려받는다.
# 빌드할 때 미리 받아서 exe에 같이 넣어 두면 오프라인에서도 바로 실행된다.
ONEDIR = os.environ.get("KSW_ONEDIR") == "1"
SLIM = os.environ.get("KSW_SLIM", "1") != "0"

# 실행 중 sys.modules를 찍어 보면 앱이 쓰는 외부 패키지는 flet, flet_desktop, msgpack, rich뿐이다.
# 아래는 collect_submodules("flet")가 flet의 선택 기능(인증, 웹 서버, 테스트 등)을 따라
# 끌고 들어오는 것들이다.
SLIM_EXCLUDES = [
    "PIL",
    "pydantic",
    "pydantic_core",
    "fastapi",
    "starlette",
    "uvicorn",
    "pygments",
    "tkinter",
    "_tkinter",
    "setuptools",
    "pkg_resources",
    "PyInstaller",
    "httpx",
    "httpcore",
    "h11",
    "anyio",
    "websockets",
    "watchfiles",
    "oauthlib",
    "chardet",
    "charset_normalizer",
    "cookiecutter",
    "qrcode",
    "numpy",
    "flet_cli",
    "flet_web",
    "flet.testing",
    "flet.fastapi",
    "flet.auth",
]

flet_version = flet_desktop.version.version
client_archive = flet_desktop.get_artifact_filename()
client_dir = os.path.join(workpath, "flet_client")
client_path = os.path.join(client_dir, client_archive)

if not os.path.exists(client_path):
    os.makedirs(client_dir, exist_ok=True)
    url = f"https://github.com/flet-dev/flet/releases/download/v{flet_version}/{client_archive}"
    print(f"Downloading Flet client: {url}")
    urllib.request.urlretrieve(url, client_path)

hiddenimports = collect_submodules("flet") + collect_submodules("flet_desktop") + ["backend.app", "backend.ipc"]
if SLIM:
    # 뺀 패키지의 하위 모듈은 숨은 import 목록에서도 지운다 (안 그러면 "not found" 오류가 찍힌다)
    hiddenimports = [
        name
        for name in hiddenimports
        if not any(name == ex or name.startswith(ex + ".") for ex in SLIM_EXCLUDES)
    ]

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    # main.py는 실행 시 자기 위치 옆의 assets/를 Flet assets_dir로 쓴다.
    datas=[
        (client_path, "flet_desktop/app"),
        ("backend/macro_combo.dll", "backend"),
        ("assets", "assets"),
    ],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=SLIM_EXCLUDES if SLIM else [],
    noarchive=False,
    optimize=0,
)

# flet의 PyInstaller 훅은 이 PC에 이미 풀려 있는 Flet 클라이언트 폴더(~/.flet/client/...)까지
# 통째로 넣고, 그 안의 DLL이 최상위에도 한 번 더 들어간다(약 130MB).
# 실행 중에는 위 zip만 쓰므로(첫 실행 때 ~/.flet/client에 한 번 풀어서 재사용) 빼 버린다.
# 단일 exe는 실행할 때마다 내용물을 전부 임시 폴더에 푸므로 크기가 곧 시작 시간이다.
# (그 훅은 flet-cli 패키지에 들어 있어서, flet-cli가 없는 CI에서는 애초에 이런 중복이 없다)
try:
    from flet_cli.__pyinstaller.utils import get_flet_bin_path
except ImportError:
    unpacked_client = None
else:
    unpacked_client = get_flet_bin_path()
if unpacked_client:
    unpacked_client = os.path.normcase(os.path.abspath(unpacked_client)) + os.sep

    def from_unpacked_client(entry):
        return os.path.normcase(os.path.abspath(entry[1])).startswith(unpacked_client)

    a.datas = [entry for entry in a.datas if not from_unpacked_client(entry)]
    a.binaries = [entry for entry in a.binaries if not from_unpacked_client(entry)]

pyz = PYZ(a.pure)

if ONEDIR:
    # onedir: exe 옆 _internal 폴더에 파일을 두고 그대로 쓴다.
    exe_parts = (pyz, a.scripts, [])
else:
    # onefile: 바이너리와 데이터를 전부 exe 하나에 넣는다. 실행 시 임시 폴더(_MEIPASS)에 풀린다.
    exe_parts = (pyz, a.scripts, a.binaries, a.datas, [])

exe = EXE(
    *exe_parts,
    exclude_binaries=ONEDIR,
    name="dsm-ksw-project",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

if ONEDIR:
    coll = COLLECT(
        exe,
        a.binaries,
        a.datas,
        strip=False,
        upx=False,
        name="dsm-ksw-project",
    )
