"""UnitySVC notifications: [notification.*] sections, and posts to the gateway (faked)."""

from __future__ import annotations

from logging import getLogger
from typing import Any, Dict, List
from unittest.mock import MagicMock

import pytest
from ai_marketplace_monitor.ai import AIResponse
from ai_marketplace_monitor.channels import notification_section, supported_channels
from ai_marketplace_monitor.listing import Listing
from ai_marketplace_monitor.notification import NotificationStatus

from aimm_unitysvc import notify
from aimm_unitysvc.notify import UnitySVCNotificationConfig, listing_extras
from tests.conftest import KEY, FakeResponse


@pytest.fixture
def posts(monkeypatch: pytest.MonkeyPatch) -> List[Dict[str, Any]]:
    calls: List[Dict[str, Any]] = []

    def fake_post(url: str, **kwargs: Any) -> FakeResponse:
        calls.append({"url": url, **kwargs})
        return FakeResponse(202)

    monkeypatch.setattr(notify.requests, "post", fake_post)
    return calls


def channel(**kwargs: Any) -> UnitySVCNotificationConfig:
    return UnitySVCNotificationConfig(name="unitysvc", **{"api_key": KEY, **kwargs})


# ------------------------------------------------------------------------------ sections


def test_the_plugin_is_registered() -> None:
    assert supported_channels["unitysvc"] is UnitySVCNotificationConfig


@pytest.mark.parametrize(
    ("name", "values"),
    [
        ("unitysvc", {}),  # by its name
        ("inbox", {"type": "unitysvc"}),
        ("discord", {"type": "unitysvc", "service": "labs/msg-to-discord"}),
        ("phone", {"api_key": KEY}),  # by its options
        ("phone", {"unitysvc_api_key": KEY}),  # aimm 0.x names
    ],
)
def test_the_sections_of_unitysvc(
    name: str, values: Dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("UNITYSVC_API_KEY", KEY)
    section = notification_section(name, values)
    assert isinstance(section, UnitySVCNotificationConfig)
    assert section.api_key == KEY


def test_old_option_names() -> None:
    section = notification_section(
        "discord",
        {
            "unitysvc_api_key": KEY,
            "unitysvc_service": "labs/msg-to-discord",
            "unitysvc_base_url": "https://api.staging.svcpass.com",
        },
    )
    assert (section.api_key, section.service, section.base_url) == (  # type: ignore[attr-defined]
        KEY,
        "labs/msg-to-discord",
        "https://api.staging.svcpass.com",
    )


def test_key_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNITYSVC_API_KEY", KEY)
    assert UnitySVCNotificationConfig(name="u").api_key == KEY
    assert UnitySVCNotificationConfig(name="u", api_key="${UNITYSVC_API_KEY}").api_key == KEY
    # a section's own key wins
    own = "svcpass_" + "b2" * 26
    assert UnitySVCNotificationConfig(name="u", api_key=own).api_key == own


def test_without_a_key_the_channel_is_left_out() -> None:
    section = notification_section("inbox", {"type": "unitysvc"})
    assert section.api_key is None  # type: ignore[attr-defined]
    # a user's channels leave out a channel without its required fields
    assert not section._has_required_fields()


def test_an_unset_key_variable_sends_nothing() -> None:
    with pytest.warns(UserWarning, match="UNITYSVC_API_KEY"):
        config = UnitySVCNotificationConfig(name="u", api_key="${UNITYSVC_API_KEY}")
    assert config.send_message_with_retry("t", "m") is False


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"api_key": "sk-not-unitysvc"}, "svcpass_"),
        ({"api_key": " "}, "non-empty"),
        ({"service": "/"}, "service path"),
        ({"base_url": "api.svcpass.com"}, "https://"),
    ],
)
def test_invalid_settings(fields: Dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=message) as e:
        channel(**fields)
    assert "sk-not-unitysvc" not in str(e.value)


def test_html_is_not_a_message_format() -> None:
    with pytest.raises(ValueError, match="message_format must be 'plain_text' or 'markdown'"):
        channel(message_format="html")


# ------------------------------------------------------------------------------ requests


def test_default_notify_service_request(posts: List[Dict[str, Any]]) -> None:
    assert channel().send_message("New listing", "A bike for $50") is True
    (call,) = posts
    assert call["url"] == "https://api.svcpass.com/notify"
    assert call["headers"] == {"Authorization": f"Bearer {KEY}"}
    assert call["json"]["title"] == "New listing"
    assert call["json"]["body"].startswith("A bike for $50\n\nSent by ")
    assert call["json"]["type"] == "info"
    assert call["json"]["format"] == "markdown"
    assert call["timeout"] == 10


