"""UnitySVC AI: [ai.*] sections, and requests to the llm platform service (faked)."""

from __future__ import annotations

import base64
from typing import Any, Dict, List

import pytest
from aimm_core import ai as core_ai
from aimm_core.ai import (
    EVALUATE_SYSTEM,
    SUMMARY_SYSTEM,
    SUMMARY_TIMEOUT,
    ListingImage,
    ai_backend_class,
    ai_section,
    retry_after,
    supported_ai_backends,
)
from aimm_core.listing import Listing
from aimm_core.marketplaces.base import ItemConfig, MarketplaceConfig
from aimm_core.plugins import registry

from aimm_unitysvc import ai as unitysvc_ai
from aimm_unitysvc.ai import UnitySVCAIConfig, UnitySVCBackend
from aimm_unitysvc.gateway import GatewayError
from tests.conftest import KEY, FakeResponse


def answer(text: str = "Rating 4: Good match.", **usage: int) -> FakeResponse:
    body: Dict[str, Any] = {"choices": [{"message": {"role": "assistant", "content": text}}]}
    if usage:
        body["usage"] = usage
    return FakeResponse(200, body)


class FakeSession:
    """requests.Session, answering from a list and recording each post."""

    def __init__(self) -> None:
        self.headers: Dict[str, str] = {}
        self.posts: List[Dict[str, Any]] = []
        self.responses: List[FakeResponse] = []

    def post(self, url: str, **kwargs: Any) -> FakeResponse:
        self.posts.append({"url": url, "headers": dict(self.headers), **kwargs})
        return self.responses.pop(0) if self.responses else answer()


@pytest.fixture
def sessions(monkeypatch: pytest.MonkeyPatch) -> List[FakeSession]:
    """The sessions the backend opens."""
    opened: List[FakeSession] = []

    def session() -> FakeSession:
        opened.append(FakeSession())
        return opened[-1]

    monkeypatch.setattr(unitysvc_ai.requests, "Session", session)
    return opened


def backend(**kwargs: Any) -> UnitySVCBackend:
    return UnitySVCBackend(UnitySVCAIConfig(name="unitysvc", **{"api_key": KEY, **kwargs}))


# ------------------------------------------------------------------------------ sections


def test_the_plugin_is_registered() -> None:
    assert supported_ai_backends["unitysvc"] is UnitySVCBackend


