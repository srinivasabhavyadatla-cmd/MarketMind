"""MarketMind pure-Python WSGI entry point (Gunicorn & local dev server compatible)."""

from __future__ import annotations

import logging
import os
import subprocess
import sys
from pathlib import Path
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

# Ensure backend directory is on sys.path whether run from root or backend/
BACKEND_DIR = Path(__file__).resolve().parent
if __name__ == "__main__" and sys.prefix == sys.base_prefix and os.environ.get("MARKETMIND_NO_REEXEC") != "1":
    _venv_candidates = [
        BACKEND_DIR / ".venv" / "Scripts" / "python.exe",
        BACKEND_DIR / ".venv" / "bin" / "python",
    ]
    for _venv_py in _venv_candidates:
        if _venv_py.is_file() and Path(sys.executable).resolve() != _venv_py.resolve():
            _env = os.environ.copy()
            _env["MARKETMIND_NO_REEXEC"] = "1"
            raise SystemExit(subprocess.call([str(_venv_py), str(Path(__file__).resolve()), *sys.argv[1:]], env=_env))

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import Settings  # noqa: E402
from database.db import init_db  # noqa: E402
from routes.api import router  # noqa: E402

logging.basicConfig(
    level=logging.INFO if not Settings.DEBUG else logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("marketmind")

# Initialize SQLite schema on module import (safe for Gunicorn workers)
init_db()

# WSGI callable for Gunicorn: `gunicorn main:app`
app = router


class ThreadedWSGIServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True


class QuietRequestHandler(WSGIRequestHandler):
    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        logger.info("%s - %s", self.address_string(), format % args)


def run_dev_server() -> None:
    """Start local multi-threaded WSGI development server using Python stdlib."""
    server = make_server(
        Settings.HOST,
        Settings.PORT,
        app,
        server_class=ThreadedWSGIServer,
        handler_class=QuietRequestHandler,
    )
    logger.info("MarketMind backend running at http://%s:%s", Settings.HOST, Settings.PORT)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Shutting down MarketMind backend server.")
        server.shutdown()


if __name__ == "__main__":
    run_dev_server()