def test_specific_service_base_url_and_format(posts: List[Dict[str, Any]]) -> None:
    config = channel(
        api_key=f"  {KEY} ",
        service="/labs/msg-to-discord/",
        base_url="https://api.staging.svcpass.com/",
        message_format="plain_text",
    )
    config.send_message("t", "m")
    assert posts[0]["url"] == "https://api.staging.svcpass.com/labs/msg-to-discord"
    assert posts[0]["headers"]["Authorization"] == f"Bearer {KEY}"
    assert posts[0]["json"]["format"] == "text"


def test_base_url_from_environment(
    posts: List[Dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("UNITYSVC_API_BASE_URL", "https://api.staging.svcpass.com")
    channel().send_message("t", "m")
    assert posts[0]["url"] == "https://api.staging.svcpass.com/notify"


def test_long_title_is_truncated(posts: List[Dict[str, Any]]) -> None:
    channel().send_message("x" * 300, "m")
    assert len(posts[0]["json"]["title"]) == 255


@pytest.mark.parametrize(
    "response, detail",
    [
        (FakeResponse(401, {"error": "Invalid API key format"}), "Invalid API key format"),
        (FakeResponse(422, {"detail": "title too long"}), "title too long"),
        (FakeResponse(502), "502"),
        (FakeResponse(401, {"error": f"token {KEY} rejected"}), "token <redacted> rejected"),
    ],
)
def test_error_response_raises_without_the_key(
    monkeypatch: pytest.MonkeyPatch, response: FakeResponse, detail: str
) -> None:
    monkeypatch.setattr(notify.requests, "post", lambda url, **kwargs: response)
    with pytest.raises(RuntimeError) as e:
        channel().send_message("t", "m")
    assert detail in str(e.value)
    assert KEY not in str(e.value)


def test_text_error_response_redacts_echoed_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    response = FakeResponse(502)
    response.text = f"proxy echoed {KEY}"
    monkeypatch.setattr(notify.requests, "post", lambda url, **kwargs: response)
    with pytest.raises(RuntimeError) as e:
        channel().send_message("t", "m")
    assert "svcpass_" not in str(e.value) and "<redacted>" in str(e.value)


def test_failed_send_is_retried_and_reported(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    post = MagicMock(return_value=FakeResponse(502, {"error": "Failed to enqueue notification"}))
    monkeypatch.setattr(notify.requests, "post", post)
    config = channel(max_retries=2, retry_delay=0)
    with caplog.at_level("DEBUG"):
        assert config.send_message_with_retry("t", "m", logger=getLogger("test")) is False
    assert post.call_count == 2
    assert KEY not in caplog.text


# ------------------------------------------------------------------------------ listings


def _listing(lid: str, image: str = "", title: str = "Road bike") -> Listing:
    return Listing(
        marketplace="demo",
        name="bike",
        id=lid,
        title=title,
        image=image,
        price="$50",
        post_url=f"https://demo.example/item/{lid}/?ref=search",
        location="Houston",
        seller="",
        condition="",
        description="",
    )


def test_the_first_listing_is_the_link_and_photos_are_attached() -> None:
    listings = [
        _listing("1", "https://img.example/1.jpg", "Trek Domane"),
        _listing("2", "https://img.example/2.jpg"),
        _listing("3", ""),  # no photo
        _listing("4", "https://img.example/1.jpg"),  # the same photo once
        _listing("5", "file:///etc/passwd"),  # not a web URL
    ]
    assert listing_extras(listings) == {
        # the body links every listing; only the first is the tap target
        "links": [{"url": "https://demo.example/item/1/", "label": "Trek Domane"}],
        "attachment": ["https://img.example/1.jpg", "https://img.example/2.jpg"],
    }


def test_at_most_ten_photos_and_nothing_without_listings() -> None:
    many = [_listing(str(i), f"https://img.example/{i}.jpg") for i in range(15)]
    assert len(listing_extras(many)["attachment"]) == 10
    assert listing_extras([]) == {}


def test_a_notification_carries_its_listings_link_and_photo(
    posts: List[Dict[str, Any]],
) -> None:
    config = channel(service="labs/msg-to-ntfy")
    listing = _listing("7", "https://img.example/7.jpg", "Trek Domane")
    assert config.notify(
        [listing], [AIResponse(score=5, comment="Great match")], [NotificationStatus.NOT_NOTIFIED]
    )
    body = posts[0]["json"]
    assert posts[0]["url"] == "https://api.svcpass.com/labs/msg-to-ntfy"
    assert body["format"] == "markdown"
    assert "[**Trek Domane**](https://demo.example/item/7/)" in body["body"]
    assert body["links"] == [{"url": "https://demo.example/item/7/", "label": "Trek Domane"}]
    assert body["attachment"] == ["https://img.example/7.jpg"]
