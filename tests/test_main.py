"""앱이 키보드 화면으로 시작하고, 설정 화면 없이 키보드·마우스만 오가는지 확인한다."""

import asyncio
import unittest
from types import SimpleNamespace
from unittest import mock

import main


class FakePage:
    def __init__(self):
        self.route = "/"
        self.views = []
        self.window = SimpleNamespace(width=0, height=0)
        self.on_route_change = None
        self.on_view_pop = None

    def update(self):
        pass

    async def push_route(self, route):
        self.route = route
        self.on_route_change(None)


class MainRoutingTests(unittest.TestCase):
    def setUp(self):
        patches = [
            mock.patch.object(main.backend_client, "ensure_background"),
            mock.patch.object(
                main.view,
                "keyboard_view",
                side_effect=lambda page: SimpleNamespace(route="/keyboard"),
            ),
            mock.patch.object(
                main.view,
                "mouse_view",
                side_effect=lambda page: SimpleNamespace(route="/mouse"),
            ),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        self.page = FakePage()
        main.main(self.page)

    def routes(self):
        return [v.route for v in self.page.views]

    def test_starts_on_keyboard(self):
        self.assertEqual(self.page.route, "/keyboard")
        self.assertEqual(self.routes(), ["/keyboard"])

    def test_mouse_and_back(self):
        asyncio.run(self.page.push_route("/mouse"))
        self.assertEqual(self.routes(), ["/keyboard", "/mouse"])
        asyncio.run(self.page.on_view_pop(None))
        self.assertEqual(self.page.route, "/keyboard")
        self.assertEqual(self.routes(), ["/keyboard"])

    def test_back_on_keyboard_does_nothing(self):
        asyncio.run(self.page.on_view_pop(None))
        self.assertEqual(self.routes(), ["/keyboard"])

    def test_no_settings_view(self):
        self.assertFalse(hasattr(main.view, "settings_view"))


if __name__ == "__main__":
    unittest.main()
