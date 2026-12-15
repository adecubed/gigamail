"""CI machines start GigaMail for real with an empty data folder each run.

Without GIGAMAIL_TELEMETRY=0 every run sent the anonymous daily ping with a
new install id, and the ping server counted the build machines as new
installs seen for a single day (mostly Linux: the e2e, the AppImage and
gigamail-server each made one).
"""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
# workflows that start the console, the backend or gigamail-server
RUNS_GIGAMAIL = ["ci.yml", "desktop-build.yml", "desktop-build-linux.yml",
                 "desktop-build-mac.yml", "release.yml"]


def test_workflows_that_start_gigamail_switch_the_ping_off():
    for name in RUNS_GIGAMAIL:
        data = yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))
        assert str((data.get("env") or {}).get("GIGAMAIL_TELEMETRY")) == "0", name


def test_the_console_e2e_on_a_fresh_data_folder_switches_it_off_too():
    src = (ROOT / "console" / "tests" / "e2e.mjs").read_text(encoding="utf-8")
    fresh = src[src.index("process.env.E2E_FRESH_APPDATA"):]
    assert "env.GIGAMAIL_TELEMETRY = '0'" in fresh[:800]


def test_the_python_tests_switch_it_off():
    assert 'os.environ["GIGAMAIL_TELEMETRY"] = "0"' in (ROOT / "tests" / "conftest.py").read_text(encoding="utf-8")
