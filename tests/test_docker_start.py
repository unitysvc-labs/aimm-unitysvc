"""The start script of the Docker image (docker/aimm-start.sh)."""

import subprocess
from pathlib import Path
from typing import Dict

SCRIPT = Path(__file__).resolve().parents[1] / "docker" / "aimm-start.sh"
OPTIONAL = ("EBAY_APP_ID", "EBAY_CERT_ID", "FACEBOOK_USERNAME", "FACEBOOK_PASSWORD")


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
