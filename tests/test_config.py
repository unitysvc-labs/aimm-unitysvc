"""UnitySVC sections in aimm's config: the shared [unitysvc] table, and configs of aimm 0.10."""

from __future__ import annotations

import sys
from typing import Any, Dict, List

import pytest
from ai_marketplace_monitor.config import Config, section_owners
from ai_marketplace_monitor.migrations import migrate_config_dict

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

from aimm_unitysvc import UnitySVCBackend, UnitySVCEmailPreset, UnitySVCNotificationConfig
from aimm_unitysvc.gateway import check_shared
from tests.conftest import KEY

OTHER_KEY = "svcpass_" + "b2" * 26

SECTIONS = """
[ai.unitysvc]

[notification.unitysvc]

[email.unitysvc]
smtp_username = "smtp-to-mailbox"

[user.me]
"""


def load(text: str) -> Config:
    """A config of these sections (no marketplace or item needed)."""
    return Config.from_dict(tomllib.loads(text), partial=True)


def test_every_unitysvc_class_owns_the_table() -> None:
    assert section_owners()["unitysvc"] == [
        UnitySVCBackend,
        UnitySVCNotificationConfig,
        UnitySVCEmailPreset,
    ]


def test_the_shared_key_is_every_sections_key() -> None:
    config = load(f'[unitysvc]\napi_key = "{KEY}"\n' + SECTIONS)
    assert config.owned == {"unitysvc": {"api_key": KEY}}
    assert config.ai["unitysvc"].api_key == KEY
    assert config.notification["unitysvc"].api_key == KEY  # type: ignore[attr-defined]
    assert config.email["unitysvc"].smtp_password == KEY
    names = [c.name for c in config.user["me"].channels()]
    assert names == ["email.unitysvc", "notification.unitysvc"]


def test_a_sections_own_key_wins() -> None:
    config = load(
        f'[unitysvc]\napi_key = "{KEY}"\n'
        f'[ai.mine]\nprovider = "unitysvc"\napi_key = "{OTHER_KEY}"\n'
        f'[notification.old]\nunitysvc_api_key = "{OTHER_KEY}"\n'
        f'[email.relay]\nprovider = "unitysvc"\nsmtp_username = "s"\napi_key = "{OTHER_KEY}"\n'
        f'[email.plain]\nprovider = "unitysvc"\nsmtp_username = "s"\nsmtp_password = "{OTHER_KEY}"\n'
    )
    assert config.ai["mine"].api_key == OTHER_KEY
    # under an old name too
    assert config.notification["old"].api_key == OTHER_KEY  # type: ignore[attr-defined]
    assert config.email["relay"].smtp_password == OTHER_KEY
    assert config.email["plain"].smtp_password == OTHER_KEY


def test_the_shared_key_may_be_a_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MY_UNITYSVC_KEY", KEY)
    config = load('[unitysvc]\napi_key = "${MY_UNITYSVC_KEY}"\n' + SECTIONS)
    assert config.ai["unitysvc"].api_key == KEY
    assert config.email["unitysvc"].smtp_password == KEY
    # never written expanded
    assert config.owned["unitysvc"]["api_key"] == "${MY_UNITYSVC_KEY}"


def test_without_the_table_the_key_is_unitysvc_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNITYSVC_API_KEY", KEY)
    config = load(SECTIONS)
    assert config.owned == {}
    assert config.ai["unitysvc"].api_key == KEY
    assert config.notification["unitysvc"].api_key == KEY  # type: ignore[attr-defined]
    assert config.email["unitysvc"].smtp_password == KEY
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
    assert backend.url == "https://staging.example/p/llm/chat/completions"
    assert UnitySVCBackend(config.ai["own"]).url == "https://llm.example/v1/chat/completions"
    channel = config.notification["unitysvc"]
    assert isinstance(channel, UnitySVCNotificationConfig)
    assert channel.url == "https://staging.example/notify"
    # email goes to the SMTP relay, whatever the gateway
    assert config.email["unitysvc"].smtp_server == "smtp.svcpass.com"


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


# --- configs written for aimm 0.10 --------------------------------------------------------------

OLD = f"""
[ai.unitysvc]
api_key = "{KEY}"
model = "balanced"

[notification.unitysvc_email]
smtp_server = "smtp.svcpass.com"
smtp_username = "smtp-to-mailbox"
smtp_password = "${{UNITYSVC_API_KEY}}"

[notification.discord]
unitysvc_api_key = "{KEY}"
unitysvc_service = "labs/msg-to-discord"

[user.me]
unitysvc_api_key = "{KEY}"
unitysvc_service = "notify"
notify_with = ["unitysvc_email"]
digest_at = "08:00"
digest_with = ["unitysvc_email"]

[user.bob]
notify_with = ["discord"]
"""


def test_a_config_of_aimm_0_10_is_migrated(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNITYSVC_API_KEY", KEY)
    migrated, changes = migrate_config_dict(tomllib.loads(OLD))
    assert changes
    # the email section is the plugin's preset, without the values the preset has
    assert migrated["email"] == {
        "unitysvc": {"smtp_username": "smtp-to-mailbox", "digest_at": "08:00"}
    }
    # the user's UnitySVC settings are a section of their own, under the plugin's names
    assert migrated["notification"]["unitysvc"] == {"api_key": KEY, "service": "notify"}
    assert migrated["notification"]["discord"] == {
        "unitysvc_api_key": KEY,
        "unitysvc_service": "labs/msg-to-discord",
    }
    assert migrated["user"] == {
        "me": {"notify_with": ["email.unitysvc", "notification.unitysvc"]},
        "bob": {"notify_with": ["discord"]},
    }
    # the AI section was the plugin's by its name: it stays as it is
    assert migrated["ai"] == {"unitysvc": {"api_key": KEY, "model": "balanced"}}

    config = Config.from_dict(tomllib.loads(OLD), partial=True)
    channels: Dict[str, Any] = {c.name: c.config for c in config.user["me"].channels()}
    assert list(channels) == ["email.unitysvc", "notification.unitysvc"]
    assert channels["email.unitysvc"].smtp_password == KEY
    assert channels["email.unitysvc"].digest_at == "08:00"
    assert channels["notification.unitysvc"].service == "notify"
    [discord] = config.user["bob"].channels()
    assert discord.config.service == "labs/msg-to-discord"  # type: ignore[attr-defined]
    assert UnitySVCBackend(config.ai["unitysvc"]).model == "balanced"
