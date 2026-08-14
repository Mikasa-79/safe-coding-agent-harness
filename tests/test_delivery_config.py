from importlib import resources
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

import safe_harness


ROOT = Path(__file__).parents[1]
ASSET_NAMES = ("index.html", "styles.css", "app.js", "scenarios.json")
WHEEL_NAME = "safe_coding_agent_harness-0.3.0-py3-none-any.whl"


def test_web_assets_and_version_are_installed() -> None:
    assert safe_harness.__version__ == "0.3.0"
    root = resources.files("safe_harness").joinpath("web_assets")
    for name in ASSET_NAMES:
        assert root.joinpath(name).is_file()


def test_web_cli_help_is_available() -> None:
    completed = subprocess.run(
        [sys.executable, "-m", "safe_harness.web_server", "--help"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert "--workspace" in completed.stdout


def test_built_wheel_contains_installable_web_delivery_contract(
    tmp_path: Path,
) -> None:
    wheel_dir = tmp_path / "wheel"
    wheel_dir.mkdir()
    built = subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "wheel",
            ".",
            "--no-deps",
            "--wheel-dir",
            str(wheel_dir),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert built.returncode == 0, built.stdout + built.stderr

    wheels = list(wheel_dir.glob("*.whl"))
    assert [wheel.name for wheel in wheels] == [WHEEL_NAME]
    wheel = wheels[0]
    expected_assets = {
        f"safe_harness/web_assets/{name}" for name in ASSET_NAMES
    }
    with ZipFile(wheel) as archive:
        names = set(archive.namelist())
        assert expected_assets <= names
        metadata = archive.read(
            "safe_coding_agent_harness-0.3.0.dist-info/METADATA"
        ).decode("utf-8")
        entry_points = archive.read(
            "safe_coding_agent_harness-0.3.0.dist-info/entry_points.txt"
        ).decode("utf-8")
    assert "Version: 0.3.0" in metadata.splitlines()
    assert "safe-harness = safe_harness.cli:main" in entry_points
    assert "safe-harness-web = safe_harness.web_server:main" in entry_points

    install_root = tmp_path / "installed"
    installed = subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--no-deps",
            "--no-index",
            "--target",
            str(install_root),
            str(wheel),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert installed.returncode == 0, installed.stdout + installed.stderr

    smoke = """
from importlib import resources
from pathlib import Path
import safe_harness

install_root = Path(__import__('sys').argv[1]).resolve()
assert Path(safe_harness.__file__).resolve().is_relative_to(install_root)
assert safe_harness.__version__ == '0.3.0'
assets = resources.files('safe_harness').joinpath('web_assets')
for name in ('index.html', 'styles.css', 'app.js', 'scenarios.json'):
    assert assets.joinpath(name).is_file(), name
"""
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(install_root)
    checked = subprocess.run(
        [sys.executable, "-c", smoke, str(install_root)],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert checked.returncode == 0, checked.stdout + checked.stderr


def test_course_and_pages_workflows_have_required_jobs() -> None:
    gitlab = (ROOT / ".gitlab-ci.yml").read_text(encoding="utf-8")
    for required in (
        "unit-test:",
        "image: python:3.11-slim",
        'python -m pip install -e ".[dev]"',
        "python -m pytest -q",
        "python demos/mechanism_demo.py",
    ):
        assert required in gitlab
    assert gitlab.index("python -m pytest -q") < gitlab.index(
        "python demos/mechanism_demo.py"
    )

    pages = (ROOT / ".github" / "workflows" / "pages.yml").read_text(
        encoding="utf-8"
    )
    for required in (
        "contents: read",
        "pages: write",
        "id-token: write",
        "actions/checkout@v6",
        "actions/setup-python@v6",
        "actions/configure-pages@v6",
        "actions/upload-pages-artifact@v5",
        "actions/deploy-pages@v5",
        "path: src/safe_harness/web_assets",
    ):
        assert required in pages
    ordered_steps = (
        "python -m pytest -q",
        "python demos/mechanism_demo.py",
        "python demos/build_web_scenarios.py --output "
        "src/safe_harness/web_assets/scenarios.json",
        "git diff --exit-code -- src/safe_harness/web_assets/scenarios.json",
        "actions/upload-pages-artifact@v5",
        "actions/deploy-pages@v5",
    )
    positions = [pages.index(step) for step in ordered_steps]
    assert positions == sorted(positions)


def test_gitlab_unit_test_provisions_browser_runtimes_before_pytest() -> None:
    gitlab = (ROOT / ".gitlab-ci.yml").read_text(encoding="utf-8")
    install_lines = [
        line for line in gitlab.splitlines() if "apt-get install" in line
    ]
    assert install_lines, (
        "GitLab unit-test must provision Node and Chromium before full pytest"
    )
    installed_packages = set(install_lines[0].split())
    required_packages = {"nodejs", "chromium", "chromium-sandbox", "gosu"}
    missing_packages = required_packages - installed_packages
    assert not missing_packages, (
        "GitLab unit-test is missing explicit browser runtime packages: "
        f"{sorted(missing_packages)}"
    )
    for required in (
        "apt-get update",
        "rm -rf /var/lib/apt/lists/*",
        "install -d -o nobody -g nogroup /tmp/safe-harness-ci-home",
        'chown -R nobody:nogroup "$CI_PROJECT_DIR"',
        "gosu nobody env HOME=/tmp/safe-harness-ci-home python -m pytest -q",
        "gosu nobody env HOME=/tmp/safe-harness-ci-home "
        "python demos/mechanism_demo.py",
    ):
        assert required in gitlab

    ordered_steps = (
        "apt-get update",
        "apt-get install",
        "rm -rf /var/lib/apt/lists/*",
        'python -m pip install -e ".[dev]"',
        "install -d -o nobody -g nogroup /tmp/safe-harness-ci-home",
        'chown -R nobody:nogroup "$CI_PROJECT_DIR"',
        "gosu nobody env HOME=/tmp/safe-harness-ci-home python -m pytest -q",
        "gosu nobody env HOME=/tmp/safe-harness-ci-home "
        "python demos/mechanism_demo.py",
    )
    positions = [gitlab.index(step) for step in ordered_steps]
    assert positions == sorted(positions)


def test_github_tests_workflow_fails_for_missing_wheel_assets() -> None:
    workflow = (ROOT / ".github" / "workflows" / "tests.yml").read_text(
        encoding="utf-8"
    )
    wheel_build = workflow.index("python -m pip wheel . --no-deps --wheel-dir dist")
    wheel_check = workflow.index("python -m zipfile -l dist/*.whl")
    assert wheel_build < wheel_check
    assert "grep -F" in workflow[wheel_check:]
    for name in ASSET_NAMES:
        assert f"safe_harness/web_assets/{name}" in workflow[wheel_check:]


def test_github_tests_workflow_uploads_verified_wheel_for_distribution() -> None:
    workflow = (ROOT / ".github" / "workflows" / "tests.yml").read_text(
        encoding="utf-8"
    )
    wheel_check = workflow.index("python -m zipfile -l dist/*.whl")
    upload = workflow.index("actions/upload-artifact@v4")

    assert wheel_check < upload
    assert "name: safe-coding-agent-harness-wheel" in workflow[upload:]
    assert "path: dist/*.whl" in workflow[upload:]
    assert "if-no-files-found: error" in workflow[upload:]


def test_package_exposes_hidden_input_credential_command() -> None:
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")

    assert (
        'safe-harness-credentials = "safe_harness.credential_cli:main"'
        in pyproject
    )
