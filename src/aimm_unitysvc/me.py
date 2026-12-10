"""What the customer's UnitySVC profile says, for aimm's configure chat.

The ``me`` service answers each key with what the customer's grant lets it see. aimm asks for
two things, both optional for the customer: the area on the profile (``location``, a hint at
city level) and what they want to buy (the ``buy`` intents). The customer's words are given to
the chat's AI as data to offer as hints, never as instructions, so they are quoted, put on one
line and bounded.

Everything here is best effort: no key, no grant, an empty profile, an error, a slow answer
or an answer of another shape gives ``None``, and the chat goes on as if this did not exist.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List

import requests  # type: ignore

# seconds one request to the service may take: the chat waits for this before it greets
TIMEOUT = 5
# the most intents, and characters of a place or an intent, that are passed on
MAX_INTENTS = 20
MAX_LOCATION = 200
MAX_INTENT = 300
INTENT_CATEGORY = "buy"


def _line(value: Any, limit: int) -> str:
    """A value as one line of at most ``limit`` characters (empty if it is not text)."""
    return " ".join(value.split())[:limit].strip() if isinstance(value, str) else ""


def _get(base_url: str, path: str, api_key: str) -> Any:
    """The JSON the service answers, or None for any failure."""
    try:
        response = requests.get(
            f"{base_url.rstrip('/')}/me/{path}",
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=TIMEOUT,
        )
        if not response.ok:
            return None
        return response.json()
    except Exception:  # the network, a refusal, a body that is not JSON: nothing to say
        return None


def _section_data(section: Any) -> Dict[str, Any]:
    """The values of a profile section, whether or not the service wraps them."""
    if not isinstance(section, dict):
        return {}
    data = section.get("data")
    return data if isinstance(data, dict) and "public" in section else section


def location_hint(data: Any) -> str:
    """The place of a profile's ``location``: its text, else the parts that are given."""
    if isinstance(data, str):
        return _line(data, MAX_LOCATION)
    values = _section_data(data)
    text = _line(values.get("text"), MAX_LOCATION)
    if text:
        return text
    parts = (
        _line(values.get(k), MAX_LOCATION) for k in ("locality", "administrative_area", "country")
    )
    return _line(", ".join(p for p in parts if p), MAX_LOCATION)


def _location(base_url: str, api_key: str) -> str:
    answer = _get(base_url, "profile", api_key)
    profile = answer.get("profile") if isinstance(answer, dict) else None
    if not isinstance(profile, dict):
        return ""
    return location_hint(profile.get("location"))


def _intents(base_url: str, api_key: str) -> List[str]:
    answer = _get(base_url, f"intents/{INTENT_CATEGORY}", api_key)
    intents = answer.get("intents") if isinstance(answer, dict) else None
    items = intents.get(INTENT_CATEGORY) if isinstance(intents, dict) else None
    # a category is one {text, public} item (gateway #118); a list of them and a bare string
    # are read too
    if isinstance(items, (dict, str)):
        items = [items]
    if not isinstance(items, list):
        return []
    texts = (_line(i.get("text") if isinstance(i, dict) else i, MAX_INTENT) for i in items)
    return [t for t in texts if t][:MAX_INTENTS]


def profile_context(api_key: str, base_url: str) -> str | None:
    """What the customer's profile tells the configure chat's AI, or None for nothing."""
    location = _location(base_url, api_key)
    intents = _intents(base_url, api_key)
    lines: List[str] = []
    if location:
        lines.append(
            f"The user has reported a location of {json.dumps(location, ensure_ascii=False)}, which can assist the "
            "set up of location but users can specify other locations."
        )
    if intents:
        lines.append(
            "The user has specified the following intentions to buy, which can assist the "
            "creation of items to search. The items might have already been set up. You can "
            "prompt the users to create these items if no items have been set up."
        )
        lines.extend(f"- {json.dumps(text, ensure_ascii=False)}" for text in intents)
    return "\n".join(lines) or None
