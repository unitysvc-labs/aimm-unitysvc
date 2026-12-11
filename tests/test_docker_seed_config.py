"""The config files of the Docker image (docker/seed_config.py): config.toml, which the image
writes at every start, and aimm.toml, the user's own over it."""

import importlib.util
import stat
import sys
from pathlib import Path
from typing import Any, Dict

import pytest
from aimm_core.config import Config, over_system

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
FACEBOOK_LOGIN = {"FACEBOOK_USERNAME": "u", "FACEBOOK_PASSWORD": "p"}
FACEBOOK = {"FACEBOOK_SEARCH_CITY": "austin", **FACEBOOK_LOGIN}
UNITYSVC = {"ai", "notification", "email"}

# as 0.1.1 wrote it, and a user filled it in
OLD = """\
[ai.unitysvc]
model = "balanced"

[notification.unitysvc]

[user]

[item.bike]
search_phrases = "road bike"
"""


def base() -> Dict[str, Any]:
    return tomllib.loads(seed_config.base_config())


def mine(environ: Dict[str, str], facebook: bool = True) -> Dict[str, Any]:
    return tomllib.loads(seed_config.user_config(environ, facebook))


def test_the_base_has_only_unitysvc() -> None:
    assert set(base()) == UNITYSVC


def test_the_users_first_file_has_empty_marketplaces() -> None:
    # the plugins read the keys and the login from the environment themselves, and the user
    # deletes the section of a marketplace they do not use
    assert mine({}) == {"marketplace": {"ebay": {}, "facebook": {}}}
    assert mine({**EBAY, **FACEBOOK_LOGIN}) == mine({})


def test_a_search_city_is_written_when_given() -> None:
    assert mine(FACEBOOK)["marketplace"]["facebook"] == {"search_city": "austin"}
    assert mine({"FACEBOOK_SEARCH_CITY": ""})["marketplace"]["facebook"] == {}


def test_image_without_facebook() -> None:
    assert mine(FACEBOOK, facebook=False) == {"marketplace": {"ebay": {}}}


def test_the_first_start_writes_both(tmp_path: Path) -> None:
    seed_config.write_configs(tmp_path, {}, facebook=True)
    config, yours = tmp_path / "config.toml", tmp_path / "aimm.toml"
    assert set(tomllib.loads(config.read_text())) == UNITYSVC
    assert set(tomllib.loads(yours.read_text())["marketplace"]) == {"ebay", "facebook"}
    # read-only, so that aimm's tools do not offer to edit what the next start replaces
    assert not config.stat().st_mode & stat.S_IWUSR
    assert yours.stat().st_mode & stat.S_IWUSR


def test_every_start_writes_config_toml_and_keeps_yours(tmp_path: Path) -> None:
    seed_config.write_configs(tmp_path, {}, facebook=True)
    (tmp_path / "aimm.toml").write_text('[item.tv]\nsearch_phrases = "tv"\n')
    seed_config.write_configs(tmp_path, EBAY, facebook=True)
    assert set(tomllib.loads((tmp_path / "config.toml").read_text())) == UNITYSVC
    assert (tmp_path / "aimm.toml").read_text() == '[item.tv]\nsearch_phrases = "tv"\n'


def test_an_older_config_becomes_your_file(tmp_path: Path) -> None:
    (tmp_path / "config.toml").write_text(OLD)
    (tmp_path / "facebook-session.json").write_text("{}")
    seed_config.write_configs(tmp_path, EBAY, facebook=True)
    mine = (tmp_path / "aimm.toml").read_text()
    assert mine.startswith(OLD)
    # what you did not have stays off: no email, and no marketplace you had taken out
    data = tomllib.loads(mine)
    assert data["email"]["unitysvc"] == {"enabled": False}
    assert "marketplace" not in data
    assert "enabled" not in data["ai"]["unitysvc"]
    assert "enabled" not in data["notification"]["unitysvc"]
    assert (tmp_path / "config.toml").read_text().startswith(seed_config.MANAGED)
    # the saved login goes with the account (aimm.toml is the account "aimm", whose database
    # is aimm.db, as before)
    assert (tmp_path / "aimm-facebook-session.json").read_text() == "{}"
    # a second start moves nothing
    seed_config.write_configs(tmp_path, EBAY, facebook=True)
    assert (tmp_path / "aimm.toml").read_text() == mine


def test_an_older_config_that_cannot_be_read_is_moved_as_it_is(tmp_path: Path) -> None:
    (tmp_path / "config.toml").write_text("[item.bike\n")
    seed_config.write_configs(tmp_path, {}, facebook=True)
    assert (tmp_path / "aimm.toml").read_text() == "[item.bike\n"


def test_the_two_files_make_a_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNITYSVC_API_KEY", "svcpass_test")
    (tmp_path / "config.toml").write_text(OLD + '[marketplace.ebay]\napp_id="a"\ncert_id="c"\n')
    seed_config.write_configs(tmp_path, {}, facebook=False)
    config = Config.from_dict(
        over_system(
            tomllib.loads((tmp_path / "config.toml").read_text()),
            tomllib.loads((tmp_path / "aimm.toml").read_text()),
        ),
        account="aimm",
    )
    assert [c.name for c in config.users["aimm"].channels()] == ["unitysvc"]


def test_the_first_file_makes_a_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # the empty marketplaces load without keys or a login: aimm reads them from the environment
    monkeypatch.setenv("UNITYSVC_API_KEY", "svcpass_test")
    seed_config.write_configs(tmp_path, {}, facebook=True)
    with (tmp_path / "aimm.toml").open("a") as f:
        f.write('[item.bike]\nsearch_phrases = "bike"\nsearch_city = "77002"\n')
    config = Config.from_dict(
        over_system(
            tomllib.loads((tmp_path / "config.toml").read_text()),
            tomllib.loads((tmp_path / "aimm.toml").read_text()),
        ),
        account="aimm",
    )
    assert set(config.marketplace) == {"ebay", "facebook"}
