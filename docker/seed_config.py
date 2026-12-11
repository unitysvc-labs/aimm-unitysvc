"""Write the configuration of the container, in /data: aimm set up for UnitySVC.

- ``config.toml``: the UnitySVC sections. The image writes it at every start and makes it
  read-only.
- ``aimm.toml``: the user's own file, laid over it (``aimm --config``), written once. It starts
  with the eBay and Facebook Marketplace sections, empty: the plugins read EBAY_APP_ID,
  EBAY_CERT_ID, FACEBOOK_USERNAME and FACEBOOK_PASSWORD from the environment, and a user who
  does not use one deletes its section. The web UI and the configure chat edit it, and aimm
  keeps the account ``aimm``'s database, log and Facebook login under that name.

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

MARKETPLACES = """\
# The marketplaces to search. aimm reads the eBay keys (EBAY_APP_ID, EBAY_CERT_ID) and the
# Facebook login (FACEBOOK_USERNAME, FACEBOOK_PASSWORD) from the environment; delete the
# section of one you do not use. Without a Facebook login you log in yourself, on the web UI's
# Browser page.
[marketplace.ebay]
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


def base_config() -> str:
    """config.toml: the UnitySVC sections."""
    return "\n".join([f"{MANAGED}\n", UNITYSVC])


def user_config(environ: Mapping[str, str], facebook: bool) -> str:
    """The first aimm.toml: the marketplaces, empty, and how to say what to look for."""
    parts = [YOURS, MARKETPLACES]
    if facebook:
        city = environ.get("FACEBOOK_SEARCH_CITY")
        # a TOML basic string is written as a JSON string is
        parts.append(
            "[marketplace.facebook]\n" + (f"search_city = {json.dumps(city)}\n" if city else "")
        )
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
    base = base_config()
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
