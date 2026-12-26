"""python -m perf.cold_start <image>: how long the deployed image takes to load the app.

Starts the Lambda image several times, each with one processor and a read-only file system as
on Lambda, and loads `app.main` once. No database, AWS or network: this is the part of a cold
start that the code decides. The rest shows only on the live site (`perf.live_probe`).

Two facts are the same on every computer, so they can fail the check: how many modules are
loaded, and how many of the app's files would be compiled again on every start. The time never can.
Exit code 0: within the limits. 1: not. 2: the image could not be measured.
"""

import argparse
import json
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from statistics import median

# Raise it in the pull request that needs it, where a reviewer sees it.
MAX_MODULES = 1100

LOAD = """
import json, sys, time
started = time.perf_counter()
import app.main
loaded = time.perf_counter() - started
import os
from importlib.util import cache_from_source
ours = [m.__file__ for n, m in list(sys.modules.items())
        if n.split(".")[0] == "app" and getattr(m, "__file__", None)]
print(json.dumps({"import_ms": round(loaded * 1000), "modules": len(sys.modules),
                  "uncompiled": sum(not os.path.exists(cache_from_source(f)) for f in ours)}))
"""


def load_once(image: str) -> dict[str, int]:
    command = ["docker", "run", "--rm", "--network", "none", "--read-only", "--cpus", "1"]
    command += ["--entrypoint", "python", image, "-c", LOAD]
    result = subprocess.run(command, capture_output=True, text=True, check=True)
    return json.loads(result.stdout.splitlines()[-1])


def summarize(samples: Sequence[dict[str, int]]) -> dict[str, int]:
    return {
        "import_ms": round(median(sample["import_ms"] for sample in samples)),
        "modules": max(sample["modules"] for sample in samples),
        "uncompiled": max(sample["uncompiled"] for sample in samples),
        "samples": len(samples),
    }


def problems(result: dict[str, int], max_modules: int = MAX_MODULES) -> list[str]:
    found = []
    if result["uncompiled"]:
        found.append(f"{result['uncompiled']} app files are compiled again on every cold start")
    if result["modules"] > max_modules:
        found.append(f"loading the app loads {result['modules']} modules, over {max_modules}")
    return found


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m perf.cold_start", description=__doc__)
    parser.add_argument("image")
    parser.add_argument("--samples", type=int, default=7)
    parser.add_argument("--summary", type=Path, help="append the result to this Markdown file")
    arguments = parser.parse_args(argv)
    try:
        load_once(arguments.image)  # The first start also reads the image from disk.
        result = summarize([load_once(arguments.image) for _ in range(arguments.samples)])
    except (subprocess.CalledProcessError, ValueError, IndexError) as error:
        print(f"not measured: {getattr(error, 'stderr', '') or error}", file=sys.stderr)
        return 2
    found = problems(result)
    lines = [
        "## Loading the app on a cold start",
        "",
        f"{result['import_ms']} ms (median of {result['samples']}). Information only.",
        f"{result['modules']} modules, limit {MAX_MODULES}.",
        *(f"- **{problem}**" for problem in found),
        "",
    ]
    print("\n".join(lines))
    if arguments.summary:
        with arguments.summary.open("a", encoding="utf-8") as summary:
            summary.write("\n".join(lines) + "\n")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
