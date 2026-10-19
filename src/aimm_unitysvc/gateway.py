"""What the UnitySVC providers share: the key, the gateway's address, and its errors.

A config may have one ``[unitysvc]`` table, which the plugin owns: the ``api_key`` and the
gateway (``base_url``) of every UnitySVC section that does not set its own::

    [unitysvc]
    api_key = "${UNITYSVC_API_KEY}"
    base_url = "https://api.svcpass.com"
"""

import os
import re
from typing import Any, ClassVar, Dict, Mapping, Tuple, Type

import requests  # type: ignore

# the environment variable every UnitySVC section reads its key from, unless it sets its own
API_KEY_ENV = "UNITYSVC_API_KEY"
# the environment variable of another gateway (e.g. a staging one)
BASE_URL_ENV = "UNITYSVC_API_BASE_URL"
DEFAULT_BASE_URL = "https://api.svcpass.com"
# what a UnitySVC API key looks like
API_KEY_PREFIX = "svcpass_"
API_KEY_RE = re.compile(r"svcpass_[A-Za-z0-9_-]+")
REDACTED = "<redacted>"
# where messages from aimm say they come from
PROJECT_URL = "https://github.com/BoPeng/ai-marketplace-monitor"
# the table of settings every UnitySVC section shares, and its options
SHARED_SECTION = "unitysvc"
SHARED_OPTIONS = ("api_key", "base_url")


def default_api_key() -> str | None:
    """The key in UNITYSVC_API_KEY, or None if it is not set (or empty)."""
    return os.environ.get(API_KEY_ENV, "").strip() or None


def gateway_url() -> str:
    """The gateway: UNITYSVC_API_BASE_URL, else UnitySVC's own, without a trailing slash."""
    return (os.environ.get(BASE_URL_ENV) or DEFAULT_BASE_URL).rstrip("/")


def redact(text: str, secret: str | None = None) -> str:
    """Text with the key, and anything that looks like a UnitySVC key, left out."""
    if secret:
        text = text.replace(secret, REDACTED)
    return API_KEY_RE.sub(REDACTED, text)


def error_detail(response: requests.Response, api_key: str | None = None) -> str:
    """The gateway's ``error`` or the backend's ``detail``, else the start of the body."""
    try:
        data: Any = response.json()
    except ValueError:
        return redact(response.text, api_key)[:200]
    if isinstance(data, dict):
        return redact(str(data.get("error") or data.get("detail") or data), api_key)[:200]
    return redact(str(data), api_key)[:200]


class GatewayError(RuntimeError):
    """A request the gateway did not accept.

    It has the response's ``status_code`` and the ``response``, so that aimm waits as long as
    a rate-limited (429) request asks. Its message never includes the key.
    """

    def __init__(
        self: "GatewayError", url: str, response: requests.Response, api_key: str | None
    ) -> None:
        super().__init__(
            f"UnitySVC {url} returned {response.status_code}: {error_detail(response, api_key)}"
        )
        self.status_code = response.status_code
        self.response = response


def check_shared(value: Any) -> None:
    """Check the ``[unitysvc]`` table; raise ValueError if it is wrong."""
    if not isinstance(value, dict):
        raise ValueError("[unitysvc] must be a table of options: api_key, base_url.")
    unknown = sorted(set(value) - set(SHARED_OPTIONS))
    if unknown:
        raise ValueError(
            f"[unitysvc] has no option {', '.join(unknown)}; its options are api_key and base_url."
        )
    for key, option in value.items():
        if not isinstance(option, str) or not option.strip():
            raise ValueError(f"[unitysvc] {key} must be a non-empty string.")
    if "base_url" in value and not value["base_url"].startswith(("https://", "http://")):
        raise ValueError("[unitysvc] base_url must start with https:// or http://")


def shared_settings(owned: Mapping[str, Any]) -> Dict[str, str]:
    """The ``[unitysvc]`` settings of a config (its owned tables), stripped; {} without one."""
    value = owned.get(SHARED_SECTION)
    if not isinstance(value, dict):
        return {}
    settings = {k: v.strip() for k, v in value.items() if isinstance(v, str) and v.strip()}
    if "base_url" in settings:
        settings["base_url"] = settings["base_url"].rstrip("/")
    return settings


class SharedSection:
    """The ``[unitysvc]`` table, owned by every UnitySVC provider class.

    A provider class gives its sections the shared values in ``section_defaults``.
    """

    owned_sections: ClassVar[Tuple[str, ...]] = (SHARED_SECTION,)

    @classmethod
    def check_owned(cls: Type["SharedSection"], name: str, value: Any) -> None:
        check_shared(value)
