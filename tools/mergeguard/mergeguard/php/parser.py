"""Parser front end.

Uses nikic/PHP-Parser when it is installed in php-tools/, and PHP's built-in
tokenizer otherwise. Both only read source code.
"""
from __future__ import annotations

import json
import os
import subprocess
from dataclasses import fields
from pathlib import Path

from .. import MergeGuardError
from . import blade, facts
from .model import Chain, ClassInfo, Method, PhpFile

_HERE = Path(__file__).parent
TOOLS_DIR = Path(os.environ.get("MERGEGUARD_PHP_TOOLS", _HERE.parent.parent / "php-tools"))


def php_binary() -> str:
    return os.environ.get("MERGEGUARD_PHP", "php")


def nikic_available() -> bool:
    return (TOOLS_DIR / "vendor" / "autoload.php").is_file()


def _run(script: str, sources: dict[str, str]) -> dict:
    try:
        proc = subprocess.run(
            [php_binary(), "-d", "memory_limit=1024M", str(_HERE / script),
             str(TOOLS_DIR / "vendor" / "autoload.php")],
            input=json.dumps({"files": sources}).encode(), capture_output=True, timeout=300)
    except FileNotFoundError:
        raise MergeGuardError("PHP is not installed or not on PATH (set MERGEGUARD_PHP)")
    except subprocess.TimeoutExpired:
        raise MergeGuardError("PHP parsing timed out")
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).decode(errors="replace")[:500]
        raise MergeGuardError(f"PHP parser failed: {detail}")
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        raise MergeGuardError(f"PHP parser returned invalid output: {proc.stdout[:300]!r}")


def _from_json(path: str, data: dict) -> PhpFile:
    """Rebuild dataclasses from the nikic backend's JSON."""
    def make(cls, raw):
        return cls(**{f.name: raw[f.name] for f in fields(cls) if f.name in raw})

    classes = []
    for raw in data.get("classes", []):
        info = make(ClassInfo, raw)
        info.path = path
        info.methods = {m["name"]: make(Method, m) for m in raw.get("methods", [])}
        info.props = dict(raw.get("props") or {})
        classes.append(info)
    return PhpFile(path=path, namespace=data.get("namespace", ""),
                   imports=dict(data.get("imports") or {}), classes=classes,
                   chains=[make(Chain, c) for c in data.get("chains", [])],
                   class_refs=[tuple(r) for r in data.get("class_refs", [])],
                   error=data.get("error"))


def parse_sources(sources: dict[str, str], backend: str = "auto") -> tuple[dict[str, PhpFile], str]:
    """Parse {path: source}. Returns ({path: PhpFile}, backend actually used)."""
    if backend == "auto":
        backend = os.environ.get("MERGEGUARD_PARSER") or ("nikic" if nikic_available() else "tokenizer")
    if backend not in ("nikic", "tokenizer"):
        raise MergeGuardError(f"Unknown parser backend: {backend}")
    if backend == "nikic" and not nikic_available():
        raise MergeGuardError("nikic/PHP-Parser is not installed; run `composer install` in php-tools/")

    prepared = {p: blade.to_php(s) if p.endswith(".blade.php") else s for p, s in sources.items()}
    result: dict[str, PhpFile] = {}
    items = list(prepared.items())
    for start in range(0, len(items), 200):
        batch = dict(items[start:start + 200])
        raw = _run("nikic.php" if backend == "nikic" else "tokens.php", batch)
        for path in batch:
            data = raw.get(path, {"error": {"message": "no parser output", "line": 1}})
            if backend == "nikic":
                result[path] = _from_json(path, data)
            elif "error" in data:
                result[path] = PhpFile(path=path, error=data["error"])
            else:
                result[path] = facts.build(path, data["tokens"])
    return result, backend


def lint(source: str) -> str | None:
    """`php -l` also reports compile-time errors the parsers accept. It does not run the code."""
    proc = subprocess.run([php_binary(), "-n", "-d", "display_errors=1", "-l"],
                          input=source.encode(), capture_output=True, timeout=60)
    if proc.returncode == 0:
        return None
    lines = (proc.stdout + proc.stderr).decode(errors="replace").strip().splitlines()
    return lines[0] if lines else "php -l failed"
