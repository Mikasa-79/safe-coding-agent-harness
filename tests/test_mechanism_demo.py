from pathlib import Path
import subprocess
import sys


def test_mechanism_demo_is_repeatable() -> None:
    project_root = Path(__file__).resolve().parents[1]
    command = [sys.executable, str(project_root / "demos" / "mechanism_demo.py")]

    for _ in range(2):
        completed = subprocess.run(
            command,
            cwd=project_root,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        assert completed.returncode == 0, completed.stderr
        assert "feedback loop: failed -> passed" in completed.stdout
        assert "dangerous action: denied destructive command" in completed.stdout
        assert "before approval: awaiting_approval" in completed.stdout
        assert "deterministic mechanism demo: PASS" in completed.stdout
