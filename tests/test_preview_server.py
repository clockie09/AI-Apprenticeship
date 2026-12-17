import importlib.util
import subprocess
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch


PREVIEW_SERVER_PATH = Path(__file__).resolve().parents[1] / "src" / "preview_server.py"
SPEC = importlib.util.spec_from_file_location("beyond_the_grid_preview_server", PREVIEW_SERVER_PATH)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Unable to load preview server module from {PREVIEW_SERVER_PATH}")
PREVIEW_SERVER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PREVIEW_SERVER)


class PreviewRefreshTests(unittest.TestCase):
    def run_watcher_once(self, modified_times, monotonic_times):
        stop_event = Mock()
        stop_event.wait.side_effect = [False, True]
        completed = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout="",
            stderr="",
        )

        with patch.object(PREVIEW_SERVER, "GENERATOR_FILE") as generator_file, \
                patch.object(PREVIEW_SERVER.time, "monotonic", side_effect=monotonic_times), \
                patch.object(PREVIEW_SERVER.subprocess, "run", return_value=completed) as run:
            generator_file.stat.side_effect = [
                SimpleNamespace(st_mtime_ns=modified_time)
                for modified_time in modified_times
            ]
            PREVIEW_SERVER.refresh_app_when_due(stop_event)

        return run

    def test_scheduled_refresh_runs_after_interval(self):
        run = self.run_watcher_once(
            modified_times=[1, 1],
            monotonic_times=[0, PREVIEW_SERVER.REFRESH_INTERVAL_SECONDS],
        )

        self.assertEqual(run.call_count, 1)
        self.assertEqual(run.call_args.args[0][-1], "--refresh")

    def test_generator_change_refreshes_immediately(self):
        run = self.run_watcher_once(
            modified_times=[1, 2],
            monotonic_times=[0, 0],
        )

        self.assertEqual(run.call_count, 1)
        self.assertEqual(run.call_args.args[0][-1], "--refresh")


if __name__ == "__main__":
    unittest.main()
