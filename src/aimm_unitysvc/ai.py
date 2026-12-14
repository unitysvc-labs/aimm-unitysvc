"""UnitySVC AI: the ``llm`` platform service, through its OpenAI-compatible endpoint.

``model`` selects a capability tier (``balanced`` by default; e.g. ``fast`` or ``premium``),
and UnitySVC picks the model and provider behind it, failing over when one is down.
"""

from dataclasses import dataclass
from typing import Any, ClassVar, Dict, List, Mapping, Sequence, Type
from urllib.parse import urlsplit

import requests  # type: ignore
from aimm_core.ai import AIBackend, AIConfig, ListingImage
from aimm_core.utils import hilight

from .gateway import (
    API_KEY_ENV,
    PROJECT_URL,
    GatewayError,
    SharedSection,
    default_api_key,
    gateway_url,
    shared_settings,
)

# /ai answers with the AI the user chose on their UnitySVC profile (the platform's balanced
# tier if they chose none), whatever model is asked
AI_PATH = "/ai"
# the path of the llm platform service on the gateway, for a section that names a tier
LLM_PATH = "/p/llm"
DEFAULT_TIER = "balanced"
# seconds a request may take when the section sets no timeout
DEFAULT_TIMEOUT = 120


@dataclass
class UnitySVCAIConfig(AIConfig):
    """An ``[ai.*]`` section of UnitySVC: its key is UNITYSVC_API_KEY unless it sets api_key."""

    api_key_env: ClassVar[str | None] = API_KEY_ENV
    requires_api_key: ClassVar[bool] = True

    # how closely the model looks at the listing's photo (OpenAI's image detail)
    image_detail: str = "low"

    def handle_image_detail(self: "UnitySVCAIConfig") -> None:
        if self.image_detail not in {"low", "high", "original", "auto"}:
            raise ValueError("image_detail must be low, high, original, or auto.")


class UnitySVCBackend(SharedSection, AIBackend):
    """UnitySVC's AI: the user's own choice (``/ai``), or a tier of the ``llm`` service."""

    display_name = "UnitySVC"
    # `use_images = 3` sends up to three photos: one image_url part for each
    multiple_images = True
    type_description = (
        "UnitySVC's AI gateway: choose a capability tier, UnitySVC picks the model and fails over"
    )
    config_class = UnitySVCAIConfig
    default_model = DEFAULT_TIER
    config: UnitySVCAIConfig

    @classmethod
    def starter_config(cls: Type["UnitySVCBackend"], provider: str = "unitysvc") -> str:
        return f'[ai.{provider or "unitysvc"}]\n# api_key = "${{{API_KEY_ENV}}}"\n# model = "{DEFAULT_TIER}"\n'

    @classmethod
    def section_defaults(
        cls: Type["UnitySVCBackend"], name: str, owned: Mapping[str, Any]
    ) -> Dict[str, Any]:
        """The key and the gateway of ``[unitysvc]``."""
        shared = shared_settings(owned)
        defaults: Dict[str, Any] = {}
        if "api_key" in shared:
            defaults["api_key"] = shared["api_key"]
        if "base_url" in shared:
            defaults["base_url"] = shared["base_url"]
        return defaults

    @classmethod
    def configure_context(cls: Type["UnitySVCBackend"], provider: str) -> str | None:
        """What the customer's profile says, for aimm's configure chat (optional).

        Only with ``UNITYSVC_API_KEY``, and only what the customer granted and filled in.
        """
        api_key = default_api_key()
        if api_key is None:
            return None
        from .me import profile_context

        return profile_context(api_key, gateway_url())

    @classmethod
    def option_help(cls: Type["UnitySVCBackend"]) -> Dict[str, Any]:
        return {
            "model": (
                "Leave unset to use the AI chosen on the UnitySVC profile (the platform's "
                "balanced tier by default, or the user's own provider key). Else a UnitySVC "
                "capability tier: UnitySVC picks the model. Of the tiers, balanced reads photos; "
                "fast and premium are text only."
            ),
            "api_key": f"The UnitySVC API key; by default the environment variable {API_KEY_ENV}.",
        }

    @classmethod
    def configure_tools(cls: Type["UnitySVCBackend"], provider: str) -> List[Dict[str, Any]]:
        """The tools of aimm's configure chat: list the models, check the key."""
        from .configure import ai_tools

        return ai_tools()

    @classmethod
    def playbook(cls: Type["UnitySVCBackend"], kind: str) -> str:
        """How to set up a UnitySVC ``[ai.*]`` section, for aimm's configure chat."""
        from .configure import AI_PLAYBOOK

        return AI_PLAYBOOK if kind == "ai" else ""

    @property
    def url(self: "UnitySVCBackend") -> str:
        """The chat completions endpoint.

        A base_url with a path names the service itself. Without one (or with none at all)
        a section that sets a model asks the llm service, and one that does not asks /ai.
        """
        base_url = (self.config.base_url or gateway_url()).rstrip("/")
        if not urlsplit(base_url).path:
            base_url += LLM_PATH if self.config.model else AI_PATH
        return f"{base_url}/chat/completions"

    def connect(self: "UnitySVCBackend") -> None:
        if self.client is None:
            session = requests.Session()
            session.headers.update(
                {
                    "Authorization": f"Bearer {self.config.api_key}",
                    "X-Title": "AI Marketplace Monitor",
                    "HTTP-Referer": PROJECT_URL,
                }
            )
            self.client = session
            if self.logger:
                self.logger.info(f"""{hilight("[AI]", "name")} {self.config.name} connected.""")

    def complete(
        self: "UnitySVCBackend",
        system: str,
        prompt: str,
        image: ListingImage | None = None,
        timeout: float | None = None,
        images: Sequence[ListingImage] = (),
    ) -> str:
        content: str | List[Dict[str, Any]] = prompt
        if image is not None:
            content = [
                {"type": "text", "text": prompt},
                *(
                    {
                        "type": "image_url",
                        "image_url": {"url": x.data_url, "detail": self.config.image_detail},
                    }
                    for x in (image, *images)
                ),
            ]
        response = self.client.post(
            self.url,
            json={
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": content},
                ],
                "stream": False,
            },
            timeout=timeout or DEFAULT_TIMEOUT,
        )
        if not response.ok:
            raise GatewayError(self.url, response, self.config.api_key)
        data = response.json()
        usage = data.get("usage") or {}
        sent, received = usage.get("prompt_tokens"), usage.get("completion_tokens")
        if isinstance(sent, int) and isinstance(received, int):
            self.last_usage = (sent, received)
        try:
            return data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError):
            raise RuntimeError(f"UnitySVC {self.url} returned no answer") from None
