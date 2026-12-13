"""Exercise both delivery paths without contacting PTV or a real webhook."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

with patch.dict(os.environ, PTV_DEV_ID="fixture", PTV_API_KEY="fixture"):
    from app import main


class PipelineTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(main.db, "DATABASE_PATH", str(Path(directory) / "test.db")))
        self.enterContext(patch.multiple(
            main.settings, ptv_dev_id="fixture", ptv_api_key="fixture",
            trmnl_webhook_url="https://example.invalid/webhook", public_cache_seconds=60,
            default_stop_id=10, default_route_type=3, platform_numbers="1,2", station_name="A & B",
        ))
        self.requests = []
        self.payloads = []
        client = httpx.AsyncClient
        self.app_client = client(transport=httpx.ASGITransport(app=main.app), base_url="http://test")
        self.addAsyncCleanup(self.app_client.aclose)
        self.enterContext(patch.object(
            httpx, "AsyncClient", lambda: client(transport=httpx.MockTransport(self.respond))
        ))

    def respond(self, request):
        if request.url.path == "/webhook":
            self.payloads.append(json.loads(request.content))
            return httpx.Response(200, json={"success": True})

        self.requests.append(request.url)
        if request.url.path.startswith("/v3/departures/"):
            return httpx.Response(200, json={
                "departures": [{
                    "run_id": 1, "direction_id": 2, "run_ref": "rail", "platform_number": 0,
                    "scheduled_departure_utc": "2099-06-01T00:05:00Z",
                    "estimated_departure_utc": "2099-06-01T00:07:00Z",
                }],
                "runs": {"1": {"destination_name": "East & West Station", "express_stop_count": 1}},
            })

        self.assertIn("/v3/pattern/run/rail/", request.url.path)
        ids = [9, 10, 11, 12] if request.url.params.get("include_skipped_stops") else [9, 10, 12]
        return httpx.Response(200, json={
            "departures": [{"stop_id": i} for i in ids],
            "stops": {str(i): {"stop_name": f"Stop {i}"} for i in ids},
        })

    async def test_metro_markup_and_cache(self):
        await main.db.init_db()
        await main.db.create_user("user", "fixture")
        await main.db.update_user_settings("user", 10, "A & B", platform_numbers="1,2")
        for expected_requests, suffix in [(3, ""), (3, ""), (6, "?force_refresh=1")]:
            response = await self.app_client.post("/trmnl/markup" + suffix, data={"user_uuid": "user"})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(len(self.requests), expected_requests)
            views = response.json()
            self.assertEqual(set(views), set(main.VIEW_TEMPLATES))
            for html in views.values():
                self.assertIn("East &amp; West", html)
                self.assertIn("A &amp; B", html)
            self.assertIn('class="stop-row is-express"', views["markup_half_vertical"])
            self.assertNotIn("Stop 9", views["markup"])
        self.assertEqual(self.requests[0].params.get_list("platform_numbers"), ["1", "2"])
        cached = json.loads((await main.db.get_user("user"))["cached_departures"])
        self.assertNotIn("refresh_slot", cached)
        self.assertEqual(cached["departures"][0]["platform_label"], 0)

    async def test_vline_webhook(self):
        await main.push_departures_to_trmnl()
        self.assertEqual(self.requests[0].path, "/v3/departures/route_type/3/stop/10")
        self.assertNotIn("platform_numbers", self.requests[0].params)
        self.assertEqual(len(self.payloads), 1)
        self.assertEqual(set(self.payloads[0]), {"merge_variables"})
        data = self.payloads[0]["merge_variables"]
        self.assertEqual(set(data), {"departures", "stop_columns", "route_type", "updated_at", "station_name"})
        self.assertEqual(data["station_name"], "A & B")
        self.assertEqual(data["route_type"], 3)
        self.assertEqual(data["departures"][0]["destination"], "East & West")
        self.assertEqual(data["departures"][0]["estimated_time"], "10:07 am")
        self.assertTrue(data["stop_columns"][0][0]["is_current"])
        self.assertTrue(data["stop_columns"][0][1]["is_express"])
