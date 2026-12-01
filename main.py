from __future__ import annotations

import os
import sys

import backend_client

if "--background" not in sys.argv and "--background-probe" not in sys.argv:
    import flet as ft

    import view

ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")


def main(page: ft.Page):
    page.title = "dsm ksw project"
    try:
        backend_client.ensure_background()
    except (OSError, RuntimeError, TimeoutError) as error:
        page.title += " (백엔드 연결 실패)"
        print(f"Backend connection failed: {error}", file=sys.stderr)
    page.vertical_alignment = ft.MainAxisAlignment.START
    page.theme_mode = ft.ThemeMode.LIGHT
    page.bgcolor = "0x595959"
    page.padding = ft.Padding.all(16)

    page.window.width = 1280
    page.window.height = 720

    def route_change(e: ft.RouteChangeEvent | None = None):
        page.views.clear()

        # stack: 키보드 화면이 기본(맨 아래) 화면이다
        page.views.append(view.keyboard_view(page))
        if page.route == "/mouse":
            page.views.append(view.mouse_view(page))

        page.update()

    # 뒤로가기
    async def view_pop(e: ft.ViewPopEvent):
        if len(page.views) <= 1:
            return
        page.views.pop()
        top_view = page.views[-1]
        await page.push_route(top_view.route)

    page.on_route_change = route_change
    page.on_view_pop = view_pop

    # 앱은 키보드 화면으로 시작한다.
    # (키보드 화면은 page.route가 "/keyboard"일 때만 키 입력을 처리하므로 경로도 맞춰 둔다)
    # 맨 처음에는 push_route로 이동이 안 돼서 경로를 직접 정하고 화면을 그린다.
    page.route = "/keyboard"
    route_change()


if __name__ == "__main__":
    if "--background" in sys.argv:
        from backend.app import run_background

        run_background()
    elif "--background-probe" in sys.argv:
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
        ft.run(main, assets_dir=ASSETS_DIR)
