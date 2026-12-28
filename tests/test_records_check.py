import subprocess
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "scripts" / "check_records.sh"


def git(folder, *words):
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
    subprocess.run(["git", *identity, *words], cwd=folder, check=True, capture_output=True)


def check(folder):
    return subprocess.run([SCRIPT, "HEAD~1", "HEAD"], cwd=folder, capture_output=True).returncode


def test_adding_is_allowed_but_editing_deleting_and_moving_are_not(tmp_path):
    folder = tmp_path / "data/public/forecasts"
    folder.mkdir(parents=True)
    git(tmp_path, "init", "-q")

    def commit():
        git(tmp_path, "add", "-A")
        git(tmp_path, "commit", "-qm", "x")

    (folder / "a.json").write_text("1")
    commit()
    (folder / "b.json").write_text("2")
    commit()
    assert check(tmp_path) == 0
    (folder / "a.json").write_text("changed")
    commit()
    assert check(tmp_path) == 1
    (folder / "b.json").rename(folder / "c.json")
    commit()
    assert check(tmp_path) == 1
    (folder / "c.json").unlink()
    commit()
    assert check(tmp_path) == 1
