"""Laravel project detection from composer.json / composer.lock."""
from __future__ import annotations

import json

from . import MergeGuardError

_LAYOUT = {
    "models": "app/Models/", "controllers": "app/Http/Controllers/",
    "requests": "app/Http/Requests/", "resources": "app/Http/Resources/",
    "services": "app/Services/", "views": "resources/views/",
    "routes": "routes/", "migrations": "database/migrations/", "tests": "tests/",
}


def inspect_project(files: list[str], contents: dict[str, str], prefix: str = "") -> dict:
    """`files` and `contents` are relative to the Laravel root."""
    if "composer.json" not in contents:
        raise MergeGuardError(f"No composer.json found in {prefix or 'the repository root'}")
    try:
        composer = json.loads(contents["composer.json"])
        require = composer.get("require", {})
        laravel = require.get("laravel/framework")
    except (json.JSONDecodeError, AttributeError) as exc:
        raise MergeGuardError(f"composer.json is not valid: {exc}")
    if not laravel:
        raise MergeGuardError("Not a Laravel project: composer.json does not require laravel/framework")

    locked = None
    try:
        lock = json.loads(contents.get("composer.lock", "{}"))
        for package in lock.get("packages", []):
            if package.get("name") == "laravel/framework":
                locked = str(package.get("version", "")).lstrip("v")
    except (json.JSONDecodeError, AttributeError):
        pass

    return {
        "laravel_constraint": laravel,
        "laravel_locked_version": locked,
        "php_constraint": require.get("php"),
        "php_platform": composer.get("config", {}).get("platform", {}).get("php"),
        "has_artisan": "artisan" in files,
        "structure": {name: sum(1 for f in files if f.startswith(path) and f.endswith(".php"))
                      for name, path in _LAYOUT.items()},
    }
