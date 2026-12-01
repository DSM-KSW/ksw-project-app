# 시작 속도 실험 (2026-12-01)

`tools/bench_startup.py`로 잰 콜드 스타트 결과다. 매번 빈 `LOCALAPPDATA`로 시작해서
백그라운드도 새로 뜨는 상황이고, 시간은 상세 로그(`KSW_VERBOSE=1`)에서 읽었다.
1회차는 exe를 새 위치에 복사한 직후(Defender가 처음 보는 파일), 아래 표는 2~5회차 중앙값이다.

```powershell
$env:KSW_ONEDIR = "0"; $env:KSW_SLIM = "1"; .venv\Scripts\python -m PyInstaller --noconfirm main.spec
.venv\Scripts\python tools\bench_startup.py dist\dsm-ksw-project.exe --runs 5
```

## 결과 (초)

| 빌드 | 크기 | 파일 수 | 첫 화면 | 앱 압축 풀기 | 백그라운드 대기 | Defender CPU |
|---|---|---|---|---|---|---|
| onefile (기존) | 71MB | 1 (풀면 1,683) | 6.04 | 1.86 | 2.79 | 5.47 |
| onefile + slim | 50MB | 1 (풀면 88) | **2.61** | 0.36 | 0.95 | 2.62 |
| onedir | 102MB | 1,683 | 1.15 (1회차 2.17) | – | 0.34 | 0.21 (1회차 0.90) |
| onedir + slim | 62MB | 88 | **1.01** (1회차 1.67) | – | 0.23 | 0.19 (1회차 0.54) |

- 첫 화면: exe 실행부터 키보드 화면이 뜰 때까지 (백그라운드를 새로 띄우는 시간 포함)
- Defender CPU: 그동안 `MsMpEng` 프로세스가 쓴 CPU 시간 (여러 코어 합)

## 해석

1. **onefile → onedir**: 실행마다 임시 폴더에 푸는 비용이 사라져 6.0초 → 1.2초.
   대신 exe 하나가 아니라 폴더(`_internal`)째 배포해야 한다.
2. **UPX**: 원래 `upx=False`이고 이 PC에는 UPX도 없어서 비교할 것이 없다.
3. **불필요한 라이브러리 제거(slim)**: 파일 수가 1,683개 → 88개로 줄어서 onefile에서 효과가 크다
   (6.0초 → 2.6초). 크기보다 **파일 개수**가 압축 풀기·검사 시간을 좌우했다.
   `collect_submodules("flet")`가 flet의 인증·웹 서버·테스트 기능을 따라 PIL, pydantic,
   pygments, tkinter 등을 끌고 오던 것이다. 실행 중 `sys.modules`를 보면 앱이 쓰는 외부
   패키지는 flet, flet_desktop, msgpack, rich뿐이다.
4. **Windows Defender**: onefile은 실행마다 새로 풀린 파일을 Defender가 다시 검사해서
   매번 CPU 2.6~5.5초를 쓴다. onedir은 처음 본 파일만 검사하고(1회차 0.5~0.9초)
   그 뒤로는 거의 0이다. 즉 onefile 압축 풀기 시간의 상당 부분이 Defender 검사다.
   (예외 등록으로 직접 비교하려면 관리자 권한으로 직접 설정해야 한다. 이 측정에서는 건드리지 않았다.)

## 결론

- exe 하나를 유지해야 하면 **onefile + slim** (기본값으로 바꿈): 약 2.3배 빠름.
- 폴더 배포가 괜찮으면 **onedir + slim** (`KSW_ONEDIR=1`): 약 6배 빠름.
