"""UnitySVC for AI Marketplace Monitor: AI, notifications and email through UnitySVC.

- ``[ai.<name>]`` with provider ``unitysvc``: ``UnitySVCBackend``;
- ``[notification.<name>]`` with type ``unitysvc``: ``UnitySVCNotificationConfig``. The default
  ``notify`` service delivers to the UnitySVC inbox and to the destinations saved in the user's
  UnitySVC preferences, email among them.
- ``[email.unitysvc]``: ``UnitySVCEmailConfig``, email to the account's own address through
  UnitySVC's ``email`` service.

All use the UnitySVC API key of the config's ``[unitysvc]`` table, else the one in
UNITYSVC_API_KEY, unless a section sets its own.
"""

from .ai import UnitySVCAIConfig, UnitySVCBackend
from .mail import UnitySVCEmailConfig
from .notify import UnitySVCNotificationConfig

__all__ = [
    "UnitySVCAIConfig",
    "UnitySVCBackend",
    "UnitySVCEmailConfig",
    "UnitySVCNotificationConfig",
]
