import flet as ft

import app_settings
import components

CARD_COLOR = "#2F2F2F"
SUB_TEXT_COLOR = "#BDBDBD"


def _setting_row(title: str, description: str, switch: ft.Switch):
    return ft.Row(
        controls=[
            ft.Column(
                controls=[
                    ft.Text(title, size=16, color="#FFFFFF"),
                    ft.Text(description, size=13, color=SUB_TEXT_COLOR),
                ],
                spacing=4,
                tight=True,
                expand=True,
            ),
            switch,
        ],
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )


def settings_view(page: ft.Page):
    message = ft.Text("", size=13, color="#FFB74D", visible=False)

    def show_error(text: str):
        message.value = text
        message.visible = True
        message.update()

    def on_close_to_background(e: ft.Event[ft.Switch]):
        try:
            app_settings.save(app_settings.CLOSE_TO_BACKGROUND, e.control.value)
        except OSError as error:
            show_error(f"설정을 저장하지 못했습니다: {error}")

    def on_verbose_log(e: ft.Event[ft.Switch]):
        try:
            app_settings.save(app_settings.VERBOSE_LOG, e.control.value)
        except OSError as error:
            show_error(f"설정을 저장하지 못했습니다: {error}")

    def on_autostart(e: ft.Event[ft.Switch]):
        try:
            app_settings.set_autostart(e.control.value)
        except (OSError, RuntimeError) as error:
            e.control.value = app_settings.autostart_enabled()
            e.control.update()
            show_error(f"자동 실행을 바꾸지 못했습니다: {error}")

    close_switch = ft.Switch(
        value=app_settings.load()[app_settings.CLOSE_TO_BACKGROUND],
        on_change=on_close_to_background,
        active_color=components.KEY_HIGHLIGHT_COLOR,
    )
    verbose_switch = ft.Switch(
        value=app_settings.load()[app_settings.VERBOSE_LOG],
        on_change=on_verbose_log,
        active_color=components.KEY_HIGHLIGHT_COLOR,
    )
    autostart_switch = ft.Switch(
        value=app_settings.autostart_enabled(),
        on_change=on_autostart,
        active_color=components.KEY_HIGHLIGHT_COLOR,
    )

    card = ft.Container(
        content=ft.Column(
            controls=[
                ft.Text("설정", size=20, weight=ft.FontWeight.BOLD, color="#FFFFFF"),
                _setting_row(
                    "닫기를 누르면 백그라운드로 전환",
                    "창을 닫아도 리매핑은 계속 동작합니다. 끄면 창을 닫을 때 리매핑도 꺼집니다.",
                    close_switch,
                ),
                _setting_row(
                    "컴퓨터를 켜면 백그라운드만 시작",
                    "Windows에 로그인하면 창 없이 리매핑만 실행합니다.",
                    autostart_switch,
                ),
                _setting_row(
                    "상세 로그",
                    f"다음 실행부터 시작 단계별 시간을 {app_settings.LOG_DIR}에 남깁니다.",
                    verbose_switch,
                ),
                message,
            ],
            spacing=24,
            tight=True,
        ),
        width=640,
        bgcolor=CARD_COLOR,
        border_radius=ft.BorderRadius.all(12),
        padding=ft.Padding.all(24),
    )

    return ft.View(
        route="/settings",
        bgcolor="#595959",
        padding=ft.Padding.all(20),
        controls=[
            ft.Column(
                controls=[
                    components.make_nav_bar({"push_route": page.push_route}),
                    ft.Container(
                        content=card,
                        alignment=ft.Alignment.TOP_CENTER,
                        padding=ft.Padding.only(top=40),
                        expand=True,
                    ),
                ],
                expand=True,
            )
        ],
    )
