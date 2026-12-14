"""Write the configuration of the container, in /data: aimm set up for UnitySVC.

- ``config.toml``: the UnitySVC sections, and the marketplaces the environment sets up. The
  image writes it at every start and makes it read-only.
- ``aimm.toml``: the user's own file, laid over it (``aimm --config``), written once. The web
  UI and the configure chat edit it, and aimm keeps the account ``aimm``'s database, log and
  Facebook login under that name.

A ``config.toml`` of an earlier image was the user's file: it becomes ``aimm.toml``.
"""

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, Mapping

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

BASE = "config.toml"
MINE = "aimm.toml"
# the first line of the config.toml this script writes
MANAGED = "# Written by the image at every start: put your settings in aimm.toml."

UNITYSVC = """\
# AI ratings and digests, by UnitySVC (UNITYSVC_API_KEY): the AI chosen on your UnitySVC
# profile (by default the platform's balanced model)
[ai.unitysvc]

# alerts in your UnitySVC inbox, and wherever your notification preferences send them
[notification.unitysvc]

# alerts by email, with photos, to your UnitySVC account's address
[email.unitysvc]
"""

EBAY = """\
[marketplace.ebay]
app_id = "${EBAY_APP_ID}"
cert_id = "${EBAY_CERT_ID}"
"""

YOURS = """\
# Your settings: what to look for, and whatever you add or change. This file is laid over
# config.toml, which has the UnitySVC sections and cannot be edited.
# ${NAME} reads the environment variable NAME.

# To change a section of config.toml, repeat its header here with the option, for example:
# [email.unitysvc]
# enabled = false       # no alerts by email
# digest_at = "08:00"   # or: the daily digest by email
# [ai.unitysvc]
# model = "balanced"    # a UnitySVC tier instead of your profile's AI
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


def _ebay_ready(environ: Mapping[str, str]) -> bool:
    return bool(environ.get("EBAY_APP_ID") and environ.get("EBAY_CERT_ID"))


def _facebook_ready(environ: Mapping[str, str]) -> bool:
    # a login is optional (aimm-facebook 0.1.3): without one aimm searches Facebook as a visitor,
    # so a given username or password is only what asks for the section
    return bool(environ.get("FACEBOOK_USERNAME") or environ.get("FACEBOOK_PASSWORD"))


def _facebook_section(city: str | None) -> str:
    # the place to search is each item's (aimm asks for one per item), so it is not required here;
    # a TOML basic string is written as a JSON string is
    return "[marketplace.facebook]\n" + (f"search_city = {json.dumps(city)}\n" if city else "")


def base_config(environ: Mapping[str, str], facebook: bool) -> str:
    """config.toml: the UnitySVC sections, and the marketplaces whose settings are given."""
    parts = [f"{MANAGED}\n", UNITYSVC]
    if _ebay_ready(environ):
        parts.append(EBAY)
    if facebook and _facebook_ready(environ):
        parts.append(_facebook_section(environ.get("FACEBOOK_SEARCH_CITY")))
    return "\n".join(parts)


def user_config(environ: Mapping[str, str], facebook: bool) -> str:
    """The first aimm.toml: comments only, with how to add what config.toml does not have."""
    parts = [YOURS]
    if not _ebay_ready(environ):
        parts.append(
            commented(
                EBAY,
                "eBay: uncomment and write your keys here (or set EBAY_APP_ID and EBAY_CERT_ID)",
            )
        )
    if facebook and not _facebook_ready(environ):
        why = (
            "Facebook Marketplace: uncomment it, and set search_city here or in each item (the code\n"
            "# after /marketplace/ in a Marketplace URL). Give FACEBOOK_USERNAME and FACEBOOK_PASSWORD to have\n"
            "# aimm log in; without them it searches without logging in (fewer listings, no seller details)"
        )
        city = environ.get("FACEBOOK_SEARCH_CITY") or "houston"
        parts.append(commented(_facebook_section(city), why))
    parts.append(ITEM)
    return "\n".join(parts)


def adopted(old: str, base: str) -> str:
    """An earlier image's config.toml as the user's file.

    A section of the new config.toml that it did not have is turned off, so that the upgrade
    neither sends what was not sent before nor searches where it did not.
    """
    try:
        data: Dict[str, Any] = tomllib.loads(old)
    except tomllib.TOMLDecodeError:
        return old  # aimm reports the error, and the user fixes it in the web UI
    off = [
        f"[{kind}.{name}]\nenabled = false\n"
        for kind, sections in tomllib.loads(base).items()
        for name in sections
        if name not in data.get(kind, {})
    ]
    if not off:
        return old
    note = "# config.toml now has these; they are off, as you did not have them\n"
    return old.rstrip("\n") + "\n\n" + note + "\n".join(off)


def _write(path: Path, text: str, mode: int) -> None:
    """Replace ``path`` whole, even if it is read-only."""
    new = path.with_name(f".{path.name}.new")
    new.unlink(missing_ok=True)
    new.write_text(text, encoding="utf-8")
    new.chmod(mode)
    os.replace(new, path)


def write_configs(home: Path, environ: Mapping[str, str], facebook: bool) -> None:
    base_path, mine = home / BASE, home / MINE
    base = base_config(environ, facebook)
    if not mine.exists():
        old = base_path.read_text(encoding="utf-8") if base_path.exists() else ""
        if old and not old.startswith(MANAGED):
            _write(mine, adopted(old, base), 0o600)
            print(f"aimm: your settings moved from {base_path} to {mine}")
        else:
            _write(mine, user_config(environ, facebook), 0o600)
            print(f"aimm: wrote a starter file to {mine}")
    # the Facebook login saved before there were accounts
    session = home / "facebook-session.json"
    if session.exists() and not (home / f"aimm-{session.name}").exists():
        session.rename(home / f"aimm-{session.name}")
    _write(base_path, base, 0o444)


def main() -> None:
    try:
        import aimm_facebook  # noqa: F401

        facebook = True
    except ImportError:
        facebook = False
    write_configs(Path(os.environ.get("AIMM_HOME", "/data")), os.environ, facebook)


if __name__ == "__main__":
    main()
