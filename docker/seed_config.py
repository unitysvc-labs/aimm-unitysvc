"""Write the first /data/config.toml of the container: aimm set up for UnitySVC.

An existing file is never touched: it is the user's, edited in the web UI.
"""

import json
import os
from pathlib import Path
from typing import Mapping

HEADER = """\
# AI Marketplace Monitor with UnitySVC. Edit it here or in the web UI.
# ${NAME} reads the environment variable NAME (.env of the compose file).

# AI ratings and digests, by UnitySVC (UNITYSVC_API_KEY): the AI chosen on your UnitySVC
# profile (by default the platform's balanced model)
[ai.unitysvc]
# model = "balanced"   # instead, a UnitySVC tier; balanced is the one that reads photos

# alerts in your UnitySVC inbox, and wherever your notification preferences send them
[notification.unitysvc]

# alerts and the daily digest by email, with photos, to your UnitySVC account's address
[email.unitysvc]
# digest_at = "08:00"

# who is notified (aimm needs one); without notify_with, by every notification section
[user]
"""

EBAY = """\
[marketplace.ebay]
app_id = "${EBAY_APP_ID}"
cert_id = "${EBAY_CERT_ID}"
# search_city = "77002"   # a postal code; without one, the whole country
"""

ITEM = """\
# What to look for, for example:
# [item.bike]
# search_phrases = "road bike"
# max_price = 300
# description = "A carbon road bike, 54-56 cm frame"
"""


def commented(block: str, why: str) -> str:
    lines = (x if x.startswith("#") else f"# {x}" for x in block.splitlines())
    return "\n".join([f"# {why}", *lines]) + "\n"


def starter_config(environ: Mapping[str, str], facebook: bool) -> str:
    parts = [HEADER]
    if environ.get("EBAY_APP_ID") and environ.get("EBAY_CERT_ID"):
        parts.append(EBAY)
    else:
        parts.append(
            commented(
                EBAY,
                "eBay: uncomment, with EBAY_APP_ID and EBAY_CERT_ID set or your keys written here",
            )
        )
    if facebook:
        city = environ.get("FACEBOOK_SEARCH_CITY", "")
        # a TOML basic string is written as a JSON string is
        section = f"[marketplace.facebook]\nsearch_city = {json.dumps(city or 'houston')}\n"
        # aimm rejects the whole config if the section has no login
        ready = city and environ.get("FACEBOOK_USERNAME") and environ.get("FACEBOOK_PASSWORD")
        why = (
            "Facebook Marketplace: uncomment, set search_city (the code after /marketplace/ in\n"
            "# its URL), and set FACEBOOK_USERNAME and FACEBOOK_PASSWORD or add username and password"
        )
        parts.append(section if ready else commented(section, why))
    parts.append(ITEM)
    return "\n".join(parts)


def main() -> None:
    path = Path(os.environ.get("AIMM_HOME", "/data")) / "config.toml"
    if path.exists():
        return
    try:
        import aimm_facebook  # noqa: F401

        facebook = True
    except ImportError:
        facebook = False
    path.write_text(starter_config(os.environ, facebook), encoding="utf-8")
    print(f"aimm: wrote a starter config to {path}")


if __name__ == "__main__":
    main()
