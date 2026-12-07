"""The starter config of the Docker image (docker/seed_config.py)."""

import importlib.util
import sys
from pathlib import Path
from typing import Any, Dict

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

PATH = Path(__file__).resolve().parents[1] / "docker" / "seed_config.py"
SPEC = importlib.util.spec_from_file_location("seed_config", PATH)
assert SPEC is not None and SPEC.loader is not None
seed_config = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(seed_config)

EBAY = {"EBAY_APP_ID": "a", "EBAY_CERT_ID": "c"}
FACEBOOK = {"FACEBOOK_SEARCH_CITY": "austin", "FACEBOOK_USERNAME": "u", "FACEBOOK_PASSWORD": "p"}


def parsed(environ: Dict[str, str], facebook: bool = True) -> Dict[str, Any]:
    return tomllib.loads(seed_config.starter_config(environ, facebook))


def test_without_keys_only_unitysvc_and_the_user() -> None:
    assert set(parsed({})) == {"ai", "notification", "email", "user"}


def test_marketplaces_whose_settings_are_given() -> None:
    marketplaces = parsed({**EBAY, **FACEBOOK})["marketplace"]
    assert set(marketplaces) == {"ebay", "facebook"}
    assert marketplaces["facebook"]["search_city"] == "austin"
    # the secrets stay in the environment
    assert marketplaces["ebay"]["cert_id"] == "${EBAY_CERT_ID}"


def test_facebook_needs_its_login_too() -> None:
    # aimm rejects the whole config for a Facebook section without a login
    assert "marketplace" not in parsed({"FACEBOOK_SEARCH_CITY": "austin"})


def test_image_without_facebook() -> None:
    assert "facebook" not in seed_config.starter_config(FACEBOOK, facebook=False).lower()
