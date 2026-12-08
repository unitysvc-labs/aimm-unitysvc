"""UnitySVC sections in aimm's config: the shared [unitysvc] table."""

from __future__ import annotations

import sys
from typing import Any, List

import pytest
from aimm_core.config import Config, section_owners

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

from aimm_unitysvc import UnitySVCBackend, UnitySVCEmailConfig, UnitySVCNotificationConfig
from aimm_unitysvc.gateway import check_shared
from tests.conftest import KEY

OTHER_KEY = "svcpass_" + "b2" * 26

SECTIONS = """
[ai.unitysvc]

[notification.unitysvc]

[user]
"""


def load(text: str) -> Config:
    """A config of these sections (no marketplace or item needed)."""
    return Config.from_dict(tomllib.loads(text), partial=True)


def test_every_unitysvc_class_owns_the_table() -> None:
    assert section_owners()["unitysvc"] == [
        UnitySVCBackend,
        UnitySVCNotificationConfig,
        UnitySVCEmailConfig,
    ]


def test_the_shared_key_is_every_sections_key() -> None:
    config = load(f'[unitysvc]\napi_key = "{KEY}"\n' + SECTIONS)
    # other installed plugins may own tables too, so look at this one only
    assert config.owned["unitysvc"] == {"api_key": KEY}
    assert config.ai["unitysvc"].api_key == KEY
    assert config.notification["unitysvc"].api_key == KEY  # type: ignore[attr-defined]
    assert [c.name for c in config.user.channels()] == ["unitysvc"]


def test_a_sections_own_key_wins() -> None:
    config = load(
        f'[unitysvc]\napi_key = "{KEY}"\n'
        f'[ai.mine]\nprovider = "unitysvc"\napi_key = "{OTHER_KEY}"\n'
        f'[notification.own]\ntype = "unitysvc"\napi_key = "{OTHER_KEY}"\n'
    )
    assert config.ai["mine"].api_key == OTHER_KEY
    assert config.notification["own"].api_key == OTHER_KEY  # type: ignore[attr-defined]


def test_the_shared_key_may_be_a_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MY_UNITYSVC_KEY", KEY)
    config = load('[unitysvc]\napi_key = "${MY_UNITYSVC_KEY}"\n' + SECTIONS)
    assert config.ai["unitysvc"].api_key == KEY
    # never written expanded
    assert config.owned["unitysvc"]["api_key"] == "${MY_UNITYSVC_KEY}"


def test_without_the_table_the_key_is_unitysvc_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNITYSVC_API_KEY", KEY)
    config = load(SECTIONS)
    assert "unitysvc" not in config.owned
    assert config.ai["unitysvc"].api_key == KEY
    assert config.notification["unitysvc"].api_key == KEY  # type: ignore[attr-defined]
    # a table without a key leaves the key to the environment too
    config = load('[unitysvc]\nbase_url = "https://staging.example"\n' + SECTIONS)
    assert config.ai["unitysvc"].api_key == KEY


def test_the_shared_gateway(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNITYSVC_API_KEY", KEY)
    config = load(
        '[unitysvc]\nbase_url = "https://staging.example/"\n'
        + SECTIONS
        + '[ai.own]\nprovider = "unitysvc"\nbase_url = "https://llm.example/v1"\n'
    )
    backend = UnitySVCBackend(config.ai["unitysvc"])
    assert backend.url == "https://staging.example/ai/chat/completions"
    assert UnitySVCBackend(config.ai["own"]).url == "https://llm.example/v1/chat/completions"
    channel = config.notification["unitysvc"]
    assert isinstance(channel, UnitySVCNotificationConfig)
    assert channel.url == "https://staging.example/notify"


@pytest.mark.parametrize(
    ("table", "error"),
    [
        ('api_key = "k"\nmodel = "fast"\n', r"\[unitysvc\] has no option model"),
        ("api_key = 1\n", r"\[unitysvc\] api_key must be a non-empty string"),
        ('base_url = "ftp://x"\n', r"base_url must start with https:// or http://"),
    ],
)
def test_a_wrong_table_is_an_error(table: str, error: str) -> None:
    with pytest.raises(ValueError, match=error):
        load("[unitysvc]\n" + table + SECTIONS)


def test_the_table_is_checked_once(monkeypatch: pytest.MonkeyPatch) -> None:
    from aimm_unitysvc import gateway

    checked: List[Any] = []
    monkeypatch.setattr(gateway, "check_shared", checked.append)
    load(f'[unitysvc]\napi_key = "{KEY}"\n' + SECTIONS)
    assert checked == [{"api_key": KEY}]
    with pytest.raises(ValueError, match="must be a table"):
        check_shared("k")
