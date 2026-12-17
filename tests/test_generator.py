import importlib.util
import json
import unittest
from pathlib import Path
from unittest.mock import patch


GENERATOR_PATH = Path(__file__).resolve().parents[1] / "src" / "Beyond the Grid.py"
# Load by path because the generator's filename contains spaces.
SPEC = importlib.util.spec_from_file_location("beyond_the_grid_generator", GENERATOR_PATH)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Unable to load generator module from {GENERATOR_PATH}")
GENERATOR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GENERATOR)


class F1NewsTests(unittest.TestCase):
    def test_fetch_f1_news_returns_six_unique_official_articles(self):
        links = [
            '<a href="/en/latest/article/first">First <span>story</span></a>',
            '<a href="/en/latest/article/first">Duplicate story</a>',
            *[
                f'<a href="/en/latest/article/story-{index}">Story {index}</a>'
                for index in range(2, 9)
            ],
            '<a href="/en/drivers/driver">Not an article</a>',
        ]
        page = "".join(links).encode("utf-8")

        with patch.object(GENERATOR, "fetch_url_bytes", return_value=page):
            articles = GENERATOR.fetch_f1_news()

        self.assertEqual(len(articles), 6)
        self.assertEqual(articles[0]["title"], "First story")
        self.assertEqual(
            articles[0]["url"],
            "https://www.formula1.com/en/latest/article/first"
        )
        self.assertEqual(len({article["url"] for article in articles}), 6)


class OpenF1Tests(unittest.TestCase):
    def test_fetch_2026_driver_speed_averages_filters_invalid_laps(self):
        sessions = [
            {"session_key": 10, "session_type": "Race", "session_name": "Race", "is_cancelled": False},
            {"session_key": 11, "session_type": "Race", "session_name": "Sprint", "is_cancelled": False},
            {"session_key": 12, "session_type": "Race", "session_name": "Race", "is_cancelled": True},
        ]
        drivers = [
            {"session_key": 10, "driver_number": 1, "first_name": "Rafael", "last_name": "Camara", "team_name": "Team A"},
            {"session_key": 11, "driver_number": 1, "first_name": "Rafael", "last_name": "Câmara", "team_name": "Team A"},
            {"session_key": 12, "driver_number": 1, "first_name": "Rafael", "last_name": "Camara", "team_name": "Team A"},
        ]
        laps = [
            {"session_key": 10, "driver_number": 1, "lap_duration": 90, "is_pit_out_lap": False, "st_speed": 300},
            {"session_key": 11, "driver_number": 1, "lap_duration": 91, "is_pit_out_lap": False, "st_speed": 320},
            {"session_key": 10, "driver_number": 1, "lap_duration": 92, "is_pit_out_lap": True, "st_speed": 400},
            {"session_key": 10, "driver_number": 1, "lap_duration": None, "is_pit_out_lap": False, "st_speed": 400},
            {"session_key": 12, "driver_number": 1, "lap_duration": 93, "is_pit_out_lap": False, "st_speed": 500},
            {"session_key": 10, "driver_number": 1, "lap_duration": 94, "is_pit_out_lap": False, "st_speed": None},
        ]
        responses = [sessions, drivers, laps]
        with patch.object(
            GENERATOR,
            "fetch_url_bytes",
            side_effect=[json.dumps(response).encode("utf-8") for response in responses],
        ) as fetch:
            results = GENERATOR.fetch_2026_driver_average_speeds()

        self.assertEqual(results, [{
            "name": "Rafael Câmara",
            "team": "Team A",
            "averageSpeed": 310.0,
            "readingCount": 2,
        }])
        self.assertEqual(fetch.call_count, 3)
        self.assertIn("year=2026&session_type=Race", fetch.call_args_list[0].args[0])
        for call in fetch.call_args_list[1:]:
            self.assertIn("session_key=10", call.args[0])
            self.assertIn("session_key=11", call.args[0])
            self.assertNotIn("session_key=12", call.args[0])


class JolpiTests(unittest.TestCase):
    def test_calendar_winners_follow_pagination_and_exclude_future_results(self):
        def race(season, round_number, circuit_id, driver, team):
            return {
                "season": str(season),
                "round": str(round_number),
                "Circuit": {"circuitId": circuit_id},
                "Results": [{
                    "Driver": {"givenName": driver, "familyName": "Driver"},
                    "Constructor": {"name": team},
                }],
            }

        def response(offset, race_record):
            return {
                "MRData": {
                    "offset": str(offset),
                    "limit": "1",
                    "total": "3",
                    "RaceTable": {"Races": [race_record]},
                }
            }

        pages = [
            response(0, race(2025, 1, "bahrain", "Oscar", "McLaren")),
            response(1, race(2026, 1, "bahrain", "Kimi", "Mercedes")),
            response(2, race(2027, 1, "bahrain", "George", "Williams")),
        ]
        with patch.object(
            GENERATOR,
            "fetch_url_bytes",
            side_effect=[json.dumps(page).encode("utf-8") for page in pages],
        ) as fetch:
            races = GENERATOR.fetch_jolpi_winner_races()
            winners = GENERATOR.build_calendar_recent_winners(races, current_year=2026)

        self.assertEqual(fetch.call_count, 3)
        self.assertIn("offset=0", fetch.call_args_list[0].args[0])
        self.assertIn("offset=1", fetch.call_args_list[1].args[0])
        self.assertIn("offset=2", fetch.call_args_list[2].args[0])
        self.assertEqual(winners[1], [
            {"year": 2026, "driverName": "Kimi Driver", "teamName": "Mercedes"},
            {"year": 2025, "driverName": "Oscar Driver", "teamName": "McLaren"},
        ])
        self.assertEqual(winners[15], [])


class TemplateTests(unittest.TestCase):
    def test_javascript_serialization_escapes_html_sensitive_characters(self):
        value = {"headline": "</script><script>&"}

        serialized = GENERATOR.serialize_for_javascript(value)

        self.assertNotIn("<", serialized)
        self.assertNotIn(">", serialized)
        self.assertNotIn("&", serialized)
        self.assertEqual(json.loads(serialized), value)

    def test_app_template_receives_data_without_unresolved_tokens(self):
        html = GENERATOR.build_app_html([
            {"title": "Example F1 headline", "url": "https://www.formula1.com/example"}
        ], "2026-12-17T13:00:00Z", [
            {"name": "Alex Driver", "team": "Team A", "averageSpeed": 310.0, "readingCount": 2}
        ], {
            1: [{"year": 2026, "driverName": "Kimi Antonelli", "teamName": "Mercedes"}]
        })

        self.assertIn("Example F1 headline", html)
        self.assertIn('const gossipCheckedAt = "2026-12-17T13:00:00Z";', html)
        self.assertIn("2026 Constructor standings", html)
        self.assertIn("function createStandingsSection", html)
        self.assertIn("Alex Driver", html)
        self.assertIn("2026 average speed-trap speed by driver", html)
        self.assertIn("Recent winners at this track", html)
        self.assertIn("Kimi Antonelli", html)
        self.assertNotIn("__F1_NEWS_JSON__", html)
        self.assertNotIn("__GOSSIP_CHECKED_AT_JSON__", html)
        self.assertNotIn("__CONSTRUCTOR_STANDINGS_2026_JSON__", html)
        self.assertNotIn("__DRIVER_SPEED_AVERAGES_2026_JSON__", html)
        self.assertNotIn("__CALENDAR_RECENT_WINNERS_JSON__", html)


if __name__ == "__main__":
    unittest.main()
