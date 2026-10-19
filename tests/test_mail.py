"""UnitySVC email: [email.*] sections through UnitySVC's SMTP relay (SMTP faked)."""

from __future__ import annotations

from typing import Any, Dict
from unittest.mock import MagicMock

import pytest
from ai_marketplace_monitor import email_notify
from ai_marketplace_monitor.email_notify import (
    EmailNotificationConfig,
    email_preset,
    email_presets,
    email_section,
)
from ai_marketplace_monitor.plugins import resolve_provider

from aimm_unitysvc.mail import UnitySVCEmailPreset
from tests.conftest import KEY


@pytest.fixture
def smtp(monkeypatch: pytest.MonkeyPatch) -> Dict[str, Any]:
    """Record how the email channel talks to the SMTP server."""
    sent: Dict[str, Any] = {"messages": []}
    server = MagicMock()
    server.__enter__.return_value = server
    server.login.side_effect = lambda user, password: sent.update(user=user, password=password)
    server.send_message.side_effect = lambda msg: sent["messages"].append(msg)

    def connect(host: str, port: int) -> MagicMock:
        sent.update(host=host, port=port)
        return server

    monkeypatch.setattr(email_notify.smtplib, "SMTP", connect)
    return sent


def send(config: EmailNotificationConfig) -> bool:
    return config.send_email_message("Found 1 new bike listing", "text", "<p>html</p>", [])


def test_the_plugin_is_registered() -> None:
    assert email_presets["unitysvc"] is UnitySVCEmailPreset
    assert email_preset("smtp.svcpass.com") == "unitysvc"


def test_the_sections_of_unitysvc() -> None:
    assert resolve_provider("email", "unitysvc", {}) == "unitysvc"
    assert resolve_provider("email", "mine", {"provider": "unitysvc"}) == "unitysvc"
    assert resolve_provider("email", "mine", {"smtp_server": "SMTP.svcpass.com"}) == "unitysvc"
    # a UnitySVC key works on UnitySVC's server only
    assert resolve_provider("email", "mine", {"smtp_password": KEY}) == "unitysvc"
    assert resolve_provider("email", "mine", {"api_key": KEY}) == "unitysvc"
    assert resolve_provider("email", "mine", {"smtp_server": "smtp.example.com"}) is None


def test_the_preset_sends_to_the_unitysvc_mailbox(
    smtp: Dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("UNITYSVC_API_KEY", KEY)
    config = email_section("unitysvc", {"smtp_username": "smtp-to-mailbox"})
    assert (config.provider, config.smtp_server, config.smtp_port) == (
        "unitysvc",
        "smtp.svcpass.com",
        587,
    )
    assert config.smtp_password == KEY
    # no recipient is needed: UnitySVC delivers to the address registered with it
    assert config._has_required_fields()
    assert send(config) is True
    assert (smtp["host"], smtp["port"]) == ("smtp.svcpass.com", 587)
    assert (smtp["user"], smtp["password"]) == ("smtp-to-mailbox", KEY)
    (msg,) = smtp["messages"]
    assert "notify@svcpass.com" in msg["From"]
    assert msg["To"] == "notify@svcpass.com"


def test_a_sections_own_key(smtp: Dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNITYSVC_API_KEY", KEY)
    own = "svcpass_" + "b2" * 26
    config = email_section("unitysvc", {"smtp_username": "smtp-to-mailbox", "api_key": own})
    assert config.smtp_password == own
    config = email_section("unitysvc", {"smtp_username": "smtp-to-mailbox", "smtp_password": own})
    assert config.smtp_password == own


def test_a_unitysvc_section_names_its_service() -> None:
    with pytest.raises(ValueError, match="needs smtp_username: the UnitySVC service"):
        email_section("unitysvc", {"api_key": KEY})
    with pytest.raises(ValueError, match="needs smtp_username"):
        email_section("mine", {"provider": "unitysvc", "api_key": KEY})


def test_a_section_with_a_unitysvc_key_delivers_to_the_mailbox(smtp: Dict[str, Any]) -> None:
    config = email_section("mine", {"smtp_password": KEY})
    assert config.provider == "unitysvc"
    assert send(config) is True
    assert smtp["host"] == "smtp.svcpass.com"
    assert smtp["user"] == "smtp-to-mailbox"


def test_the_preset_keeps_explicit_settings(smtp: Dict[str, Any]) -> None:
    config = email_section(
        "unitysvc",
        {
            "smtp_server": "SMTP.svcpass.com",
            "smtp_password": KEY,
            "smtp_username": "relay-to-me",
            "smtp_from": "me@example.com",
        },
    )
    user_config = EmailNotificationConfig(
        name="me",
        email=["me@example.com"],
        **{
            k: getattr(config, k)
            for k in ("smtp_server", "smtp_password", "smtp_username", "smtp_from", "provider")
        },
    )
    assert send(user_config) is True
    assert smtp["user"] == "relay-to-me"
    (msg,) = smtp["messages"]
    assert "me@example.com" in msg["From"]
    assert msg["To"] == "me@example.com"


def test_without_a_key_the_channel_is_left_out() -> None:
    with pytest.warns(UserWarning, match="UNITYSVC_API_KEY"):
        config = email_section("unitysvc", {"smtp_username": "smtp-to-mailbox"})
    assert config.smtp_password is None
    assert not config._has_required_fields()
