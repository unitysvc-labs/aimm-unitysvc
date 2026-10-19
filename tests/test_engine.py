"""UnitySVC through aimm's engine: AI and notifications of two tenants, on a fake gateway.

The base config shares one ``[unitysvc]`` gateway, ``[ai.unitysvc]`` and
``[notification.unitysvc]``; each tenant's host values give its own key (``[unitysvc]
api_key``), so that its AI requests and notifications are made for its own account.
"""

from __future__ import annotations

from typing import Any, Dict, Iterator
from urllib.parse import urlsplit

import pytest
import requests  # type: ignore
from ai_marketplace_monitor.engine import Engine, EngineOptions, MemorySource
from ai_marketplace_monitor.evaluations import NOTIFIED, REJECTED, iter_evaluations
from ai_marketplace_monitor.seller import Seller
from ai_marketplace_monitor.store import MemoryStore
from ai_marketplace_monitor.testing import DemoMarketplace, demo_listing, install_demo_providers

from aimm_unitysvc import UnitySVCBackend
from aimm_unitysvc.testing import FakeGateway

ALICE = "svcpass_" + "a" * 40
BOB = "svcpass_" + "b" * 40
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
        "monitor": {"tenant_sections": ["item", "marketplace", "notification"]},
        "unitysvc": {"base_url": gateway.url},
        "marketplace": {"demo": {"search_city": "houston"}},
        "ai": {"unitysvc": {"model": "fast"}},
        "notification": {"unitysvc": {}},
    }


def host(user: str, key: str) -> Dict[str, Any]:
    """What the host sets for a tenant: its user, and the key of the user's account."""
    return {
        "unitysvc": {"api_key": key},
        "user": {user: {"notify_with": ["notification.unitysvc"]}},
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


async def test_each_tenant_rates_and_is_notified_through_its_own_account(
    gateway: FakeGateway,
) -> None:
    source = MemorySource(base(gateway))
    item = {"item": {"bike": {"search_phrases": "bike"}}}
    source.set("alice", item, host("alice", ALICE))
    source.set("bob", item, host("bob", BOB))
    engine = Engine(source, EngineOptions(**FAST), store=MemoryStore())
    engine.open()
    assert engine.errors == {}
    stock(engine)
    await engine.start()
    await engine.drain()

    # each tenant's [ai.unitysvc] has its own key: an instance each
    assert len(engine.instances(UnitySVCBackend)) == 2
    for key, user in ((ALICE, "alice"), (BOB, "bob")):
        requests_made = gateway.ai_requests(key)
        assert len(requests_made) == 2
        assert {r.body["model"] for r in requests_made} == {"fast"}
        records = {r.id: r.stage for r in iter_evaluations(engine.tenants[user].store)}
        assert records == {"1": NOTIFIED, "2": REJECTED}
        [message] = gateway.notifications(key, service="notify")
        assert message["title"] == "Found 1 new bike from demo"
        assert "Trek road bike" in message["body"]
        assert message["links"][0]["url"] == "https://demo.example/item/1"
    await engine.stop()


async def test_a_tenant_file_cannot_set_the_key_or_an_ai_section(gateway: FakeGateway) -> None:
    source = MemorySource(base(gateway))
    item = {"item": {"bike": {"search_phrases": "bike"}}}
    source.set(
        "keyed", {**item, "notification": {"unitysvc": {"api_key": BOB}}}, host("eve", ALICE)
    )
    source.set("ai", {**item, "ai": {"mine": {"provider": "unitysvc"}}}, host("eve", ALICE))
    source.set("shared", {**item, "unitysvc": {"api_key": BOB}}, host("eve", ALICE))
    engine = Engine(source, EngineOptions(**FAST), store=MemoryStore())
    engine.open()
    assert engine.tenants == {}
    assert "a secret" in engine.errors["keyed"][1]
    assert "[ai.mine]" in engine.errors["ai"][1]
    assert "[unitysvc]" in engine.errors["shared"][1]
    engine.close()


def test_a_shared_email_section_sends_with_each_tenants_key(gateway: FakeGateway) -> None:
    config = base(gateway)
    config["email"] = {"unitysvc": {"smtp_username": "smtp-to-mailbox"}}
    source = MemorySource(config)
    item = {"item": {"bike": {"search_phrases": "bike"}}}
    source.set("alice", item, host("alice", ALICE))
    source.set("bob", item, host("bob", BOB))
    engine = Engine(source, EngineOptions(**FAST), store=MemoryStore())
    engine.open()
    assert engine.errors == {}
    for user, key in (("alice", ALICE), ("bob", BOB)):
        email = engine.tenants[user].config.email["unitysvc"]
        assert (email.smtp_server, email.smtp_password) == ("smtp.svcpass.com", key)
    engine.close()
