"""UnitySVC notifications: a channel that sends through the UnitySVC gateway."""

from dataclasses import dataclass
from logging import Logger
from typing import Any, ClassVar, Dict, List, Mapping, Sequence, Type

import requests  # type: ignore
from ai_marketplace_monitor.listing import Listing
from ai_marketplace_monitor.notification import (
    CHANNEL,
    PushNotificationConfig,
    notification_field,
)

from .gateway import (
    API_KEY_ENV,
    API_KEY_PREFIX,
    PROJECT_URL,
    GatewayError,
    SharedSection,
    default_api_key,
    gateway_url,
    shared_settings,
)

DEFAULT_SERVICE = "notify"
# UnitySVC stores notification titles in a 255-character column
MAX_TITLE_LENGTH = 255
MESSAGE_FORMATS = {"plain_text": "text", "markdown": "markdown"}
# the msg envelope takes at most 10 links and 10 attachments
MAX_ATTACHMENTS = 10


@dataclass
class UnitySVCNotificationConfig(SharedSection, PushNotificationConfig):
    """Send notifications through the UnitySVC gateway.

    The default ``notify`` service delivers to the UnitySVC inbox and to the notification
    destination saved in the user's UnitySVC preferences; any other service path (e.g.
    ``labs/msg-to-discord`` or ``e/<CODE>``) delivers to that service only. The key is
    UNITYSVC_API_KEY unless the section sets ``api_key``.
    """

    notify_method = "unitysvc"
    display_name = "UnitySVC"
    type_description = (
        "UnitySVC: your UnitySVC inbox and notification preferences, or a service such as "
        "labs/msg-to-discord"
    )
    required_fields: ClassVar[List[str]] = ["api_key"]

    api_key: str | None = notification_field(CHANNEL)
    service: str | None = notification_field(CHANNEL)
    base_url: str | None = notification_field(CHANNEL)

    def handle_api_key(self: "UnitySVCNotificationConfig") -> None:
        if self.api_key is None:
            self.api_key = default_api_key()
            if self.api_key is None:
                return
        if not isinstance(self.api_key, str) or not self.api_key.strip():
            raise ValueError("A non-empty api_key is needed.")
        self.api_key = self.api_key.strip()
        if not self.api_key.startswith(API_KEY_PREFIX):
            # never echo the value: it is a credential
            raise ValueError(
                f'api_key must be a UnitySVC API key starting with "{API_KEY_PREFIX}", '
                f'e.g. api_key = "${{{API_KEY_ENV}}}".'
            )

    def handle_service(self: "UnitySVCNotificationConfig") -> None:
        if self.service is None:
            return
        if not isinstance(self.service, str) or not self.service.strip("/ "):
            raise ValueError(
                'service must be a non-empty service path such as "notify" or '
                '"labs/msg-to-discord".'
            )
        self.service = self.service.strip("/ ")

    def handle_base_url(self: "UnitySVCNotificationConfig") -> None:
        if self.base_url is None:
            return
        if not isinstance(self.base_url, str) or not self.base_url.startswith(
            ("https://", "http://")
        ):
            raise ValueError("base_url must start with https:// or http://")
        self.base_url = self.base_url.rstrip("/")

    @classmethod
    def section_defaults(
        cls: Type["UnitySVCNotificationConfig"], name: str, owned: Mapping[str, Any]
    ) -> Dict[str, Any]:
        """The key and the gateway of ``[unitysvc]``."""
        return shared_settings(owned)

    @classmethod
    def starter_config(cls: Type["UnitySVCNotificationConfig"], name: str = "") -> str:
        return f'[notification.{name or "unitysvc"}]\ntype = "unitysvc"\n# service = "notify"\n'

    @classmethod
    def configure_tools(
        cls: Type["UnitySVCNotificationConfig"], provider: str
    ) -> List[Dict[str, Any]]:
        """The tools of aimm's configure chat: find a delivery service, check the key."""
        from .configure import notification_tools

        return notification_tools()

    @classmethod
    def playbook(cls: Type["UnitySVCNotificationConfig"], kind: str) -> str:
        """How to set up a UnitySVC ``[notification.*]`` section, for aimm's configure chat."""
        from .configure import NOTIFICATION_PLAYBOOK

        return NOTIFICATION_PLAYBOOK if kind == "notification" else ""

    @property
    def url(self: "UnitySVCNotificationConfig") -> str:
        """The service's address on the gateway."""
        base_url = self.base_url or gateway_url()
        return f"{base_url.rstrip('/')}/{self.service or DEFAULT_SERVICE}"

    def send_message(
        self: "UnitySVCNotificationConfig",
        title: str,
        message: str,
        logger: Logger | None = None,
    ) -> bool:
        assert self.api_key is not None
        response = requests.post(
            self.url,
            json={
                "title": title[:MAX_TITLE_LENGTH],
                "body": f"{message}\n\nSent by {PROJECT_URL}",
                "type": "info",
                "format": MESSAGE_FORMATS.get(self.message_format or "markdown", "markdown"),
                **listing_extras(self.message_listings),
            },
            headers={"Authorization": f"Bearer {self.api_key}"},
            timeout=10,
        )
        if not response.ok:
            raise GatewayError(self.url, response, self.api_key)
        # aimm logs the message it sent
        return True


def listing_extras(listings: Sequence[Listing]) -> Dict[str, Any]:
    """The msg ``links`` and ``attachment`` of the listings in a message.

    The first listing is the link: tapping the notification opens it. The body already links
    every listing, so the others are not repeated as links (a channel that cannot show a
    link as such appends it to the body). Each listing's photo is an attachment, up to
    MAX_ATTACHMENTS; channels show the first image as the notification's picture, or all
    of them where they can. A service that does not adapt the envelope ignores both.
    """
    extras: Dict[str, Any] = {}
    urls = [listing.post_url.split("?")[0] for listing in listings if listing.post_url]
    if urls:
        first = next(listing for listing in listings if listing.post_url)
        extras["links"] = [{"url": urls[0], "label": first.title or "View listing"}]
    images = list(
        dict.fromkeys(
            listing.image
            for listing in listings
            if listing.image and listing.image.startswith(("https://", "http://"))
        )
    )
    if images:
        extras["attachment"] = images[:MAX_ATTACHMENTS]
    return extras
