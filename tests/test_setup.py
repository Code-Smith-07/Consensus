import unittest
from unittest.mock import patch

import httpx

from backend.game import Settings
from backend.model import prepare


class SetupTests(unittest.IsolatedAsyncioTestCase):
    async def test_download_cache_and_fallback(self):
        cfg = Settings(["human", "ai", "ai"], 2, 60, 30, "test:1b")
        for cached, failure in [(True, False), (False, False), (False, True)]:
            requests = []

            def handle(req):
                path = req.url.path
                requests.append(path)
                if path == "/api/show":
                    return httpx.Response(200 if cached else 404)
                if path == "/api/pull":
                    if failure:
                        return httpx.Response(200, json={"error": "download interrupted"})
                    return httpx.Response(200, json={"status": "success"})
                return httpx.Response(200, json={"done": True})

            client = httpx.AsyncClient(transport=httpx.MockTransport(handle), base_url="http://test")
            with patch("backend.model.httpx.AsyncClient", return_value=client):
                effective = await prepare(cfg)
            self.assertEqual(effective.ollama_model, None if failure else cfg.ollama_model)
            self.assertEqual("/api/pull" in requests, not cached)
            self.assertEqual("/api/generate" in requests, not failure)

    async def test_skip_model(self):
        with patch("backend.model.httpx.AsyncClient") as client:
            for cfg in [Settings(["human"]*3, 2, 60, 30, "test:1b"),
                        Settings(["human", "ai", "ai"], 2, 60, 30)]:
                self.assertIs(await prepare(cfg), cfg)
            client.assert_not_called()
