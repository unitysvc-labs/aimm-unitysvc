"""[email.unitysvc]: email through UnitySVC's ``email`` service (SMTP, faked here)."""

from __future__ import annotations

import smtplib
import sys
from typing import Any, ClassVar, Dict, List

import pytest
from aimm_core.ai import AIResponse
from aimm_core.channels import email_section, supported_emails
from aimm_core.config import Config
from aimm_core.notification import NotificationStatus
from aimm_core.testing import demo_listing

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

from aimm_unitysvc import UnitySVCEmailConfig
from tests.conftest import KEY

OTHER_KEY = "svcpass_" + "b2" * 26


class FakeSMTP:
    """Records what a connection did."""

    connections: ClassVar[List[Dict[str, Any]]] = []

    def __init__(self: "FakeSMTP", host: str, port: int, **kwargs: Any) -> None:
        self.record: Dict[str, Any] = {"server": (host, port), "messages": []}
        FakeSMTP.connections.append(self.record)

    def __enter__(self: "FakeSMTP") -> "FakeSMTP":
        return self

    def __exit__(self: "FakeSMTP", *args: Any) -> None:
        pass

    def ehlo(self: "FakeSMTP") -> None:
        pass

    def starttls(self: "FakeSMTP", **kwargs: Any) -> None:
        self.record["starttls"] = True

    def login(self: "FakeSMTP", user: str, password: str) -> None:
        self.record["login"] = (user, password)

    def send_message(self: "FakeSMTP", msg: Any, from_addr: str, to_addrs: List[str]) -> None:
        self.record["messages"].append((from_addr, to_addrs, msg["Subject"]))


@pytest.fixture(autouse=True)
def smtp(monkeypatch: pytest.MonkeyPatch) -> List[Dict[str, Any]]:
    monkeypatch.setattr(FakeSMTP, "connections", [])
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    return FakeSMTP.connections


def load(text: str) -> Config:
    return Config.from_dict(tomllib.loads(text), partial=True)


def send(config: Config) -> bool:
    ((channel,),) = [config.user.channels()]
    return channel.config.notify(  # type: ignore[attr-defined]
        [demo_listing("1", "Road bike")],
        [AIResponse(5, "Great")],
        [NotificationStatus.NOT_NOTIFIED],
    )


def test_it_is_an_email_provider_chosen_by_name(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNITYSVC_API_KEY", KEY)
    assert supported_emails["unitysvc"] is UnitySVCEmailConfig
    assert type(email_section("unitysvc", {})) is UnitySVCEmailConfig
    # a section with its own server stays a plain SMTP one
    assert email_section("mail", {"smtp_server": "smtp.example.com"}).notify_method == "smtp"


def test_an_empty_section_emails_the_account(
    monkeypatch: pytest.MonkeyPatch, smtp: List[Dict[str, Any]]
) -> None:
    monkeypatch.setenv("UNITYSVC_API_KEY", KEY)
    # no recipient anywhere: the service delivers to the account's own address
    config = load("[email.unitysvc]\n[user]\n")
    assert [c.name for c in config.user.channels()] == ["email.unitysvc"]
    assert send(config)
    ((connection,),) = [smtp]
    assert connection["server"] == ("smtp.svcpass.com", 587)
    assert connection["starttls"] and connection["login"] == ("email", KEY)
    ((sender, recipients, subject),) = connection["messages"]
    assert (sender, recipients) == ("notify@svcpass.com", ["notify@svcpass.com"])
    assert "bike" in subject.lower() or "listing" in subject.lower()


def test_the_shared_table_gives_the_key_and_the_gateway(smtp: List[Dict[str, Any]]) -> None:
    config = load(
        f'[unitysvc]\napi_key = "{KEY}"\nbase_url = "https://api.staging.svcpass.com"\n'
        '[email.unitysvc]\n[user]\nemail = "someone@example.com"\n'
    )
    assert send(config)
    assert smtp[0]["server"] == ("smtp.staging.svcpass.com", 587)
    assert smtp[0]["login"] == ("email", KEY)
    # the user's address is for other email sections; UnitySVC knows the account's
    assert smtp[0]["messages"][0][1] == ["notify@svcpass.com"]


def test_a_sections_own_key_and_service_win(smtp: List[Dict[str, Any]]) -> None:
    config = load(
        f'[unitysvc]\napi_key = "{KEY}"\n'
        f'[email.mine]\ntype = "unitysvc"\napi_key = "{OTHER_KEY}"\n'
        'smtp_username = "smtp-to-mailbox"\n[user]\n'
    )
    assert send(config)
    assert smtp[0]["login"] == ("smtp-to-mailbox", OTHER_KEY)


def test_without_a_key_nothing_is_sent() -> None:
    assert load("[email.unitysvc]\n[user]\n").user.channels() == []


def test_the_configure_tool_logs_in_without_sending(smtp: List[Dict[str, Any]]) -> None:
    tools = {t["name"]: t for t in UnitySVCEmailConfig.configure_tools("unitysvc")}
    assert set(tools) == {"check_email", "send_test_email"}
    assert tools["send_test_email"]["confirm"]
    result = tools["check_email"]["run"]({"api_key": KEY, "email": "me@example.com"})
    assert result == {"server": "smtp.svcpass.com", "port": 587, "login": "accepted"}
    assert smtp[0]["messages"] == []
    assert UnitySVCEmailConfig.playbook("email") and not UnitySVCEmailConfig.playbook("ai")
    assert UnitySVCEmailConfig.starter_config().startswith("[email.unitysvc]\n")
