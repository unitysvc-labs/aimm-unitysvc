"""What aimm's configure chat can ask UnitySVC.

The models of ``/p/llm``, the services that deliver notifications, and whether a key works.

aimm-configure offers these as ``unitysvc.<name>`` tools (see ``configure_tools`` on the
provider classes). They only read: they find a value (a model, a service path) that the
chat's AI then sets in the section. They are plain functions; aimm-configure is optional.

A tool sees the section it works for (for a channel, with the ``[user]`` values under it),
not the config's ``[unitysvc]`` table: its key is the section's ``api_key``, else the
environment variable ``key_env`` names (for a ``[unitysvc]`` api_key such as
``"${MY_KEY}"``), else UNITYSVC_API_KEY.
"""

import os
from typing import Any, Dict, List, Mapping, Tuple
from urllib.parse import urlparse, urlsplit

import requests  # type: ignore

from .ai import AI_PATH, LLM_PATH
from .gateway import (
    API_KEY_ENV,
    API_KEY_PREFIX,
    GatewayError,
    default_api_key,
    gateway_url,
    redact,
)

# the customer API (enrollments, the catalog); UnitySVC's own unless the gateway is elsewhere
CONTROL_PLANE_URL = "https://api.unitysvc.com/v1"
CONTROL_PLANE_ENV = "UNITYSVC_API_URL"
# the catalog group of the services that take the msg envelope the channel sends
CATALOG_GROUP = "notification-from-msg"
# the service type of the services that deliver messages
NOTIFICATION_TYPE = "notification"
# where to sign up, create a key and enroll in services
WEBSITE = "https://unitysvc.com"
TIMEOUT = 20
# the catalog pages to read at most
MAX_PAGES = 5
ABOUT_LENGTH = 160

KEY_ENV_HELP = (
    "(optional) the environment variable of the key, when [unitysvc] api_key names one "
    f'other than {API_KEY_ENV} (e.g. MY_KEY for api_key = "${{MY_KEY}}")'
)


def section_key(section: Mapping[str, Any], key_env: str = "") -> Tuple[str, str]:
    """The key a tool uses, and where it comes from; raise ValueError without one."""
    value = section.get("api_key")
    source = "the section's api_key"
    if not (isinstance(value, str) and value.strip()) and key_env:
        name = key_env.strip().removeprefix("${").removesuffix("}")
        value, source = os.environ.get(name), name
        if not (isinstance(value, str) and value.strip()):
            raise ValueError(f"The environment variable {name} is not set.")
    if not (isinstance(value, str) and value.strip()):
        value, source = default_api_key(), API_KEY_ENV
    if not value:
        raise ValueError(
            f"No UnitySVC API key: set {API_KEY_ENV} (create a key at {WEBSITE}, Developer > "
            "API Keys), or api_key in the section."
        )
    value = value.strip()
    if not value.startswith(API_KEY_PREFIX):
        # never echo the value: it is a credential
        raise ValueError(f'The key in {source} is not a UnitySVC key ("{API_KEY_PREFIX}...").')
    return value, source


def optional_key(section: Mapping[str, Any], key_env: str = "") -> str | None:
    """The key a tool sends if it has one (for a request that also works without)."""
    try:
        return section_key(section, key_env)[0]
    except ValueError:
        return None


def llm_url(section: Mapping[str, Any]) -> str:
    """The llm service of an ``[ai.*]`` section: of its base_url, else of the gateway."""
    base_url = section.get("base_url")
    if not (isinstance(base_url, str) and base_url.strip()):
        base_url = gateway_url()
    base_url = base_url.strip().rstrip("/")
    # /ai has no model list: the tiers are the llm service's
    path = urlsplit(base_url).path
    if path in ("", AI_PATH):
        return base_url[: len(base_url) - len(path)] + LLM_PATH
    return base_url


def channel_gateway(section: Mapping[str, Any]) -> str:
    """The gateway of a ``[notification.*]`` section: its base_url, else UnitySVC's."""
    base_url = section.get("base_url")
    if isinstance(base_url, str) and base_url.strip():
        return base_url.strip().rstrip("/")
    return gateway_url()


def control_plane(gateway: str) -> str:
    """The customer API that goes with a gateway.

    UnitySVC's gateways are on svcpass.com and its APIs on unitysvc.com (api.svcpass.com and
    api.unitysvc.com, api.staging.svcpass.com and api.staging.unitysvc.com); for any other
    gateway, UNITYSVC_API_URL, else UnitySVC's own.
    """
    host = urlparse(gateway).hostname or ""
    if host == "svcpass.com" or host.endswith(".svcpass.com"):
        return f"https://{host.removesuffix('svcpass.com')}unitysvc.com/v1"
    return (os.environ.get(CONTROL_PLANE_ENV) or CONTROL_PLANE_URL).rstrip("/")


