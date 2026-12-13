"""Synthetic examples of the public plugin's display context."""
import os
import unittest
from unittest.mock import patch

with patch.dict(os.environ, PTV_DEV_ID="fixture", PTV_API_KEY="fixture"):
    from app import main


def fixture(count=3, stops=8):
    names = ["Belgrave", "Lilydale", "Glen Waverley", "Alamein", "Ringwood", "Box Hill"]
    departures = [
        dict(destination=name, scheduled_time=f"9:{10+i*5} am",
             estimated_time=f"9:{12+i*5} am", platform_label=str(i+1),
             train_type="Stops All" if i % 2 else "Ltd Express")
        for i, name in enumerate(names[:count])
    ]
    pattern = [
        dict(name=f"Station {i+1}", is_current=i == 0, is_express=i % 3 == 1)
        for i in range(stops)
    ]
    return dict(station_name="Melbourne Central", updated_at="9:08 am",
                stop_columns=[pattern[i:i+6] for i in range(0, stops, 6)],
                departures=departures)


class ViewTests(unittest.TestCase):
    def test_shared_structure_and_refresh_marker(self):
        data = fixture()
        views = main.render_views(data)
        self.assertEqual(set(views), {
            "markup", "markup_half_horizontal", "markup_half_vertical", "markup_quadrant",
        })
        markers = set()
        for html in views.values():
            self.assertEqual(html.count('class="layout '), 1)
            self.assertEqual(html.count('class="title_bar"'), 1)
            self.assertIn("Melbourne Central", html)
            self.assertIn("Updated 9:08 am", html)
            self.assertIn("Belgrave", html)
            self.assertIn("Lilydale", html)
            markers.add(html.split("<!-- refresh_slot=")[1].split("-->")[0])
        self.assertEqual(len(markers), 1)
        self.assertNotIn("refresh_slot", data)

    def test_empty_and_single_departure(self):
        for html in main.render_views(fixture(0, 0)).values():
            self.assertIn("No departures", html)
            self.assertNotIn("<table", html)
        for html in main.render_views(fixture(1, 0)).values():
            self.assertIn("Belgrave", html)
            self.assertNotIn("<table", html)
            self.assertNotIn("No departures", html)

    def test_crowded_board(self):
        data = fixture(6, 24)
        data["departures"][2]["destination"] = "Long destination <example> & surrounds"
        views = main.render_views(data)
        for key, html in views.items():
            self.assertIn("Long destination &lt;example&gt; &amp; surrounds", html)
            self.assertEqual('class="table table--small"' in html, key == "markup_quadrant")
            self.assertEqual('data-table-limit="true"' in html, key != "markup_half_horizontal")
            if "<table" in html:
                self.assertIn('data-table-overflow-counter="false"', html)
        self.assertEqual(views["markup"].split('<div class="pid-pt">')[0].count('class="stop-col"'), 4)
        vertical = views["markup_half_vertical"]
        self.assertIn('class="table table--xsmall"', vertical)
        self.assertEqual(vertical.count('class="stop-col"'), 2)
        self.assertIn(">Station 24</span>", vertical)
        self.assertNotIn("Station 1", views["markup_quadrant"])

    def test_shared_track_markers(self):
        views = main.render_views(fixture(3, 24))
        landscape, portrait = views["markup"].split('<div class="pid-pt">')
        for board in (landscape, portrait, views["markup_half_horizontal"], views["markup_half_vertical"]):
            self.assertEqual(board.count('class="stop-track-line"'), 24)
            self.assertEqual(board.count('class="stop-track-dot"'), 24)
            self.assertEqual(board.count('class="stop-row is-current"'), 1)
            self.assertEqual(board.count('class="stop-row is-express"'), 8)
        self.assertNotIn('class="stopping-pattern"', views["markup_quadrant"])

    def test_half_vertical_stop_order(self):
        for count, columns in [(0, 0), (6, 1), (7, 2), (13, 2), (24, 2)]:
            with self.subTest(stops=count):
                html = main.render_views(fixture(6, count))["markup_half_vertical"]
                self.assertEqual(html.count('class="stop-col"'), columns)
                positions = [html.index(f">Station {i}</span>") for i in range(1, count + 1)]
                self.assertEqual(positions, sorted(positions))

    def test_portrait_stop_order_and_footer_budget(self):
        for count, columns in [(0, 0), (15, 1), (16, 2), (24, 2)]:
            with self.subTest(stops=count):
                views = main.render_views(fixture(6, count))
                portrait = views["markup"].split('<div class="pid-pt">')[1]
                self.assertEqual(portrait.count('class="stop-col"'), columns)
                self.assertEqual(portrait.count('class="esc-dep-row"'), 4)
                names = [f">Station {i}</span>" for i in range(1, count + 1)]
                positions = [portrait.index(name) for name in names]
                self.assertEqual(positions, sorted(positions))
                self.assertIn('class="hh-estimate">9:12 am', views["markup_half_horizontal"])

    def test_missing_estimate_and_platform_zero(self):
        ptv = main.PTVClient("fixture", "fixture")
        departure = dict(run_id=1, direction_id=2, scheduled_departure_utc="2026-06-01T00:05:00Z")
        first, second = ptv._process_departures({
            "departures": [dict(departure, platform_number=0), departure],
            "runs": {"1": {"destination_name": None}},
            "directions": {"2": {"direction_name": "Belgrave Station"}},
        })
        self.assertEqual(first["platform"], 0)
        self.assertEqual(second["platform"], "")
        self.assertEqual(first["destination"], "Belgrave")
        self.assertEqual(first["estimated_time"], "10:05 am")
        self.assertEqual(first["estimated_time"], first["scheduled_time"])
