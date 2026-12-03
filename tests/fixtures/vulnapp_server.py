"""Spawn the deliberately vulnerable lab app on an ephemeral port."""

from __future__ import annotations

import contextlib
import os
import tempfile
import threading
from typing import Iterator

from lab.vulnapp.app import create_server


@contextlib.contextmanager
def running_app() -> Iterator[str]:
    workdir = tempfile.TemporaryDirectory(prefix="ownrange-test-")
    database = os.path.join(workdir.name, "vulnapp.sqlite3")
    server = create_server("127.0.0.1", 0, database)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address[:2]
    try:
        yield "http://%s:%d" % (host, port)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)
        workdir.cleanup()