def test_section_name_selects_unitysvc(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNITYSVC_API_KEY", KEY)
    config = ai_section("unitysvc", {})
    assert isinstance(config, UnitySVCAIConfig)
    assert (config.provider, config.api_key) == ("unitysvc", KEY)
    assert ai_backend_class(config) is UnitySVCBackend


def test_provider_key_selects_unitysvc() -> None:
    config = ai_section("mymodel", {"provider": "UnitySVC", "api_key": "svcpass_own"})
    assert isinstance(config, UnitySVCAIConfig) and config.api_key == "svcpass_own"
    assert registry("ai").resolve("mymodel", {"provider": "unitysvc"}) == "unitysvc"


def test_a_sections_own_key_wins(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNITYSVC_API_KEY", KEY)
    assert ai_section("unitysvc", {"api_key": "svcpass_own"}).api_key == "svcpass_own"


def test_api_key_is_required() -> None:
    with pytest.raises(ValueError, match=r"requires a string api_key.*UNITYSVC_API_KEY"):
        ai_section("unitysvc", {})
    # unless the section is disabled
    assert ai_section("unitysvc", {"enabled": False}).api_key is None


def test_without_a_model_the_users_own_ai_answers() -> None:
    ai = backend()
    # /ai replaces the model with the one the user chose; balanced is sent as the fallback
    assert ai.model == "balanced"
    assert ai.url == "https://api.svcpass.com/ai/chat/completions"


def test_a_model_is_a_tier_of_the_llm_platform_service() -> None:
    ai = backend(model="fast")
    assert ai.model == "fast"
    assert ai.url == "https://api.svcpass.com/p/llm/chat/completions"


def test_a_gateway_without_a_path_gets_one() -> None:
    gateway = "https://api.staging.example/"
    assert backend(base_url=gateway).url == "https://api.staging.example/ai/chat/completions"
    assert (
        backend(base_url=gateway, model="premium").url
        == "https://api.staging.example/p/llm/chat/completions"
    )


def test_base_url_can_be_overridden(monkeypatch: pytest.MonkeyPatch) -> None:
    assert (
        backend(base_url="https://api.staging.example/p/llm/").url
        == "https://api.staging.example/p/llm/chat/completions"
    )
    monkeypatch.setenv("UNITYSVC_API_BASE_URL", "https://api.staging.svcpass.com/")
    assert backend().url == "https://api.staging.svcpass.com/ai/chat/completions"


def test_hooks() -> None:
    assert UnitySVCBackend.display_name == "UnitySVC"
    assert UnitySVCBackend.starter_config().startswith("[ai.unitysvc]\n")
    assert "capability tier" in UnitySVCBackend.option_help()["model"]


# ------------------------------------------------------------------------------ requests


def test_a_request(sessions: List[FakeSession]) -> None:
    ai = backend()
    ai.connect()
    assert ai.complete("system", "prompt", timeout=30) == "Rating 4: Good match."
    (session,) = sessions
    (post,) = session.posts
    assert post["url"] == "https://api.svcpass.com/ai/chat/completions"
    assert post["headers"]["Authorization"] == f"Bearer {KEY}"
    assert post["json"] == {
        "model": "balanced",
        "messages": [
            {"role": "system", "content": "system"},
            {"role": "user", "content": "prompt"},
        ],
        "stream": False,
    }
    assert post["timeout"] == 30
    # a session is opened once
    ai.connect()
    assert len(sessions) == 1


def test_a_request_with_the_photo(sessions: List[FakeSession]) -> None:
    ai = backend(image_detail="high")
    ai.connect()
    image = ListingImage("image/jpeg", base64.b64encode(b"jpeg").decode())
    ai.complete("system", "prompt", image)
    content = sessions[0].posts[0]["json"]["messages"][1]["content"]
    assert content == [
        {"type": "text", "text": "prompt"},
        {"type": "image_url", "image_url": {"url": image.data_url, "detail": "high"}},
    ]
    assert sessions[0].posts[0]["timeout"] == unitysvc_ai.DEFAULT_TIMEOUT


def test_a_request_with_several_photos(sessions: List[FakeSession]) -> None:
    ai = backend()
    ai.connect()
    first = ListingImage("image/jpeg", base64.b64encode(b"first").decode())
    second = ListingImage("image/jpeg", base64.b64encode(b"second").decode())
    ai.complete("system", "prompt", first, images=[second])
    content = sessions[0].posts[0]["json"]["messages"][1]["content"]
    assert [part["type"] for part in content] == ["text", "image_url", "image_url"]
    assert [part["image_url"]["url"] for part in content[1:]] == [first.data_url, second.data_url]


def test_token_usage_is_reported(sessions: List[FakeSession]) -> None:
    ai = backend()
    ai.connect()
    sessions[0].responses = [answer(prompt_tokens=120, completion_tokens=30)]
    ai.complete("system", "prompt")
    assert ai.last_usage == (120, 30)


@pytest.mark.parametrize(
    ("response", "detail"),
    [
        (FakeResponse(401, {"error": f"token {KEY} rejected"}), "token <redacted> rejected"),
        (FakeResponse(422, {"detail": "model unknown"}), "model unknown"),
        (FakeResponse(502), "returned 502"),
    ],
)
def test_errors_never_show_the_key(
    sessions: List[FakeSession], response: FakeResponse, detail: str
) -> None:
    ai = backend()
    ai.connect()
    sessions[0].responses = [response]
    with pytest.raises(GatewayError) as error:
        ai.complete("system", "prompt")
    assert detail in str(error.value) and KEY not in str(error.value)


def test_a_rate_limited_request_says_how_long_to_wait(sessions: List[FakeSession]) -> None:
    ai = backend()
    ai.connect()
    sessions[0].responses = [FakeResponse(429, {"error": "slow down"}, {"retry-after": "12"})]
    with pytest.raises(GatewayError) as error:
        ai.complete("system", "prompt")
    assert retry_after(error.value) == 12


def test_an_answer_without_choices(sessions: List[FakeSession]) -> None:
    ai = backend()
    ai.connect()
    sessions[0].responses = [FakeResponse(200, {"choices": []})]
    with pytest.raises(RuntimeError, match="returned no answer"):
        ai.complete("system", "prompt")


# ----------------------------------------------------------- through aimm's AI layer


@pytest.fixture
def listing() -> Listing:
    return Listing(
        marketplace="demo",
        name="bike",
        id="1",
        title="Trek road bike",
        image="",
        price="$300",
        post_url="https://demo.example/item/1",
        location="Houston, TX",
        seller="",
        condition="used",
        description="",
    )


def test_evaluate(sessions: List[FakeSession], listing: Listing) -> None:
    ai = backend()
    item = ItemConfig(name="bike", search_phrases=["road bike"])
    market = MarketplaceConfig(name="home")
    res = ai.evaluate(listing, item, market)
    assert (res.score, res.comment, res.name) == (4, "Good match.", "unitysvc")
    messages = sessions[0].posts[0]["json"]["messages"]
    assert messages[0] == {"role": "system", "content": EVALUATE_SYSTEM}
    assert "Trek road bike" in messages[1]["content"]


def test_evaluate_retries_after_a_rate_limit(
    sessions: List[FakeSession], listing: Listing, monkeypatch: pytest.MonkeyPatch
) -> None:
    sleeps: List[float] = []
    monkeypatch.setattr(core_ai.time, "sleep", sleeps.append)
    ai = backend()
    ai.connect()
    sessions[0].responses = [FakeResponse(429, {"error": "slow down"}, {"retry-after": "3"})]
    res = ai.evaluate(
        listing, ItemConfig(name="bike", search_phrases=["bike"]), MarketplaceConfig(name="home")
    )
    assert res.score == 4 and sleeps == [3]
    # a failed request opens a new session
    assert len(sessions) == 2


def test_summarize(sessions: List[FakeSession]) -> None:
    ai = backend()
    ai.connect()
    sessions[0].responses = [answer("  The Trek looks good.  ")]
    assert ai.summarize("Summarize the day") == "The Trek looks good."
    post = sessions[0].posts[0]
    assert post["json"]["messages"][0] == {"role": "system", "content": SUMMARY_SYSTEM}
    assert post["timeout"] == SUMMARY_TIMEOUT
