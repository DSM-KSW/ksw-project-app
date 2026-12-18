"""앱 시작(로딩 → 키보드), 화면 이동, 창 닫기 동작을 확인한다."""

import asyncio
import unittest
from types import SimpleNamespace
from unittest import mock

import flet as ft

import main


class FakeWindow:
    def __init__(self):
        self.width = self.height = 0
        self.prevent_close = False
        self.on_event = None
        self.destroyed = False

    async def destroy(self):
        self.destroyed = True


class FakePage:
    def __init__(self):
        self.route = "/"
        self.title = ""
        self.views = []
        self.window = FakeWindow()
        self.on_route_change = None
        self.on_view_pop = None
        self.tasks = []

    def update(self):
        pass

    def run_task(self, handler):
        self.tasks.append(handler)

    async def push_route(self, route):
        self.route = route
        self.on_route_change(None)


def fake_view(route):
    return lambda page=None: SimpleNamespace(route=route)


class MainTests(unittest.TestCase):
    def setUp(self):
        self.settings = {"close_to_background": True, "verbose_log": False}
        self.ensure = mock.Mock()
        patches = [
            mock.patch.object(main.backend_client, "ensure_background", self.ensure),
            mock.patch.object(main.backend_client, "shutdown_background"),
            mock.patch.object(main.app_settings, "refresh_autostart"),
            mock.patch.object(main.app_settings, "load", lambda: dict(self.settings)),
            mock.patch.object(main.view, "loading_view", fake_view("/loading")),
            mock.patch.object(main.view, "keyboard_view", fake_view("/keyboard")),
            mock.patch.object(main.view, "mouse_view", fake_view("/mouse")),
            mock.patch.object(main.view, "settings_view", fake_view("/settings")),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        self.page = FakePage()
        main.main(self.page)

    def finish_loading(self):
        for task in self.page.tasks:
            asyncio.run(task())

    def routes(self):
        return [v.route for v in self.page.views]

    def close_window(self):
        event = SimpleNamespace(type=ft.WindowEventType.CLOSE)
        asyncio.run(self.page.window.on_event(event))

    def test_shows_loading_until_background_is_ready(self):
        self.assertEqual(self.routes(), ["/loading"])
        self.ensure.assert_not_called()
        self.finish_loading()
        self.ensure.assert_called_once()
        self.assertEqual(self.page.route, "/keyboard")
        self.assertEqual(self.routes(), ["/keyboard"])

    def test_backend_failure_still_opens_keyboard(self):
        self.ensure.side_effect = TimeoutError("timeout")
        self.finish_loading()
        self.assertIn("백엔드 연결 실패", self.page.title)
        self.assertEqual(self.routes(), ["/keyboard"])

    def test_mouse_settings_and_back(self):
        self.finish_loading()
        asyncio.run(self.page.push_route("/mouse"))
        self.assertEqual(self.routes(), ["/keyboard", "/mouse"])
        asyncio.run(self.page.push_route("/settings"))
        self.assertEqual(self.routes(), ["/keyboard", "/settings"])
        asyncio.run(self.page.on_view_pop(None))
        self.assertEqual(self.page.route, "/keyboard")
        self.assertEqual(self.routes(), ["/keyboard"])

    def test_back_on_keyboard_does_nothing(self):
        self.finish_loading()
        asyncio.run(self.page.on_view_pop(None))
        self.assertEqual(self.routes(), ["/keyboard"])

    def test_close_keeps_background_by_default(self):
        self.assertTrue(self.page.window.prevent_close)
        self.close_window()
        main.backend_client.shutdown_background.assert_not_called()
        self.assertTrue(self.page.window.destroyed)

    def test_close_stops_background_when_setting_off(self):
        self.settings["close_to_background"] = False
        self.close_window()
        main.backend_client.shutdown_background.assert_called_once()
        self.assertTrue(self.page.window.destroyed)


if __name__ == "__main__":
    unittest.main()
