from __future__ import annotations

import asyncio
import os
import sys

import app_settings
import backend_client
import debug_log

IS_BACKGROUND = "--background" in sys.argv
IS_PROBE = "--background-probe" in sys.argv

debug_log.init(
    "background" if IS_BACKGROUND else "app",
    app_settings.LOG_DIR,
    app_settings.load()[app_settings.VERBOSE_LOG],
)

if not IS_BACKGROUND and not IS_PROBE:
    with debug_log.span("flet·화면 모듈 불러오기"):
        import flet as ft

        import view

ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")


def main(page: ft.Page):
    debug_log.log("Flet 창 연결됨")
    page.title = "dsm ksw project"
    page.vertical_alignment = ft.MainAxisAlignment.START
    page.theme_mode = ft.ThemeMode.LIGHT
    page.bgcolor = "0x595959"
    page.padding = ft.Padding.all(16)

    page.window.width = 1280
    page.window.height = 720

    # 백그라운드가 준비되기 전에는 로딩 화면만 보여준다
    state = {"ready": False}

    def route_change(e: ft.RouteChangeEvent | None = None):
        if not state["ready"]:
            return

        with debug_log.span(f"화면 만들기 {page.route}"):
            page.views.clear()

            # stack: 키보드 화면이 기본(맨 아래) 화면이다
            page.views.append(view.keyboard_view(page))
            match page.route:
                case "/mouse":
                    page.views.append(view.mouse_view(page))
                case "/settings":
                    page.views.append(view.settings_view(page))

            page.update()

    # 뒤로가기
    async def view_pop(e: ft.ViewPopEvent):
        if len(page.views) <= 1:
            return
        page.views.pop()
        top_view = page.views[-1]
        await page.push_route(top_view.route)

    # 닫기: 설정에 따라 백그라운드는 그대로 두거나(기본) 같이 끈다
    async def on_window_event(e: ft.WindowEvent):
        if e.type != ft.WindowEventType.CLOSE:
            return
        if app_settings.load()[app_settings.CLOSE_TO_BACKGROUND]:
            debug_log.log("창 닫기: 백그라운드는 계속 실행")
        else:
            debug_log.log("창 닫기: 백그라운드도 종료")
            await asyncio.to_thread(backend_client.shutdown_background)
        await page.window.destroy()

    async def start_background():
        try:
            with debug_log.span("백그라운드 연결"):
                # 연결을 기다리는 동안에도 로딩 화면이 돌아가도록 다른 스레드에서 한다
                await asyncio.to_thread(backend_client.ensure_background)
        except (OSError, RuntimeError, TimeoutError) as error:
            page.title += " (백엔드 연결 실패)"
            debug_log.log(f"백그라운드 연결 실패: {error}")
        try:
            await asyncio.to_thread(app_settings.refresh_autostart)
        except OSError as error:
            debug_log.log(f"자동 실행 경로 갱신 실패: {error}")

        state["ready"] = True
        # 앱은 키보드 화면으로 시작한다.
        # (키보드 화면은 page.route가 "/keyboard"일 때만 키 입력을 처리하므로 경로도 맞춰 둔다)
        # 맨 처음에는 push_route로 이동이 안 돼서 경로를 직접 정하고 화면을 그린다.
        page.route = "/keyboard"
        route_change()
        debug_log.log("첫 화면 표시 완료")

    page.on_route_change = route_change
    page.on_view_pop = view_pop
    page.window.prevent_close = True
    page.window.on_event = on_window_event

    page.views.append(view.loading_view())
    page.update()
    page.run_task(start_background)


if __name__ == "__main__":
    if IS_BACKGROUND:
        with debug_log.span("백그라운드 모듈 불러오기 (DLL 포함)"):
            from backend.app import run_background

        debug_log.log("훅·IPC 시작")
        run_background()
    elif IS_PROBE:
        probe_log = os.environ.get("KSW_PROBE_LOG")
        if probe_log:
            with open(probe_log, "a", encoding="utf-8") as log:
                log.write("entered\n")
        backend_client.ensure_background()
        if probe_log:
            with open(probe_log, "a", encoding="utf-8") as log:
                log.write("connected\n")
        os._exit(0)
    else:
        debug_log.log("Flet 클라이언트 실행 요청")
        ft.run(main, assets_dir=ASSETS_DIR)
