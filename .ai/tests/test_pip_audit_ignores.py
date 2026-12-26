"""pip-audit ignores exactly the advisories the human agreed to, no more.

CVE-2026-137940 (Pillow, the human, 2026-12-26): ImageMath's integer divide and
modulo crash on a crafted TIFF. 13.0.0 is the newest release and has no fix, and
the backend never uses ImageMath. Drop the ignore, and its row here, once a
fixed Pillow is out.
"""

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

AGREED = {"CVE-2026-137940"}


def test_the_audit_ignores_only_the_agreed_advisories():
    workflow = (REPO_ROOT / ".github/workflows/test-agent.yml").read_text(encoding="utf-8")
    (command,) = re.findall(r"^\s+run: (pip-audit\b.*)$", workflow, re.MULTILINE)

    assert set(re.findall(r"--ignore-vuln[= ](\S+)", command)) == AGREED
    # Nothing else that would let a finding through.
    assert re.sub(r"\s+--ignore-vuln[= ]\S+", "", command) == "pip-audit"


def test_the_reason_for_the_pillow_ignore_still_holds():
    users = [
        path.relative_to(REPO_ROOT).as_posix()
        for path in (REPO_ROOT / "backend/app").rglob("*.py")
        if "ImageMath" in path.read_text(encoding="utf-8")
    ]

    assert users == [], "ImageMath is the vulnerable part: the ignore is no longer safe"
