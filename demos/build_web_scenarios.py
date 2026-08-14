"""Generate the deterministic public Web demo scenario catalog.

This development command requires ``.[dev]`` and the brief-mandated ``python``
command on ``PATH``. Public/runtime delivery consumes the committed JSON;
package-data and installed-wheel resource verification are owned by Task 9.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Sequence

from safe_harness.demo_scenarios import build_demo_catalog


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(build_demo_catalog(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    with args.output.open("w", encoding="utf-8", newline="\n") as stream:
        stream.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
