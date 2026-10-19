"""UnitySVC for AI Marketplace Monitor: AI, notifications and email through UnitySVC.

- ``[ai.<name>]`` with provider ``unitysvc``: ``UnitySVCBackend``;
- ``[notification.<name>]`` with type ``unitysvc``: ``UnitySVCNotificationConfig``;
- ``[email.<name>]`` with provider ``unitysvc``: ``UnitySVCEmailPreset``.

All three use the UnitySVC API key of the config's ``[unitysvc]`` table, else the one in
UNITYSVC_API_KEY, unless a section sets its own.
"""

from .ai import UnitySVCAIConfig, UnitySVCBackend
from .mail import UnitySVCEmailPreset
from .notify import UnitySVCNotificationConfig

__all__ = [
    "UnitySVCAIConfig",
    "UnitySVCBackend",
    "UnitySVCEmailPreset",
    "UnitySVCNotificationConfig",
]
