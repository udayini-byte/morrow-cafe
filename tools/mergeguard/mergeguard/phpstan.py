"""Optional PHPStan pass.

The repository's own vendor/ binaries, phpstan.neon and Larastan bootstrap are
deliberately NOT used: all of them execute project code. PHPStan must come from
MergeGuard's php-tools/ (or MERGEGUARD_PHPSTAN), and runs on a temporary copy of
app/ with a config written by MergeGuard. Only errors new in the target count.
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path

from .findings import Finding, Location
from .php import parser


def binary() -> str | None:
    configured = os.environ.get("MERGEGUARD_PHPSTAN")
    if configured:
        return configured if Path(configured).is_file() else None
    local = parser.TOOLS_DIR / "vendor" / "bin" / "phpstan"
    return str(local) if local.is_file() else None


def _analyse(tool: str, sources: dict[str, str]) -> dict[tuple[str, str], int]:
    with tempfile.TemporaryDirectory(prefix="mergeguard-") as tmp:
        root = Path(tmp).resolve()
        for rel, code in sources.items():
            dest = (root / "code" / rel).resolve()
            if not rel.startswith("app/") or root not in dest.parents:
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(code, encoding="utf-8")
        (root / "code" / "app").mkdir(parents=True, exist_ok=True)
        config = root / "mergeguard.neon"
        config.write_text("parameters:\n    level: 2\n    paths:\n        - code/app\n    tmpDir: cache\n")
        proc = subprocess.run(
            [parser.php_binary(), tool, "analyse", "-c", str(config), "--error-format=json",
             "--no-progress", "--memory-limit=1G"],
            cwd=root, capture_output=True, timeout=600)
        data = json.loads(proc.stdout)
        errors = {}
        for file, info in (data.get("files") or {}).items():
            rel = str(Path(file).resolve().relative_to(root / "code"))
            for message in info.get("messages", []):
                errors[(rel, message["message"])] = message.get("line") or 1
        return errors


def run(base_sources: dict, target_sources: dict) -> tuple[list[Finding], str]:
    tool = binary()
    if not tool:
        return [], "skipped: PHPStan is not installed in php-tools/"
    try:
        before = _analyse(tool, base_sources)
        after = _analyse(tool, target_sources)
    except (subprocess.TimeoutExpired, json.JSONDecodeError, OSError, ValueError) as exc:
        return [], f"failed: {type(exc).__name__}"
    findings = []
    for (path, message), line in after.items():
        if (path, message) in before:
            continue
        where = Location(path, line)
        findings.append(Finding(
            "MG090", "low", "New PHPStan error", message, where, where,
            "Review the PHPStan message.", "low",
            evidence={"note": "PHPStan ran without Larastan or vendor/, so framework types may be unresolved."}))
    return findings, f"completed: {len(findings)} new error(s), without Larastan"
