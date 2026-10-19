"""UnitySVC through aimm's engine: AI and notifications of two tenants, on a fake gateway.

The base config shares one ``[unitysvc]`` gateway and key, ``[ai.unitysvc]`` and
``[notification.unitysvc]``; each tenant's own file has its items and its ``[user]``.
"""

from __future__ import annotations

from typing import Any, Dict, Iterator
from urllib.parse import urlsplit

import pytest
import requests  # type: ignore
from ai_marketplace_monitor.engine import Engine, EngineOptions, MemorySource
from ai_marketplace_monitor.evaluations import NOTIFIED, REJECTED, iter_evaluations
from ai_marketplace_monitor.seller import Seller
from ai_marketplace_monitor.testing import (
    DemoMarketplace,
    MemoryStore,
    demo_listing,
    install_demo_providers,
)

from aimm_unitysvc import UnitySVCBackend
from aimm_unitysvc.testing import FakeGateway

KEY = "svcpass_" + "a" * 40
OTHER = "svcpass_" + "b" * 40
FAST: Dict[str, Any] = {
    "poll_interval": 0,
    "notify_settle": 0.005,
    "retry_delay": 0.005,
    "idle_wait": 0.02,
}


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Requests may reach the fake gateway on 127.0.0.1, and nothing else."""
    request, post = requests.Session.request, requests.post

    def local(url: str) -> None:
        if urlsplit(url).hostname != "127.0.0.1":
            raise AssertionError(f"tests must not use the network: {url}")

    def session_request(self: Any, method: str, url: str, *args: Any, **kwargs: Any) -> Any:
        local(url)
        return request(self, method, url, *args, **kwargs)

    def local_post(url: str, *args: Any, **kwargs: Any) -> Any:
        local(url)
        return post(url, *args, **kwargs)

    monkeypatch.setattr(requests.Session, "request", session_request)
    monkeypatch.setattr(requests, "post", local_post)


@pytest.fixture
def gateway(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeGateway]:
    install_demo_providers(monkeypatch)
    # rates the Trek 5, anything else 2
    with FakeGateway(
        lambda prompt: "Rating 5: Yes." if "Trek" in prompt else "Rating 2: No."
    ) as g:
        yield g


def base(gateway: FakeGateway) -> Dict[str, Any]:
    return {
        "monitor": {"tenant_sections": ["item", "marketplace", "notification", "user"]},
        "unitysvc": {"base_url": gateway.url, "api_key": KEY},
        "marketplace": {"demo": {"search_city": "houston"}},
        "ai": {"unitysvc": {"model": "fast"}},
        "notification": {"unitysvc": {}},
    }


def tenant(**sections: Any) -> Dict[str, Any]:
    """A tenant's file: an item, its user (notified through UnitySVC), and other sections."""
    return {
        "item": {"bike": {"search_phrases": "bike"}},
        "user": {"notify_with": ["unitysvc"]},
        **sections,
    }


def stock(engine: Engine) -> None:
    for marketplace in engine.instances(DemoMarketplace):
        found = [demo_listing("1", "Trek road bike"), demo_listing("2", "Rusty bike")]
        marketplace.results = {"bike": found}
        for listing in found:
            marketplace.details[listing.id] = demo_listing(
                listing.id, listing.title, description="Good.", seller_id=f"s{listing.id}"
            )
            marketplace.sellers[f"s{listing.id}"] = Seller(id=f"s{listing.id}", name="Pat")


async def test_each_tenant_is_rated_and_notified_through_unitysvc(gateway: FakeGateway) -> None:
    source = MemorySource(base(gateway))
    source.set("alice", tenant())
    source.set("bob", tenant())
    engine = Engine(source, EngineOptions(**FAST), store=MemoryStore())
    engine.open()
    assert engine.errors == {}
    stock(engine)
    await engine.start()
    await engine.drain()

    # the tenants share the base's [ai.unitysvc]: one instance
    assert len(engine.instances(UnitySVCBackend)) == 1
    requests_made = gateway.ai_requests(KEY)
    # each tenant rates its own listings (its answers are its own)
    assert len(requests_made) == 4
    assert {r.body["model"] for r in requests_made} == {"fast"}
    for user in ("alice", "bob"):
        records = {r.id: r.stage for r in iter_evaluations(engine.tenants[user].store)}
        assert records == {"1": NOTIFIED, "2": REJECTED}
    messages = gateway.notifications(KEY, service="notify")
    assert len(messages) == 2
    for message in messages:
        assert message["title"] == "Found 1 new bike from demo"
        assert "Trek road bike" in message["body"]
        assert message["links"][0]["url"] == "https://demo.example/item/1"
    await engine.stop()


async def test_a_tenant_file_cannot_set_the_key_or_an_ai_section(gateway: FakeGateway) -> None:
    source = MemorySource(base(gateway))
    source.set("keyed", tenant(notification={"unitysvc": {"api_key": OTHER}}))
    source.set("ai", tenant(ai={"mine": {"provider": "unitysvc"}}))
    source.set("shared", tenant(unitysvc={"api_key": OTHER}))
    engine = Engine(source, EngineOptions(**FAST), store=MemoryStore())
    engine.open()
    assert engine.tenants == {}
    assert "a secret" in engine.errors["keyed"][1]
    assert "[ai.mine]" in engine.errors["ai"][1]
    assert "[unitysvc]" in engine.errors["shared"][1]
    engine.close()
