"""A fake UnitySVC gateway, for testing aimm-unitysvc and the deployments that use it.

``FakeGateway`` is a small HTTP server on 127.0.0.1 that answers what the UnitySVC providers
send: AI requests (``/ai`` or ``/p/llm``) and notification services
(``/notify``, or any other service path). It records every request, with the key it carried,
so that a test can tell whose account each request was made for::

    with FakeGateway() as gateway:
        config = {"unitysvc": {"base_url": gateway.url, "api_key": KEY}, ...}
        ...
        assert gateway.notifications(KEY)[0]["title"] == "Found 2 new ipads from ebay"

The AI answers with ``answer(prompt)``, by default a rating of 5.
"""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Dict, List

__all__ = ["FakeGateway", "GatewayRequest"]

# the user's own AI, and the llm platform service
AI_PATHS = ("/ai/chat/completions", "/p/llm/chat/completions")


@dataclass
class GatewayRequest:
    """A request the gateway received."""

    path: str
    # the key of the Authorization header ("Bearer <key>"), '' without one
    api_key: str
    body: Dict[str, Any] = field(default_factory=dict)


class FakeGateway:
    """See the module's documentation."""

    def __init__(self: "FakeGateway", answer: Callable[[str], str] | None = None) -> None:
        self.answer = answer or (lambda prompt: "Rating 5: Great match.")
        self.requests: List[GatewayRequest] = []
        # keys the gateway refuses (HTTP 401)
        self.refused: set = set()
        self._lock = threading.Lock()
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    # --- running ------------------------------------------------------------------------------

    @property
    def url(self: "FakeGateway") -> str:
        """The gateway's base URL, for ``[unitysvc] base_url``."""
        assert self._server is not None, "the gateway is not started"
        host, port = self._server.server_address[:2]
        return f"http://{host!s}:{port}"

    def start(self: "FakeGateway") -> "FakeGateway":
        gateway = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self: "Handler") -> None:
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length) if length else b""
                try:
                    body = json.loads(raw or b"{}")
                except ValueError:
                    body = {"raw": raw.decode("utf-8", "replace")}
                auth = self.headers.get("Authorization") or ""
                key = auth.removeprefix("Bearer ").strip()
                status, answer = gateway.handle(GatewayRequest(self.path, key, body))
                data = json.dumps(answer).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self: "Handler", format: str, *args: Any) -> None:  # noqa: A002
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def stop(self: "FakeGateway") -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None

    def __enter__(self: "FakeGateway") -> "FakeGateway":
        """Start the gateway."""
        return self.start()

    def __exit__(self: "FakeGateway", *args: Any) -> None:
        """Stop the gateway."""
        self.stop()

    # --- answering ----------------------------------------------------------------------------

    def handle(self: "FakeGateway", request: GatewayRequest) -> tuple:
        """The status and JSON answer to a request."""
        with self._lock:
            self.requests.append(request)
        if not request.api_key or request.api_key in self.refused:
            return 401, {"error": "Invalid API key"}
        if request.path in AI_PATHS:
            messages = request.body.get("messages") or [{}]
            content = messages[-1].get("content", "")
            if isinstance(content, list):
                content = " ".join(str(c.get("text", "")) for c in content)
            text = self.answer(str(content))
            return 200, {
                "choices": [{"message": {"role": "assistant", "content": text}}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 10},
            }
        return 200, {"status": "sent"}

    # --- what it received ---------------------------------------------------------------------

    def ai_requests(self: "FakeGateway", api_key: str | None = None) -> List[GatewayRequest]:
        """The AI requests, all or those made with one key."""
        return [
            r
            for r in list(self.requests)
            if r.path in AI_PATHS and (api_key is None or r.api_key == api_key)
        ]

    def notifications(
        self: "FakeGateway", api_key: str | None = None, service: str | None = None
    ) -> List[Dict[str, Any]]:
        """The bodies of the notifications, all or those of one key (and service path)."""
        return [
            r.body
            for r in list(self.requests)
            if r.path not in AI_PATHS
            and (api_key is None or r.api_key == api_key)
            and (service is None or r.path.strip("/") == service)
        ]
