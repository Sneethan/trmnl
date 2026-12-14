"""Exercise both delivery paths without contacting PTV or a real webhook."""
from datetime import datetime, timedelta, timezone
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

with patch.dict(os.environ, PTV_DEV_ID="fixture", PTV_API_KEY="fixture"):
    from app import main, preview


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
        self.client_class = client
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
        if request.url.path.startswith("/v3/search/"):
            return httpx.Response(200, json={"stops": [
                {"stop_id": 11, "route_type": 2, "stop_name": "Station St", "stop_suburb": "Reservoir"},
                {"stop_id": 10, "route_type": 2, "stop_name": "Reservoir Station ",
                 "stop_suburb": "Reservoir", "routes": [{"route_id": 42, "route_number": "16A"}]},
                {"stop_id": 12, "route_type": 0, "stop_name": "Reservoir Station"},
            ]})

        if request.url.path == "/v3/directions/route/42":
            return httpx.Response(200, json={"directions": [
                {"direction_id": i, "direction_name": f"Direction {i}"} for i in (2, 6, 7)
            ]})
        if request.url.path.startswith("/v3/stops/route/42/"):
            # As on bus 556, the same stop appears in both direction lists.
            sequence = 29 if request.url.params["direction_id"] == "6" else 0
            return httpx.Response(200, json={"stops": [{"stop_id": 10, "stop_sequence": sequence}]})

        if request.url.path.startswith(("/v3/departures/route_type/1/", "/v3/departures/route_type/2/")):
            self.assertIn("route", request.url.params.get_list("expand"))
            self.assertNotIn("platform_numbers", request.url.params)
            now = datetime.now(timezone.utc)
            return httpx.Response(200, json={
                "departures": [{
                    "run_id": -1, "run_ref": "bus", "direction_id": i, "route_id": 42,
                    "scheduled_departure_utc": (now + timedelta(minutes=i)).isoformat(),
                } for i in (5, 4, 3, 2, 1)],
                "runs": {"bus": {"destination_name": "A & B Station"}},
                "directions": {str(i): {"direction_name": f"Direction {i}"} for i in range(2, 6)},
                "routes": {"42": {"route_number": "16A"}},
            })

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

    async def test_stop_boards(self):
        stops = (await main.search_stations("Reservoir Station", 2))["stops"]
        self.assertEqual([s["stop_id"] for s in stops], [10, 11])
        self.assertEqual(stops[0]["routes"], [{"id": 42, "number": "16A"}])
        self.assertEqual(stops[0]["suburb"], "Reservoir")
        for mode, service in [(1, "Tram"), (2, "Bus")]:
            data = await main.fetch_departure_data(10, mode, [1])
            data["station_name"] = "Test stop"
            self.assertNotIn("stop_columns", data)
            for key, html in main.render_views(data).items():
                self.assertIn(f"{service} departures", html)
                self.assertEqual(html.count('class="title_bar"'), 1)
                self.assertRegex(html, r'Updated \d{1,2}:\d{2} [ap]m')
                self.assertIn('<span class="title">Transport Victoria</span>', html)
                self.assertIn("A &amp; B Station", html)
                self.assertIn("Direction 2", html)
                self.assertNotIn("Direction 5", html)
                compact = key in ("markup_half_horizontal", "markup_quadrant")
                self.assertEqual(html.count('class="sb-line sb-row"'), 2 if compact else 4)
                self.assertIn("+3 more" if compact else "+1 more", html)
            data["departures"] = []
            for html in main.render_views(data).values():
                self.assertIn("No upcoming", html)
                self.assertIn('class="title_bar"', html)
        self.assertEqual(len(self.requests), 3)

    def test_night_network_badges(self):
        for mode, numbers, marked in [
            (1, ("19", "67", "75", "86", "96", "109"), True),
            (1, ("1", "16", "59", "109A"), False),
            (2, ("19", "109"), False),
        ]:
            for number in numbers:
                with self.subTest(mode=mode, number=number):
                    dep = dict(route_id=42, route_number=number, direction_id=0,
                               destination="Example", scheduled_departure_utc="2099-06-01T00:00:00Z")
                    boards = main.render_views(dict(route_type=mode, departures=[dep], stop_id=10,
                                                    station_name="Test stop", updated_at="9:00am"))
                    for html in boards.values():
                        self.assertEqual(html.count('aria-label="Night Network"'), int(marked))
                        self.assertEqual(f'{number}<svg class="sb-moon"' in html, marked)

    async def test_stop_times_recomputed_from_cache(self):
        now = datetime(2026, 6, 1, tzinfo=timezone.utc)
        deps = []
        for minutes in (-2, 0, 5, 12, 40):
            at = (now + timedelta(minutes=minutes)).isoformat()
            deps.append(dict(route_id=42, direction_id=9, route_number="16", destination="Kew",
                             scheduled_departure_utc=at,
                             estimated_departure_utc=None if minutes == 12 else at))
        times = main._stop_rows(deps, now)[0]["times"]
        self.assertEqual([t["label"] for t in times], ["10:00am", "10:05am", "10:12am"])
        self.assertEqual([t["live"] for t in times], [True, True, False])
        later = now + timedelta(minutes=2)
        times = main._stop_rows(deps, later, 24)[0]["times"]
        self.assertEqual([t["label"] for t in times], ["10:05", "10:12", "10:40"])
        self.assertEqual(main._clock(datetime(2026, 1, 1, 13, tzinfo=timezone.utc), 24), "00:00")
        self.assertEqual(main._stop_rows(deps, now + timedelta(hours=1)), [])

    async def test_direction_discovery(self):
        response = await self.app_client.get("/api/stations/services?route_type=1&stop_id=10&route_id=42")
        self.assertEqual(response.status_code, 200)
        services = response.json()["services"]
        self.assertEqual({s["direction_id"] for s in services}, {1, 2, 3, 4, 5, 6})
        self.assertEqual(len(self.requests), 4)

    async def test_setup_filters_and_reset(self):
        await main.db.init_db()
        response = await self.app_client.post("/setup/save", data={
            "callback_url": "/done", "token": "fixture", "stop_id": 10,
            "station_name": "Example", "route_type": 2, "service": ["42:2", "42:4"], "clock_format": 24,
        })
        self.assertEqual(response.status_code, 302)
        await self.app_client.post("/install/success", headers={"Authorization": "Bearer fixture"},
                                   json={"user": {"uuid": "user"}})
        user = await main.db.get_user("user")
        self.assertEqual(user["clock_format"], 24)
        self.assertEqual(json.loads(user["selected_services"]), [
            {"route_id": 42, "direction_id": 2}, {"route_id": 42, "direction_id": 4},
        ])
        for _ in range(2):
            response = await self.app_client.post("/trmnl/markup", data={"user_uuid": "user"})
            for html in response.json().values():
                self.assertIn("Direction 2", html)
                self.assertIn("Direction 4", html)
                self.assertNotIn("Direction 3", html)
                self.assertNotIn(" min</span>", html)
                self.assertIn('class="sb-scheduled"', html)
        self.assertEqual(len(self.requests), 3)
        self.assertEqual(self.requests[-1].params["direction_id"], "4")
        form = dict(uuid="user", stop_id=10, station_name="Example", route_type=2)
        invalid = await self.app_client.post("/manage/save", data={**form, "service": "oops"})
        self.assertEqual(invalid.status_code, 422)
        reset = await self.app_client.post("/manage/save", data={**form, "route_type": 0})
        self.assertEqual(reset.status_code, 200)
        await main.db.set_cached_departures("user", {"departures": []}, user["updated_at"])
        user = await main.db.get_user("user")
        self.assertIsNone(user["cached_departures"])
        self.assertIsNone(user["selected_services"])

    async def test_route_limit_applies_to_all_forms(self):
        await main.db.init_db()
        await main.db.create_user("user", "fixture")
        self.enterContext(patch.object(main.settings, "dev_preview", True))
        async with self.client_class(transport=httpx.ASGITransport(app=preview.create_app()),
                                     base_url="http://test") as dev:
            for values in ([], ["all"], ["42:1", "42:2", "42:3", "42:4"]):
                form = dict(stop_id=10, station_name="Test", route_type=2, service=values)
                for client, path, extra in [
                    (self.app_client, "/manage/save", {"uuid": "user"}),
                    (self.app_client, "/setup/save", {"callback_url": "/done"}),
                    (dev, "/dev/preview/render", {}),
                ]:
                    result = await client.post(path, data={**form, **extra})
                    self.assertEqual(result.status_code, 422, (values, path))
        self.assertEqual((await main.db.get_user("user"))["route_type"], 0)
        self.assertFalse(self.requests)

    async def test_switch_to_tram_in_manage(self):
        await main.db.init_db()
        await main.db.create_user("user", "fixture")
        await main.db.set_cached_departures("user", {"departures": [], "route_type": 0})
        response = await self.app_client.post("/manage/save", data={
            "uuid": "user", "stop_id": 10, "station_name": "Test stop", "route_type": 1,
            "platform_numbers": "1,2", "service": ["42:1", "42:2", "42:3"],
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn('<option value="1" selected>Tram</option>', response.text)
        user = await main.db.get_user("user")
        self.assertIsNone(user["platform_numbers"])
        self.assertIsNone(user["cached_departures"])
        response = await self.app_client.post("/trmnl/markup", data={"user_uuid": "user"})
        self.assertIn("Tram departures", response.json()["markup_quadrant"])

    async def test_preview_is_opt_in_and_isolated(self):
        self.enterContext(patch.object(main.settings, "dev_preview", False))
        self.assertFalse(preview.create_app().routes)
        main.settings.dev_preview = True
        self.assertEqual((await self.app_client.get("/dev/preview")).status_code, 404)
        self.app_client = self.client_class(transport=httpx.ASGITransport(app=preview.create_app()), base_url="http://test")
        self.addAsyncCleanup(self.app_client.aclose)
        page = await self.app_client.get("/dev/preview")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Sample departures", page.text)
        self.assertIn("/dev/preview/api/stations/search", page.text)
        self.assertNotIn("example.invalid", page.text)
        self.assertFalse(self.requests)
        for path in ("/manage", "/refresh", "/trmnl/markup", "/docs", "/openapi.json"):
            self.assertEqual((await self.app_client.get(path)).status_code, 404)
        result = await self.app_client.post("/dev/preview/render", data={
            "stop_id": 10, "station_name": "A & B", "route_type": 2, "service": "42:2",
        })
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.headers["cache-control"], "no-store")
        self.assertEqual(set(result.json()), {"12", "24"})
        for views in result.json().values():
            self.assertEqual(set(views), set(main.VIEW_TEMPLATES))
            for html in views.values():
                self.assertIn("A &amp; B", html)
                self.assertIn("Direction 2", html)
                self.assertNotIn("Direction 3", html)
        self.assertEqual(len(self.requests), 2)  # stop query and sparse direction fallback
        self.assertFalse(self.payloads)
        self.assertFalse(Path(main.db.DATABASE_PATH).exists())

    async def test_preview_rail_and_errors(self):
        self.enterContext(patch.object(main.settings, "dev_preview", True))
        self.app_client = self.client_class(transport=httpx.ASGITransport(app=preview.create_app()), base_url="http://test")
        self.addAsyncCleanup(self.app_client.aclose)
        form = {"stop_id": 10, "station_name": "Example", "route_type": 0}
        path = "/dev/preview/render"
        invalid = await self.app_client.post(path, data={**form, "platform_numbers": "oops"})
        self.assertEqual(invalid.status_code, 422)
        response = await self.app_client.post(path, data={**form, "platform_numbers": "1,2"})
        self.assertEqual(self.requests[0].params.get_list("platform_numbers"), ["1", "2"])
        self.assertIn("East &amp; West", response.json()["12"]["markup"])
        with patch.object(preview, "fetch_departure_data", side_effect=httpx.ReadTimeout("secret")):
            failed = await self.app_client.post(path, data=form)
        self.assertEqual(failed.status_code, 502)
        self.assertNotIn("secret", failed.text)
