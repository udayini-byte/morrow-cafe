"""Orchestrates one analysis run."""
from __future__ import annotations

import re
import subprocess
from datetime import datetime, timezone

from . import MergeGuardError, __version__, phpstan
from .findings import SEVERITIES, Finding, Location, sort_key
from .gitrepo import GitRepo
from .index import Index
from .php import parser
from .project import inspect_project
from .rules import Context, all_rules

_SCAN_DIRS = ("app/", "routes/", "resources/views/", "database/", "config/", "bootstrap/app.php", "tests/")
MAX_FILES = 8000


def _load(repo: GitRepo, commit: str, prefix: str, backend: str):
    files = [f[len(prefix):] for f in repo.list_files(commit) if f.startswith(prefix)]
    wanted = [f for f in files if f.endswith(".php") and f.startswith(_SCAN_DIRS)]
    if len(wanted) > MAX_FILES:
        raise MergeGuardError(f"Too many PHP files to analyze ({len(wanted)} > {MAX_FILES})")
    raw = repo.read_files(commit, [prefix + f for f in wanted + ["composer.json", "composer.lock"]])
    contents = {k[len(prefix):]: v for k, v in raw.items()}
    sources = {f: contents[f] for f in wanted if f in contents}
    parsed, used = parser.parse_sources(sources, backend)
    skipped = sorted(set(wanted) - set(sources))
    return files, contents, Index(parsed, sources), used, skipped


def _detect_prefix(repo: GitRepo) -> str:
    """Supports being pointed at a Laravel app inside a larger repository."""
    rel = repo.path.relative_to(repo.root).as_posix()
    return "" if rel == "." else rel + "/"


def analyze(repository_path: str, base_branch: str, target_branch: str, backend: str = "auto",
            use_phpstan: bool = True) -> dict:
    repo = GitRepo(repository_path)
    base_tip, target = repo.resolve(base_branch), repo.resolve(target_branch)
    base = repo.merge_base(base_tip, target)   # same comparison a GitHub PR shows
    prefix = _detect_prefix(repo)
    warnings: list[str] = []
    if base != base_tip:
        warnings.append(f"{base_branch} has commits that {target_branch} lacks; code added there after "
                        "the branch point is not checked. Merge or rebase and run again.")

    changes = []
    for change in repo.diff(base, target):
        if not change.path.startswith(prefix):
            continue
        change.path = change.path[len(prefix):]
        change.old_path = change.old_path[len(prefix):] if change.old_path else None
        changes.append(change)

    _, _, base_index, used, _ = _load(repo, base, prefix, backend)
    files, contents, target_index, used, skipped = _load(repo, target, prefix, backend)
    project = inspect_project(files, contents, prefix)
    if skipped:
        warnings.append(f"Skipped unreadable or oversized files: {', '.join(skipped[:10])}")

    findings: list[Finding] = []
    changed_php = {c.path for c in changes if c.status != "deleted" and c.path.endswith(".php")}
    for path, php in target_index.files.items():
        error = php.error
        if not error and path in changed_php and not path.endswith(".blade.php"):
            message = parser.lint(target_index.sources[path])
            if message:
                match = re.search(r"on line (\d+)", message)
                error = {"message": message, "line": int(match.group(1)) if match else 1}
        if not error:
            continue
        if path.endswith(".blade.php"):
            warnings.append(f"Could not parse Blade template {path}; its usages were not checked.")
        elif path in changed_php:
            where = Location(path, error["line"])
            findings.append(Finding(
                "MG000", "critical", "PHP syntax or compile error", error["message"], where, where,
                "Fix the error.", "high", "confirmed_error",
                {"code": target_index.line_text(path, error["line"])}))
        else:
            warnings.append(f"Could not parse unchanged file {path}: {error['message']}")

    context = Context(base_index, target_index, changes)
    for rule in all_rules():
        try:
            findings.extend(rule(context))
        except Exception as exc:   # one broken rule must not hide the others' results
            warnings.append(f"Rule {rule.__module__} crashed and was skipped: {type(exc).__name__}: {exc}")

    phpstan_status = "disabled"
    if use_phpstan:
        try:
            extra, phpstan_status = phpstan.run(base_index.sources, target_index.sources)
            findings.extend(extra)
        except subprocess.SubprocessError as exc:
            phpstan_status = f"failed: {exc}"

    unique = {}
    for f in findings:
        unique.setdefault((f.rule_id, f.title, f.affected.file, f.affected.line), f)
    findings = sorted(unique.values(), key=sort_key)

    return {
        "tool": {"name": "MergeGuard", "version": __version__},
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "repository": str(repo.path),
        "comparison": {"base_branch": base_branch, "target_branch": target_branch,
                       "merge_base": base, "target_commit": target},
        "project": project,
        "engine": {"parser": used, "phpstan": phpstan_status},
        "warnings": warnings,
        "changed_files": [{"status": c.status, "path": c.path, "old_path": c.old_path,
                           "added_lines": c.added_lines, "removed_lines": c.removed_lines,
                           "diff": c.patch[:20000]} for c in changes],
        "summary": {
            "total": len(findings),
            "confirmed_errors": sum(f.kind == "confirmed_error" for f in findings),
            "potential_risks": sum(f.kind == "potential_risk" for f in findings),
            "by_severity": {s: sum(f.severity == s for f in findings) for s in SEVERITIES},
        },
        "findings": [f.to_dict() for f in findings],
    }
