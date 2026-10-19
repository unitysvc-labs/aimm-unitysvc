"""Fixtures for all tests: no UnitySVC settings from the environment, no network."""

from pathlib import Path
from typing import Any, Iterator

import pytest
from ai_marketplace_monitor import ai, evaluations, listing, seller, utils
from diskcache import Cache  # type: ignore

KEY = "svcpass_" + "a1" * 26


class FakeResponse:
    """What requests returns: a status, and a JSON body (or text)."""

    def __init__(self, status_code: int = 200, body: Any = None, headers: Any = None) -> None:
        self.status_code = status_code
        self.ok = 200 <= status_code < 300
        self._body = body
        self.text = "" if body is None else str(body)
        self.headers = headers or {}

    def json(self) -> Any:
        if self._body is None:
            raise ValueError("no body")
        return self._body


@pytest.fixture(autouse=True)
def environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests set UNITYSVC_API_KEY and UNITYSVC_API_BASE_URL themselves."""
    monkeypatch.delenv("UNITYSVC_API_KEY", raising=False)
    monkeypatch.delenv("UNITYSVC_API_BASE_URL", raising=False)


@pytest.fixture(autouse=True)
def aimm_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Cache]:
    """aimm caches AI answers: in a cache of the test's own."""
    local = Cache(str(tmp_path / "aimm-cache"))
    for module in (utils, listing, seller, evaluations, ai):
        monkeypatch.setattr(module, "cache", local)
    yield local
    local.close()


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """A request a test did not fake fails."""
    import requests  # type: ignore

    def refuse(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("tests must not use the network")

    monkeypatch.setattr(requests.Session, "request", refuse)
    monkeypatch.setattr(requests, "post", refuse)
    monkeypatch.setattr(requests, "get", refuse)
