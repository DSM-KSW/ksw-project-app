# DSM-KSW 프론트 앱과 리매핑 백그라운드

Windows에서 `main.py`를 실행하면 `backend_client.ensure_background()`가 리매핑 백엔드를 확인하고, 없으면 창 없는 자식 프로세스로 시작합니다. 프론트 창을 닫아도 백엔드는 계속 실행되며, 다음 실행 때 기존 프로세스의 Windows named pipe에 다시 연결합니다. `backend/`는 이전 `ksw-project-background` 저장소를 커밋 히스토리째 합친 폴더이며, 백엔드 개발은 이제 이 저장소에서 합니다. 단독 테스트 화면은 `backend/run.bat`으로 실행합니다.

프론트 코드에서 호출하는 방법:

```python
import backend_client

backend_client.set_binding([71], [17, 91, 37])  # G → Ctrl + Win + ←
backend_client.set_binding([], [65], mouse="마우스 X1")  # X1 → A
bindings = backend_client.list_bindings()
backend_client.delete_binding([71])
backend_client.call("set_active", active=False)
```

호출은 `backend/ipc.py`를 통해 JSON 바이트로 전달됩니다. 백엔드의 키보드 훅, 마우스 훅, IPC 수신기는 각각 독립 스레드입니다. 설정과 IPC 연결 키는 `%LOCALAPPDATA%\DSM-KSW`에 저장됩니다. 현재 프론트의 키보드 화면은 리매핑 추가·수정 UI가 아직 없으므로 위 호출 함수가 연동 지점입니다. 현재 출력은 키보드 조합만 지원합니다.

`main.spec`는 Flet 앱, Flet 데스크톱 클라이언트, 백엔드 DLL, `assets/`를 실행 파일 하나(`dist/dsm-ksw-project.exe`)에 모두 넣어 빌드합니다. `pyinstaller main.spec`로 빌드하고 이 exe 파일 하나만 배포하면 됩니다. 실행 시 내용물은 임시 폴더에 풀려서 사용됩니다.

### 설정

왼쪽 위 메뉴의 톱니바퀴에서 바꿉니다.

- **닫기를 누르면 백그라운드로 전환** (기본 켜짐): 창을 닫아도 리매핑은 계속 동작합니다. 끄면 창을 닫을 때 백그라운드도 종료합니다(`shutdown` 요청). 값은 `%LOCALAPPDATA%\DSM-KSW\app_settings.json`에 저장합니다.
- **컴퓨터를 켜면 백그라운드만 시작** (기본 꺼짐): `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`의 `DSM-KSW` 값에 `"<exe>" --background`를 등록합니다. 레지스트리 값이 곧 설정값입니다.
- **상세 로그** (기본 꺼짐): 다음 실행부터 `%LOCALAPPDATA%\DSM-KSW\logs\app.log`, `background.log`에 시작 단계별 시간(exe 압축 풀기, flet 불러오기, 백그라운드 연결 등)을 남깁니다. 환경 변수 `KSW_VERBOSE=1`로도 켤 수 있습니다.

앱은 백그라운드가 응답할 때까지 로딩 화면을 보여준 뒤 키보드 화면으로 시작합니다.
