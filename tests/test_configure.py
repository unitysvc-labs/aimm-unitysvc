"""The configure chat's UnitySVC tools and playbooks (requests faked)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Mapping

import pytest
import requests  # type: ignore
from aimm_configure import ConfigTools, guide
from aimm_core.ai import supported_ai_backends
from aimm_core.channels import supported_channels

from aimm_unitysvc import UnitySVCBackend, UnitySVCNotificationConfig
from aimm_unitysvc import configure as tools
from tests.conftest import KEY, FakeResponse

MODELS = {
    "object": "list",
    "data": [
        {
            "id": "balanced",
            "description": "Current-generation capability for general work. UnitySVC picks.",
            "context_length": 262144,
            "architecture": {"input_modalities": ["text", "image"]},
        },
        {
            "id": "fast",
            "description": "`Fast`, low-cost chat. More text.",
            "architecture": {"input_modalities": ["text"]},
        },
        {"id": "qwen3.5-9b", "description": "x" * 300},
        {"object": "model"},  # no id: skipped
    ],
}

SERVICES = [
    {"name": "notify", "display_name": "Notify", "service_type": "notification"},
    {"name": "labs/msg-to-discord", "display_name": "Discord", "service_type": "notification"},
    {"name": "labs/some-llm", "display_name": "An LLM", "service_type": "llm"},
]


class Requests:
    """``requests.get``: records each request, answers by URL."""

    def __init__(self, answers: Mapping[str, Any]) -> None:
        self.answers = dict(answers)
        self.calls: List[Dict[str, Any]] = []

    def __call__(self, url: str, **kwargs: Any) -> Any:
        self.calls.append({"url": url, **kwargs})
        for prefix, answer in self.answers.items():
            if url.startswith(prefix):
                answer = answer(url, kwargs) if callable(answer) else answer
                if isinstance(answer, Exception):
                    raise answer
                return answer
        raise AssertionError(f"unexpected request to {url}")

    def keys(self) -> List[str | None]:
        return [c["headers"].get("Authorization") for c in self.calls]


def patch(monkeypatch: pytest.MonkeyPatch, by_url: Mapping[str, Any]) -> Requests:
    get = Requests(by_url)
    monkeypatch.setattr(requests, "get", get)
    return get


GATEWAY = "https://api.svcpass.com"
API = "https://api.unitysvc.com/v1"


# ------------------------------------------------------------------------------ the hooks


def test_the_providers_offer_their_tools() -> None:
    assert supported_ai_backends["unitysvc"] is UnitySVCBackend
    assert supported_channels["unitysvc"] is UnitySVCNotificationConfig
    ai = {t["name"]: t for t in UnitySVCBackend.configure_tools("unitysvc")}
    channel = {t["name"]: t for t in UnitySVCNotificationConfig.configure_tools("unitysvc")}
    assert sorted(ai) == ["check_key", "list_models"]
    assert sorted(channel) == ["check_channel_key", "find_service"]
    # both kinds are tools of "unitysvc": a name used twice would hide one of them
    assert not set(ai) & set(channel)
    for tool in [*ai.values(), *channel.values()]:
        assert tool["help"] and callable(tool["run"]) and not tool.get("confirm")
        assert all(isinstance(h, str) and h for h in tool["args"].values())


def test_the_playbooks() -> None:
    ai = UnitySVCBackend.playbook("ai")
    assert "unitysvc.list_models" in ai and "unitysvc.check_key" in ai
    assert "UNITYSVC_API_KEY" in ai and "balanced" in ai
    channel = UnitySVCNotificationConfig.playbook("notification")
    assert "unitysvc.find_service" in channel and "unitysvc.check_channel_key" in channel
    assert "notify" in channel and "e/<CODE>" in channel
    assert UnitySVCBackend.playbook("notification") == ""
    assert UnitySVCNotificationConfig.playbook("ai") == ""


# ------------------------------------------------------------------------------ list_models


def test_list_models(monkeypatch: pytest.MonkeyPatch) -> None:
    get = patch(monkeypatch, {f"{GATEWAY}/p/llm/models": FakeResponse(body=MODELS)})
    result = tools.list_models({})
    assert result["models"] == [
        {
            "model": "balanced",
            "about": "Current-generation capability for general work",
            "images": True,
            "context_length": 262144,
        },
        {"model": "fast", "about": "Fast, low-cost chat", "images": False},
        {"model": "qwen3.5-9b", "about": "x" * 157 + "..."},
    ]
    assert "tier" in result["note"]
    # the list needs no key: without one, the request has none
    assert get.keys() == [None]


def test_list_models_matches_a_name_and_sends_the_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNITYSVC_API_KEY", KEY)
    get = patch(monkeypatch, {f"{GATEWAY}/p/llm/models": FakeResponse(body=MODELS)})
    result = tools.list_models({}, match="QWEN")
    assert [m["model"] for m in result["models"]] == ["qwen3.5-9b"]
    assert get.keys() == [f"Bearer {KEY}"]


def test_list_models_of_another_gateway(monkeypatch: pytest.MonkeyPatch) -> None:
    patch(monkeypatch, {"https://staging.example/p/llm/models": FakeResponse(body=MODELS)})
    assert tools.list_models({"base_url": "https://staging.example/p/llm/"})["models"]
    monkeypatch.setenv("UNITYSVC_API_BASE_URL", "https://staging.example/")
    assert tools.list_models({})["models"]


def test_list_models_fails_clearly(monkeypatch: pytest.MonkeyPatch) -> None:
    patch(monkeypatch, {f"{GATEWAY}/p/llm/models": FakeResponse(503, {"error": "down"})})
    with pytest.raises(RuntimeError, match="returned 503: down"):
        tools.list_models({})
    patch(monkeypatch, {f"{GATEWAY}/p/llm/models": FakeResponse(body={"oops": 1})})
    with pytest.raises(RuntimeError, match="no list of models"):
        tools.list_models({})
    patch(monkeypatch, {f"{GATEWAY}": requests.ConnectionError("refused")})
    with pytest.raises(RuntimeError, match="Cannot reach UnitySVC"):
        tools.list_models({})


# ------------------------------------------------------------------------------ check_key


def test_control_plane_goes_with_the_gateway(monkeypatch: pytest.MonkeyPatch) -> None:
    assert tools.control_plane("https://api.svcpass.com/p/llm") == API
    assert (
        tools.control_plane("https://api.staging.svcpass.com")
        == "https://api.staging.unitysvc.com/v1"
    )
    assert tools.control_plane("http://127.0.0.1:9000") == API
    monkeypatch.setenv("UNITYSVC_API_URL", "http://localhost:8000/v1/customer/")
    assert tools.control_plane("http://127.0.0.1:9000") == "http://localhost:8000/v1/customer"


def test_check_key_of_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNITYSVC_API_KEY", KEY)
    get = patch(monkeypatch, {f"{API}/enrollments/": FakeResponse(body={"data": [], "count": 0})})
    assert tools.check_key({}) == {"valid": True, "key": "UNITYSVC_API_KEY"}
    assert get.keys() == [f"Bearer {KEY}"]
    # a read: nothing is sent
    assert get.calls[0]["params"] == {"limit": 1, "shared": "false"}


def test_check_key_of_the_section_or_key_env(monkeypatch: pytest.MonkeyPatch) -> None:
    other = "svcpass_" + "b2" * 26
    monkeypatch.setenv("MY_KEY", other)
    get = patch(monkeypatch, {f"{API}/enrollments/": FakeResponse(body={"data": []})})
    assert tools.check_key({"api_key": f" {KEY} "})["key"] == "the section's api_key"
    assert tools.check_key({}, key_env="MY_KEY")["key"] == "MY_KEY"
    assert tools.check_key({}, key_env="${MY_KEY}")["key"] == "MY_KEY"
    assert get.keys() == [f"Bearer {KEY}", f"Bearer {other}", f"Bearer {other}"]


def test_check_key_without_a_key(monkeypatch: pytest.MonkeyPatch) -> None:
    patch(monkeypatch, {})
    with pytest.raises(ValueError, match="No UnitySVC API key"):
        tools.check_key({})
    with pytest.raises(ValueError, match="MY_KEY is not set"):
        tools.check_key({}, key_env="MY_KEY")


def test_check_key_sends_only_a_unitysvc_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """key_env cannot send another secret of the environment to UnitySVC."""
    monkeypatch.setenv("OTHER_SECRET", "sk-very-secret")
    get = patch(monkeypatch, {})
    with pytest.raises(ValueError, match="not a UnitySVC key") as e:
        tools.check_key({}, key_env="OTHER_SECRET")
    assert "sk-very-secret" not in str(e.value)
    assert get.calls == []


def test_a_refused_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNITYSVC_API_KEY", KEY)
    patch(
        monkeypatch,
        {
            f"{API}/enrollments/": FakeResponse(
                401, {"detail": f"Invalid or expired API key {KEY}"}
            )
        },
    )
    with pytest.raises(RuntimeError, match="refused the key in UNITYSVC_API_KEY") as e:
        tools.check_key({})
    assert KEY not in str(e.value)


def test_check_channel_key_uses_the_channel_gateway(monkeypatch: pytest.MonkeyPatch) -> None:
    staging = "https://api.staging.unitysvc.com/v1"
    get = patch(monkeypatch, {f"{staging}/enrollments/": FakeResponse(body={"data": []})})
    result = tools.check_channel_key(
        {"api_key": KEY, "base_url": "https://api.staging.svcpass.com"}
    )
    assert result == {"valid": True, "key": "the section's api_key"}
    assert len(get.calls) == 1


# ------------------------------------------------------------------------------ find_service


def enrollments(url: str, kwargs: Mapping[str, Any]) -> FakeResponse:
    data: List[Dict[str, Any]]
    if kwargs["params"]["shared"] == "false":
        data = [
            {
                "code": "AB3D9K",
                "status": "active",
                "service": {"name": "labs/msg-to-discord", "service_type": "notification"},
                "parameters": {"webhook": "https://discord.example/secret"},
            },
            {"code": "LLM123", "status": "active", "service": {"service_type": "llm"}},
        ]
    else:
        data = [{"code": "AB3D9K", "status": "active", "service": None}]
    return FakeResponse(body={"data": data, "count": len(data)})


def test_find_service(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNITYSVC_API_KEY", KEY)
    get = patch(
        monkeypatch,
        {
            f"{API}/groups/notification-from-msg/services": FakeResponse(
                body={"data": SERVICES, "has_more": False}
            ),
            f"{API}/enrollments/": enrollments,
        },
    )
    result = tools.find_service({}, search=" discord ")
    assert result["services"] == [
        {"service": "notify", "name": "Notify"},
        {"service": "labs/msg-to-discord", "name": "Discord"},
    ]
    # the parameters of an enrollment (a webhook) are not returned
    assert result["enrollments"] == [
        {
            "service": "e/AB3D9K",
            "enrolls": "labs/msg-to-discord",
            "status": "active",
            "shared": False,
        }
    ]
    assert "labs/msg-to-discord" in result["note"]
    # the catalog is public: no key
    assert get.calls[0]["params"] == {"limit": 100, "search": "discord"}
    assert get.keys() == [None, f"Bearer {KEY}", f"Bearer {KEY}"]


def test_find_service_reads_every_page(monkeypatch: pytest.MonkeyPatch) -> None:
    def pages(url: str, kwargs: Mapping[str, Any]) -> FakeResponse:
        if kwargs["params"].get("cursor") == "2":
            return FakeResponse(body={"data": SERVICES[1:], "has_more": False})
        return FakeResponse(body={"data": SERVICES[:1], "has_more": True, "next_cursor": "2"})

    patch(monkeypatch, {f"{API}/groups/": pages})
    result = tools.find_service({})
    assert [s["service"] for s in result["services"]] == ["notify", "labs/msg-to-discord"]
    assert result["enrollments"].startswith("unknown: no UnitySVC key")


def test_find_service_without_enrollments(monkeypatch: pytest.MonkeyPatch) -> None:
    patch(
        monkeypatch,
        {
            f"{API}/groups/": FakeResponse(body={"data": SERVICES}),
            f"{API}/enrollments/": FakeResponse(401, {"detail": "Invalid or expired API key"}),
        },
    )
    result = tools.find_service({"api_key": KEY})
    assert len(result["services"]) == 2
    assert result["enrollments"].startswith("unknown: UnitySVC")
    assert KEY not in result["enrollments"]


# ------------------------------------------------------------------------------ in the chat


@pytest.fixture
def config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A config file of a user, in a home of the test's own."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("AIMM_HOME", str(tmp_path / "aimm"))
    path = tmp_path / "config.toml"
    path.write_text(
        '[ai.unitysvc]\nmodel = "balanced"\n\n'
        '[notification.discord]\ntype = "unitysvc"\napi_key = "${MY_KEY}"\n',
        "utf-8",
    )
    return path


async def test_the_chat_runs_the_tools(config: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNITYSVC_API_KEY", KEY)
    monkeypatch.setenv("MY_KEY", "svcpass_" + "c3" * 26)
    get = patch(
        monkeypatch,
        {
            f"{GATEWAY}/p/llm/models": FakeResponse(body=MODELS),
            f"{API}/enrollments/": FakeResponse(body={"data": []}),
            f"{API}/groups/": FakeResponse(body={"data": SERVICES}),
        },
    )
    chat = ConfigTools(config)
    names = [n for n in chat.plugin_tools if n.startswith("unitysvc.")]
    assert sorted(names) == [
        "unitysvc.check_channel_key",
        "unitysvc.check_email",
        "unitysvc.check_key",
        "unitysvc.find_service",
        "unitysvc.list_models",
        "unitysvc.send_test_email",
    ]

    result = await chat.call("unitysvc.list_models", {"match": "bal"})
    assert result["tool"] == "unitysvc.list_models"
    assert [m["model"] for m in result["models"]] == ["balanced"]

    assert await chat.call("unitysvc.check_key", {}) == {
        "tool": "unitysvc.check_key",
        "valid": True,
        "key": "UNITYSVC_API_KEY",
    }
    # the channel's own key: its ${MY_KEY} is read from the environment
    result = await chat.call("unitysvc.check_channel_key", {"section": "notification.discord"})
    assert result["key"] == "the section's api_key"
    assert get.keys()[-1] == f"Bearer {'svcpass_' + 'c3' * 26}"

    result = await chat.call("unitysvc.find_service", {"search": "discord"})
    assert result["enrollments"] == []
    assert {"service": "labs/msg-to-discord", "name": "Discord"} in result["services"]

    # the playbooks of the chat have the providers' additions
    assert "unitysvc.list_models" in guide.playbook("ai", {})
    assert "unitysvc.find_service" in guide.playbook("notification", {})


async def test_the_chat_returns_an_error(config: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    patch(monkeypatch, {})
    result = await ConfigTools(config).call("unitysvc.check_key", {})
    assert "No UnitySVC API key" in result["error"]
