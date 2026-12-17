"""Serve the generated dashboard and periodically refresh its F1 headlines."""

import json
import logging
import subprocess
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit


LOGGER = logging.getLogger("beyond_the_grid.preview")
PROJECT_DIR = Path(__file__).resolve().parent.parent
APP_DIR = PROJECT_DIR / "beyond_the_grid"
APP_FILE = APP_DIR / "index.html"
GENERATOR_FILE = PROJECT_DIR / "src" / "Beyond the Grid.py"
PORT = 8765
WATCH_INTERVAL_SECONDS = 1
REFRESH_INTERVAL_SECONDS = 30 * 60

RELOAD_SCRIPT = """<script>
(() => {
  let lastVersion;
  async function checkForUpdates() {
    try {
      const response = await fetch("/__version", { cache: "no-store" });
      if (!response.ok) {
        throw new Error(`Preview version check failed: HTTP ${response.status}`);
      }
      const { version } = await response.json();
      if (lastVersion && version !== lastVersion) {
        window.location.reload();
      }
      lastVersion = version;
    } catch (error) {
      console.error("[preview] Unable to check for app updates", error);
    }
  }
  checkForUpdates();
  window.setInterval(checkForUpdates, 1000);
})();
</script>"""


class PreviewHandler(SimpleHTTPRequestHandler):
    """Serve the app assets and add a local-only browser reload check."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(APP_DIR), **kwargs)

    def _send_body(self, body: bytes, content_type: str, cache_control: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", cache_control)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        request_path = urlsplit(self.path).path
        if request_path == "/__version":
            # The modification time is a lightweight token for detecting regenerated pages.
            version = str(APP_FILE.stat().st_mtime_ns)
            body = json.dumps({"version": version}).encode("utf-8")
            self._send_body(body, "application/json; charset=utf-8", "no-store")
            return

        if request_path in {"/", "/index.html"}:
            page = APP_FILE.read_text(encoding="utf-8")
            page = page.replace("</body>", f"{RELOAD_SCRIPT}\n</body>")
            body = page.encode("utf-8")
            self._send_body(body, "text/html; charset=utf-8", "no-cache")
            return

        super().do_GET()

    def log_message(self, format_string: str, *args: Any) -> None:
        LOGGER.info("%s - %s", self.address_string(), format_string % args)


def refresh_app_when_due(stop_event: threading.Event) -> None:
    """Refresh after source edits and periodically to fetch current F1 headlines."""
    last_modified = GENERATOR_FILE.stat().st_mtime_ns
    next_refresh = time.monotonic() + REFRESH_INTERVAL_SECONDS
    while not stop_event.wait(WATCH_INTERVAL_SECONDS):
        try:
            modified = GENERATOR_FILE.stat().st_mtime_ns
        except OSError:
            LOGGER.exception("Unable to check the app generator timestamp")
            continue

        now = time.monotonic()
        generator_changed = modified != last_modified
        if not generator_changed and now < next_refresh:
            continue

        last_modified = modified
        next_refresh = now + REFRESH_INTERVAL_SECONDS
        if generator_changed:
            LOGGER.info("Generator changed; refreshing the app")
        else:
            LOGGER.info("Scheduled headline refresh; refreshing the app")
        try:
            result = subprocess.run(
                [sys.executable, str(GENERATOR_FILE), "--refresh"],
                cwd=PROJECT_DIR,
                capture_output=True,
                text=True,
                check=False,
            )
        except OSError:
            LOGGER.exception("Unable to start the app refresh process")
            continue

        if result.stdout.strip():
            LOGGER.info("%s", result.stdout.strip())
        if result.returncode:
            LOGGER.error(
                "App refresh failed with exit code %d: %s",
                result.returncode,
                result.stderr.strip(),
            )
        else:
            LOGGER.info("App refresh completed; connected browsers will reload")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    if not APP_FILE.is_file():
        raise FileNotFoundError(
            f"Generated app not found at {APP_FILE}. Run "
            '"python "src\\Beyond the Grid.py"" before starting the preview.'
        )

    stop_event = threading.Event()
    watcher = threading.Thread(
        target=refresh_app_when_due,
        args=(stop_event,),
        name="app-refresh-watcher",
        daemon=True,
    )
    watcher.start()

    server = ThreadingHTTPServer(("127.0.0.1", PORT), PreviewHandler)
    LOGGER.info("Serving Beyond The Grid at http://127.0.0.1:%d/", PORT)
    LOGGER.info(
        "Watching %s for changes and refreshing headlines every %d minutes",
        GENERATOR_FILE,
        REFRESH_INTERVAL_SECONDS // 60,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        LOGGER.info("Stopping the Beyond The Grid preview server")
    finally:
        stop_event.set()
        server.server_close()
        watcher.join(timeout=WATCH_INTERVAL_SECONDS + 1)


if __name__ == "__main__":
    main()
