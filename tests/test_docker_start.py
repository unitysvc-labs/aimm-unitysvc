"""The start script of the Docker image (docker/aimm-start.sh)."""

import subprocess
from pathlib import Path
from typing import Dict

SCRIPT = Path(__file__).resolve().parents[1] / "docker" / "aimm-start.sh"
OPTIONAL = ("EBAY_APP_ID", "EBAY_CERT_ID")


def variables_after_start(environ: Dict[str, str]) -> Dict[str, str]:
    """The variables aimm would get: the script up to where it needs the image's files."""
    head = SCRIPT.read_text().split("/opt/aimm/bin/python")[0]
    out = subprocess.run(
        ["sh", "-c", head + "env"], env=environ, capture_output=True, text=True, check=True
    )
    return dict(line.split("=", 1) for line in out.stdout.splitlines() if "=" in line)


def test_none_means_not_set() -> None:
    got = variables_after_start(dict.fromkeys(OPTIONAL, "none"))
    assert not set(OPTIONAL) & set(got)


def test_given_values_are_kept() -> None:
    given = {name: f"value of {name}" for name in OPTIONAL}
    got = variables_after_start(given)
    assert {name: got.get(name) for name in OPTIONAL} == given


WEBUI = {"AIMM_WEBUI_USERNAME": "someone", "AIMM_WEBUI_PASSWORD": "else"}


def test_web_ui_sign_in_variables_reach_aimm() -> None:
    # the web UI reads them itself, and the image adds none of its own
    got = variables_after_start(WEBUI)
    assert {name: got.get(name) for name in WEBUI} == WEBUI
    assert not {name for name in variables_after_start({}) if name.startswith("AIMM_WEBUI")}


def test_facebook_variables_are_left_alone() -> None:
    # aimm does not log in to Facebook: nothing is made of a username or password
    given = {"FACEBOOK_USERNAME": "u", "FACEBOOK_PASSWORD": "none"}
    got = variables_after_start(given)
    assert {name: got.get(name) for name in given} == given
    assert not set(WEBUI) & set(got)


WRAPPER = SCRIPT.with_name("aimm-wrapper.sh")


def run_wrapper(tmp_path: Path, *args: str) -> list:
    """The arguments the real aimm gets: the wrapper, with a stand-in that prints them."""
    (tmp_path / "aimm").write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
    (tmp_path / "aimm").chmod(0o755)
    script = WRAPPER.read_text().replace("/opt/aimm/bin", str(tmp_path))
    (tmp_path / "wrapper").mkdir(exist_ok=True)
    (tmp_path / "wrapper" / "aimm").write_text(script)
    out = subprocess.run(
        ["sh", str(tmp_path / "wrapper" / "aimm"), *args],
        env={"AIMM_HOME": "/data", "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
        check=True,
    )
    return out.stdout.splitlines()


def test_commands_use_your_file(tmp_path: Path) -> None:
    assert run_wrapper(tmp_path, "configure") == ["configure", "--config", "/data/aimm.toml"]
    assert run_wrapper(tmp_path, "check", "URL", "--notify") == [
        "check",
        "--config",
        "/data/aimm.toml",
        "URL",
        "--notify",
    ]


def test_a_file_you_name_and_other_commands_are_left_alone(tmp_path: Path) -> None:
    assert run_wrapper(tmp_path, "run", "--config", "x.toml") == ["run", "--config", "x.toml"]
    assert run_wrapper(tmp_path, "run", "-r", "x.toml") == ["run", "-r", "x.toml"]
    assert run_wrapper(tmp_path, "--version") == ["--version"]


def test_aimm_in_the_image_is_the_wrapper() -> None:
    # the wrapper's folder is on PATH before the installation's, or it never runs
    dockerfile = SCRIPT.with_name("Dockerfile").read_text()
    assert "aimm-wrapper.sh /opt/aimm-wrapper/aimm\n" in dockerfile
    assert "ENV PATH=/opt/aimm-wrapper:$PATH\n" in dockerfile
