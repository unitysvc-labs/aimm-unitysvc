"""``[email.unitysvc]``: email through UnitySVC's ``email`` service.

The service is reached on UnitySVC's SMTP gateway: the SMTP username names it (``email``)
and the password is the API key. It delivers to the account's own verified address (and to
the copy chosen in the account's preferences), whatever the message says, so the section needs
no server, password or recipient. The messages and the digest are those of aimm's smtp email.
"""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from typing import Any, ClassVar, Dict, List, Mapping, Type
from urllib.parse import urlparse

from aimm_core.mail import EmailNotificationConfig
from aimm_core.notification import CHANNEL, notification_field

from .gateway import (
    API_KEY_ENV,
    API_KEY_PREFIX,
    SharedSection,
    default_api_key,
    gateway_url,
    shared_settings,
)

# the service, as the SMTP username names it
EMAIL_SERVICE = "email"
SMTP_SERVER = "smtp.svcpass.com"
SMTP_PORT = 587
# the sender; also the recipient written, which the service does not use
SENDER = "notify@svcpass.com"


def smtp_server(gateway: str) -> str:
    """The SMTP gateway that goes with an API gateway: smtp.<x> for api.<x>."""
    host = urlparse(gateway).hostname or ""
    return f"smtp.{host[len('api.'):]}" if host.startswith("api.") else SMTP_SERVER


@dataclass
class UnitySVCEmailConfig(SharedSection, EmailNotificationConfig):
    """Email to the account's own address, with the UnitySVC API key.

    The SMTP options are aimm's smtp's, without a role (so that a section of its own SMTP
    server is not taken for a UnitySVC one), and all have UnitySVC's values.
    """

    notify_method = "unitysvc"
    display_name = "UnitySVC email"
    type_description = "email to your own address through UnitySVC, with your API key"
    is_default: ClassVar[bool] = False
    required_fields: ClassVar[List[str]] = ["smtp_password"]

    email: List[str] | None = field(default=None)
    smtp_server: str | None = field(default=None)
    smtp_port: int | None = field(default=None)
    smtp_username: str | None = field(default=None)
    smtp_password: str | None = field(default=None)
    smtp_from: str | None = field(default=None)
    api_key: str | None = notification_field(CHANNEL)

    def handle_api_key(self: "UnitySVCEmailConfig") -> None:
        if self.api_key is None:
            self.api_key = default_api_key()
            if self.api_key is None:
                return
        if not isinstance(self.api_key, str) or not self.api_key.strip().startswith(
            API_KEY_PREFIX
        ):
            # never echo the value: it is a credential
            raise ValueError(
                f'api_key must be a UnitySVC API key starting with "{API_KEY_PREFIX}", '
                f'e.g. api_key = "${{{API_KEY_ENV}}}".'
            )
        self.api_key = self.api_key.strip()

    def __post_init__(self: "UnitySVCEmailConfig") -> None:
        """Fill in UnitySVC's server, service and sender, and the key as the password."""
        super().__post_init__()
        self.smtp_server = self.smtp_server or smtp_server(gateway_url())
        self.smtp_port = self.smtp_port or SMTP_PORT
        self.smtp_username = self.smtp_username or EMAIL_SERVICE
        self.smtp_password = self.smtp_password or self.api_key
        self.smtp_from = self.smtp_from or SENDER

    def recipients(self: "UnitySVCEmailConfig") -> List[str]:
        # [user]'s address is for other email sections: UnitySVC knows the account's
        return [self.smtp_from or SENDER]

    @classmethod
    def section_defaults(
        cls: Type["UnitySVCEmailConfig"], name: str, owned: Mapping[str, Any]
    ) -> Dict[str, Any]:
        """The key of ``[unitysvc]``, and the SMTP gateway that goes with its gateway."""
        shared = shared_settings(owned)
        defaults: Dict[str, Any] = {}
        if "api_key" in shared:
            defaults["api_key"] = shared["api_key"]
        if "base_url" in shared:
            defaults["smtp_server"] = smtp_server(shared["base_url"])
        return defaults

    @classmethod
    def starter_config(cls: Type["UnitySVCEmailConfig"], name: str = "") -> str:
        return f'[email.{name or "unitysvc"}]\ntype = "unitysvc"\n'

    @classmethod
    def option_help(cls: Type["UnitySVCEmailConfig"]) -> Mapping[str, Any]:
        return {
            "api_key": f"The UnitySVC API key; by default the environment variable {API_KEY_ENV}.",
            "smtp_username": (
                f'The UnitySVC SMTP service; "{EMAIL_SERVICE}" (the default) emails the '
                "account's own address."
            ),
        }

    @classmethod
    def form_schema(cls: Type["UnitySVCEmailConfig"]) -> List[Dict[str, Any]]:
        help_ = cls.option_help()
        return [
            {"key": "api_key", "label": "API key", "type": "password", "help": help_["api_key"]}
        ]

    @classmethod
    def configure_tools(cls: Type["UnitySVCEmailConfig"], provider: str) -> List[Dict[str, Any]]:
        """The tools of aimm's configure chat: check the login, send a test email."""
        return [
            {
                "name": "check_email",
                "help": "Check that UnitySVC accepts the key for email: log in, send nothing.",
                "args": {},
                "run": check_email,
            },
            {
                "name": "send_test_email",
                "help": "Send a test email to the UnitySVC account's address.",
                "args": {},
                "run": send_test_email,
                "confirm": "Send a test email to your UnitySVC address?",
            },
        ]

    @classmethod
    def playbook(cls: Type["UnitySVCEmailConfig"], kind: str) -> str:
        return PLAYBOOK if kind == "email" else ""


PLAYBOOK = (
    "An [email.unitysvc] section needs no option: it emails the address of the user's "
    "UnitySVC account (verified there), with the API key. [user] needs no email for it. Run "
    "unitysvc.check_email to check the key (it sends nothing), then offer "
    "unitysvc.send_test_email."
)


def _channel(section: Mapping[str, Any]) -> UnitySVCEmailConfig:
    """The channel of a section's values (which have [user]'s under them)."""
    allowed = {f.name for f in fields(UnitySVCEmailConfig)} - {"name"}
    values = {k: v for k, v in section.items() if k in allowed and v is not None}
    mail = UnitySVCEmailConfig.from_section("unitysvc", values)
    if not mail.smtp_password:
        raise ValueError(
            f"There is no key: set api_key or the environment variable {API_KEY_ENV}."
        )
    return mail


def check_email(section: Mapping[str, Any]) -> Dict[str, Any]:
    mail = _channel(section)
    host, port = mail.server()
    with mail.smtp_session():
        pass
    return {"server": host, "port": port, "login": "accepted"}


def send_test_email(section: Mapping[str, Any]) -> Dict[str, Any]:
    mail = _channel(section)
    sent = mail.send_message("AI Marketplace Monitor test", "Email notifications work.")
    return {"sent": bool(sent)}
