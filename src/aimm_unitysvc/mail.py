"""UnitySVC email: [email.*] sections that send through UnitySVC's SMTP relay.

The SMTP username selects the UnitySVC service that delivers the email, and the API key is
the password. ``smtp-to-mailbox`` delivers to the address registered with UnitySVC, whatever
the To header says, so no recipient is needed; a relay service delivers elsewhere.
"""

from typing import Any, ClassVar, Dict, Mapping, Type

from ai_marketplace_monitor.email_notify import EmailPreset
from ai_marketplace_monitor.utils import hilight

from .gateway import API_KEY_ENV, API_KEY_PREFIX, SharedSection, shared_settings

SMTP_SERVER = "smtp.svcpass.com"
SMTP_USERNAME = "smtp-to-mailbox"
SMTP_FROM = "notify@svcpass.com"


class UnitySVCEmailPreset(SharedSection, EmailPreset):
    """Email through UnitySVC: the key is UNITYSVC_API_KEY unless the section sets api_key."""

    display_name = "UnitySVC"
    type_description = "email through UnitySVC, to your UnitySVC address or a relay service"
    defaults: ClassVar[Dict[str, Any]] = {
        "smtp_server": SMTP_SERVER,
        "smtp_port": 587,
        "smtp_password": f"${{{API_KEY_ENV}}}",
    }
    # SMTP needs a To header, but UnitySVC decides who receives
    default_recipient = SMTP_FROM
    default_sender = SMTP_FROM
    default_username = SMTP_USERNAME
    # the same name as in UnitySVC's other sections
    option_aliases: ClassVar[Dict[str, str]] = {"api_key": "smtp_password"}

    @classmethod
    def matches(cls: Type["UnitySVCEmailPreset"], values: Mapping[str, Any]) -> bool:
        """A section with UnitySVC's server, or with a UnitySVC key and no server.

        A UnitySVC key works on UnitySVC's server only.
        """
        if super().matches(values):
            return True
        password = values.get("smtp_password", values.get("api_key"))
        return (
            not values.get("smtp_server")
            and isinstance(password, str)
            and password.startswith(API_KEY_PREFIX)
        )

    @classmethod
    def check(cls: Type["UnitySVCEmailPreset"], name: str, values: Mapping[str, Any]) -> None:
        """A section that names UnitySVC must choose the service that delivers the email.

        A section taken for UnitySVC's by its server or key delivers to the UnitySVC address.
        """
        named = name.lower() == "unitysvc" or str(values.get("provider", "")).lower() == "unitysvc"
        if named and not values.get("smtp_username"):
            raise ValueError(
                f"Email section {hilight(name)} needs smtp_username: the UnitySVC service that "
                f"delivers the email, e.g. {SMTP_USERNAME} (to the address registered "
                "with UnitySVC) or a relay service."
            )

    @classmethod
    def section_defaults(
        cls: Type["UnitySVCEmailPreset"], name: str, owned: Mapping[str, Any]
    ) -> Dict[str, Any]:
        """The key of ``[unitysvc]`` as the password (its gateway is not the SMTP relay)."""
        shared = shared_settings(owned)
        return {"smtp_password": shared["api_key"]} if "api_key" in shared else {}

    @classmethod
    def starter_config(cls: Type["UnitySVCEmailPreset"], name: str = "") -> str:
        return f'[email.{name or "unitysvc"}]\nsmtp_username = "{SMTP_USERNAME}"\n'
