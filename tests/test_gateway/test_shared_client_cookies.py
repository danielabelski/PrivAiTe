from __future__ import annotations

import http.server
import threading

import pytest

from privaite.gateway.relay import create_gateway_client, send_upstream


@pytest.mark.asyncio
async def test_provider_cookies_do_not_reach_another_caller():
    seen: list[str | None] = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            seen.append(self.headers.get("cookie"))
            self.rfile.read(int(self.headers.get("content-length", 0)))
            self.send_response(200)
            self.send_header("set-cookie", "provider=first; Path=/")
            self.send_header("content-length", "2")
            self.end_headers()
            self.wfile.write(b"{}")

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/v1/messages"
    try:
        async with create_gateway_client() as client:
            for headers in ([], [], [("cookie", "own=1")]):
                response = await send_upstream(client, url, "", headers, b"{}")
                await response.aread()
                await response.aclose()
                assert response.headers["set-cookie"] == "provider=first; Path=/"
    finally:
        server.shutdown()
        server.server_close()

    assert seen == [None, None, "own=1"]
