"""Guards against committing the API token or raw data."""

import subprocess
from pathlib import Path

import pytest

import reuma

ROOT = Path(__file__).resolve().parents[1]


def test_package_is_installed_from_this_repo():
    assert Path(reuma.__file__).is_relative_to(ROOT / "src")


@pytest.mark.parametrize("path", [".env", "data/raw/load.xml", "data/cache/weather.json"])
def test_private_paths_are_git_ignored(path):
    result = subprocess.run(["git", "check-ignore", "--quiet", path], cwd=ROOT, check=False)
    assert result.returncode == 0


def test_env_example_holds_no_token():
    assert (ROOT / ".env.example").read_text() == "ENTSOE_API_TOKEN=\n"
