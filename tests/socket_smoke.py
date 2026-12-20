"""Run http_smoke.py against Uvicorn without opening a listening port."""
import asyncio
import http.client
import os
from pathlib import Path
import runpy
import socket
import sys
import tempfile
from unittest.mock import patch

import uvicorn
from uvicorn.server import ServerState

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.main import app


async def run():
    config = uvicorn.Config(app, http="h11", access_log=False, log_level="error")
    config.load()
    state = ServerState()
    loop = asyncio.get_running_loop()

    def protocol():
        return config.http_protocol_class(config=config, server_state=state, app_state={})

    def connect(connection):
        assert (connection.host, connection.port) == ("127.0.0.1", 8765)
        connection.sock, server = socket.socketpair()
        connection.sock.settimeout(5)
        task = loop.connect_accepted_socket(protocol, server)
        asyncio.run_coroutine_threadsafe(task, loop).result(timeout=5)

    with tempfile.TemporaryDirectory() as directory:
        env = {"TRAUMALINK_DB": str(Path(directory) / "exercise.sqlite3"), "NO_PROXY": "*"}
        with patch.dict(os.environ, env), patch.object(http.client.HTTPConnection, "connect", connect):
            async with app.router.lifespan_context(app):
                await asyncio.to_thread(runpy.run_path, str(ROOT / "tests/http_smoke.py"), run_name="__main__")


if __name__ == "__main__":
    asyncio.run(run())
