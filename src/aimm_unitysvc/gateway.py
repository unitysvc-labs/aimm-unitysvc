"""What the UnitySVC providers share: the key, the gateway's address, and its errors."""

import os
import re
from typing import Any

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
