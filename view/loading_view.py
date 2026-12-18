import flet as ft

import components


# 백그라운드(리매핑)가 뜰 때까지 보여주는 화면.
# 단일 exe는 시작할 때 압축을 푸느라 몇 초 걸린다.
def loading_view():
    return ft.View(
        route="/loading",
        bgcolor="#595959",
        controls=[
            ft.Container(
                content=ft.Column(
                    controls=[
                        ft.ProgressRing(
                            width=48,
                            height=48,
                            stroke_width=5,
                            color=components.KEY_HIGHLIGHT_COLOR,
                        ),
                        ft.Text(
                            "백그라운드를 시작하는 중...", size=16, color="#FFFFFF"
                        ),
                    ],
                    spacing=20,
                    tight=True,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                alignment=ft.Alignment.CENTER,
                expand=True,
            )
        ],
    )