def get_json(url: str, key: str | None = None, params: Mapping[str, Any] | None = None) -> Any:
    """GET ``url`` (with the key, if any); raise with a message that never has the key."""
    headers = {"User-Agent": "aimm-unitysvc"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    try:
        response = requests.get(url, headers=headers, params=params, timeout=TIMEOUT)
    except requests.RequestException as e:
        raise RuntimeError(
            f"Cannot reach UnitySVC at {url}: {redact(str(e), key)[:200]}"
        ) from None
    if not response.ok:
        raise GatewayError(url, response, key)
    try:
        return response.json()
    except ValueError:
        raise RuntimeError(f"UnitySVC {url} did not return JSON.") from None


def about(text: Any) -> str:
    """The first sentence of a description, short."""
    text = str(text or "").replace("`", "").strip()
    first = text.split(". ")[0].rstrip(".")
    return first if len(first) <= ABOUT_LENGTH else first[: ABOUT_LENGTH - 3].rstrip() + "..."


# --- the tools ------------------------------------------------------------------------------


def list_models(section: Mapping[str, Any], match: str = "", key_env: str = "") -> Dict[str, Any]:
    """The tiers and models of the llm service (``GET /p/llm/models``)."""
    url = f"{llm_url(section)}/models"
    data = get_json(url, optional_key(section, key_env))
    items = data.get("data") if isinstance(data, Mapping) else None
    if not isinstance(items, list):
        raise RuntimeError(f"UnitySVC {url} returned no list of models.")
    models: List[Dict[str, Any]] = []
    for item in items:
        if not isinstance(item, Mapping) or not isinstance(item.get("id"), str):
            continue
        if match and match.lower() not in item["id"].lower():
            continue
        model: Dict[str, Any] = {"model": item["id"], "about": about(item.get("description"))}
        modalities = (item.get("architecture") or {}).get("input_modalities")
        if isinstance(modalities, list):
            model["images"] = "image" in modalities
        if isinstance(item.get("context_length"), int):
            model["context_length"] = item["context_length"]
        models.append(model)
    return {
        "models": models,
        "note": (
            "model is a capability tier (such as fast, balanced or premium: UnitySVC picks the "
            "model and fails over) or a model of the list (pinned). use_images needs a model "
            "with images true."
        ),
    }


def verify_key(section: Mapping[str, Any], key_env: str, gateway: str) -> Dict[str, Any]:
    """Whether UnitySVC accepts the key: a read of the account's enrollments."""
    key, source = section_key(section, key_env)
    url = f"{control_plane(gateway)}/enrollments/"
    try:
        get_json(url, key, {"limit": 1, "shared": "false"})
    except GatewayError as e:
        if e.status_code in (401, 403):
            raise RuntimeError(
                f"UnitySVC refused the key in {source}: {e}. Create a key at {WEBSITE} "
                "(Developer > API Keys)."
            ) from None
        raise
    return {"valid": True, "key": source}


def check_key(section: Mapping[str, Any], key_env: str = "") -> Dict[str, Any]:
    """``verify_key`` for an ``[ai.*]`` section (whose base_url is the llm service)."""
    return verify_key(section, key_env, llm_url(section))


def check_channel_key(section: Mapping[str, Any], key_env: str = "") -> Dict[str, Any]:
    """``verify_key`` for a ``[notification.*]`` section (whose base_url is the gateway)."""
    return verify_key(section, key_env, channel_gateway(section))


def catalog_services(api: str, search: str) -> List[Dict[str, Any]]:
    """The public services that deliver messages, whose name matches ``search``."""
    url = f"{api}/groups/{CATALOG_GROUP}/services"
    found: List[Dict[str, Any]] = []
    cursor = None
    for _ in range(MAX_PAGES):
        params: Dict[str, Any] = {"limit": 100}
        if search:
            params["search"] = search
        if cursor:
            params["cursor"] = cursor
        data = get_json(url, None, params)
        if not isinstance(data, Mapping):
            raise RuntimeError(f"UnitySVC {url} returned no list of services.")
        for item in data.get("data") or []:
            if (
                isinstance(item, Mapping)
                and item.get("service_type") == NOTIFICATION_TYPE
                and isinstance(item.get("name"), str)
            ):
                found.append({"service": item["name"], "name": item.get("display_name") or ""})
        cursor = data.get("next_cursor")
        if not data.get("has_more") or not cursor:
            break
    return found


def enrolled_services(api: str, key: str, search: str) -> List[Dict[str, Any]]:
    """The user's enrollments in services that deliver messages, as ``e/<CODE>`` paths."""
    found: List[Dict[str, Any]] = []
    seen = set()
    for shared in ("false", "true"):  # personal, then the team's
        data = get_json(
            f"{api}/enrollments/",
            key,
            {"limit": 100, "include_service_details": "true", "shared": shared},
        )
        for item in (data.get("data") if isinstance(data, Mapping) else None) or []:
            if not isinstance(item, Mapping) or not item.get("code") or item["code"] in seen:
                continue
            service = item.get("service")
            if not isinstance(service, Mapping):
                service = {}
            kind = service.get("service_type")
            name = str(service.get("name") or "")
            label = str(service.get("display_name") or "")
            if kind not in (None, NOTIFICATION_TYPE):
                continue
            if search and search.lower() not in f"{name} {label}".lower():
                continue
            seen.add(item["code"])
            found.append(
                {
                    "service": f"e/{item['code']}",
                    "enrolls": name,
                    "status": item.get("status"),
                    "shared": shared == "true",
                }
            )
    return found


def find_service(
    section: Mapping[str, Any], search: str = "", key_env: str = ""
) -> Dict[str, Any]:
    """The services that can deliver the messages, and the user's enrollments in them."""
    search = search.strip()
    api = control_plane(channel_gateway(section))
    result: Dict[str, Any] = {"services": catalog_services(api, search)}
    key = optional_key(section, key_env)
    if key is None:
        result["enrollments"] = f"unknown: no UnitySVC key in the section or {API_KEY_ENV}"
    else:
        try:
            result["enrollments"] = enrolled_services(api, key, search)
        except (GatewayError, RuntimeError) as e:
            result["enrollments"] = f"unknown: {e}"
    result["note"] = (
        "service is a service path such as labs/msg-to-discord, or e/<CODE> for one "
        "enrollment. Most delivery services need an enrollment first (e.g. with the Discord "
        f"webhook), which the user makes at {WEBSITE}. Leave service unset for notify, the "
        "default: the UnitySVC inbox and the destination in the user's UnitySVC preferences."
    )
    return result


# --- what the provider classes give the chat --------------------------------------------------


def ai_tools() -> List[Dict[str, Any]]:
    """The tools of an ``[ai.*]`` section."""
    return [
        {
            "name": "list_models",
            "help": (
                "The capability tiers and models of UnitySVC's llm service, for the model "
                "option, with whether each takes images."
            ),
            "args": {"match": "(optional) part of a model name", "key_env": KEY_ENV_HELP},
            "run": list_models,
        },
        {
            "name": "check_key",
            "help": "Whether UnitySVC accepts the section's API key (a read, nothing is sent).",
            "args": {"key_env": KEY_ENV_HELP},
            "run": check_key,
        },
    ]


def notification_tools() -> List[Dict[str, Any]]:
    """The tools of a ``[notification.*]`` section."""
    return [
        {
            "name": "find_service",
            "help": (
                "The UnitySVC services that deliver messages (Discord, Telegram, Slack, ntfy, "
                "email, ...), and the user's enrollments in them, for the service option."
            ),
            "args": {
                "search": "(optional) part of a service name, e.g. discord",
                "key_env": KEY_ENV_HELP,
            },
            "run": find_service,
        },
        {
            # not check_key: that is the AI section's, and both are tools of "unitysvc"
            "name": "check_channel_key",
            "help": "Whether UnitySVC accepts the section's API key (a read, nothing is sent).",
            "args": {"key_env": KEY_ENV_HELP},
            "run": check_channel_key,
        },
    ]


def key_playbook(tool: str) -> str:
    """How to set the key, and the tool that checks it."""
    return (
        f"The key is a UnitySVC API key (svcpass_...): the user creates one at {WEBSITE} "
        f"(Developer > API Keys) and sets it as the environment variable {API_KEY_ENV}, which "
        "every UnitySVC section reads by default. A section's api_key, or api_key in the "
        "[unitysvc] table (one key for every UnitySVC section), is only a reference such as "
        '"${MY_KEY}"; give that variable to the tools as key_env. '
        f"unitysvc.{tool} tells whether UnitySVC accepts the key."
    )


AI_PLAYBOOK = (
    "A UnitySVC section needs no option: without model it uses the AI chosen on the user's "
    "UnitySVC profile, which is the platform's balanced tier unless they picked another "
    "service there, such as an OpenAI or Anthropic model with their own key (stored under "
    "Developer > Secrets). Set model only to override that with a tier of UnitySVC's llm "
    "service (balanced, fast, premium, coding); unitysvc.list_models lists the tiers and "
    "models and which take images. For use_images, the chosen model must take images: of "
    "the tiers only balanced does.\n\n" + key_playbook("check_key")
)

NOTIFICATION_PLAYBOOK = (
    "A UnitySVC channel needs no option: the default service, notify, delivers to the "
    "UnitySVC inbox and to the destination in the user's UnitySVC notification preferences "
    "(set at unitysvc.com, e.g. Discord or email). To deliver somewhere else only, set service "
    "to a delivery service: unitysvc.find_service lists them (e.g. labs/msg-to-discord) and "
    "the user's enrollments in them (e/<CODE>). Most need an enrollment the user makes at "
    "unitysvc.com first (with the webhook or token of the destination), not in aimm.\n\n"
    + key_playbook("check_channel_key")
)
