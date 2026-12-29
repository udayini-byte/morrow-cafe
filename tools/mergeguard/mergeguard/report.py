"""Writes report.json and report.md."""
from __future__ import annotations

import json
from pathlib import Path

from . import MergeGuardError


def _inline(text: str) -> str:
    """Repository-controlled text goes into a code span so it cannot inject Markdown."""
    return "`" + str(text).replace("`", "'").replace("\n", " ") + "`"


def markdown(report: dict) -> str:
    c, s, p = report["comparison"], report["summary"], report["project"]
    lines = [
        "# MergeGuard report", "",
        f"- Compared: {_inline(c['base_branch'])} → {_inline(c['target_branch'])} "
        f"({c['merge_base'][:8]}..{c['target_commit'][:8]})",
        f"- Laravel: {_inline(p['laravel_locked_version'] or p['laravel_constraint'])}, "
        f"PHP: {_inline(p['php_platform'] or p['php_constraint'])}",
        f"- Parser: {report['engine']['parser']}; PHPStan: {report['engine']['phpstan']}",
        f"- Findings: **{s['total']}** ({s['confirmed_errors']} confirmed errors, "
        f"{s['potential_risks']} potential risks)",
        "- Severity: " + ", ".join(f"{k} {v}" for k, v in s["by_severity"].items()), "",
        "A *confirmed error* follows directly from the code. A *potential risk* depends on runtime data "
        "or on an inferred type and needs a human check.", "",
    ]
    if report["warnings"]:
        lines += ["## Warnings", ""] + [f"- {_inline(w)}" for w in report["warnings"]] + [""]
    lines += ["## Changed files", ""]
    lines += [f"- {f['status']}: {_inline(f['path'])}" for f in report["changed_files"]] or ["- none"]
    lines.append("")
    for kind, heading in (("confirmed_error", "Confirmed errors"), ("potential_risk", "Potential risks")):
        group = [f for f in report["findings"] if f["kind"] == kind]
        lines += [f"## {heading} ({len(group)})", ""]
        for f in group:
            changed, affected = f["changed"], f["affected"]
            side = " (before the change)" if changed["side"] == "base" else ""
            lines += [
                f"### [{f['severity'].upper()}] {f['rule_id']}: {_inline(f['title'])}", "",
                f"- Confidence: {f['confidence']}",
                f"- Changed: {_inline(changed['file'] + ':' + str(changed['line']))}{side}",
                f"- Affected: {_inline(affected['file'] + ':' + str(affected['line']))}",
                "", _inline(f["explanation"]), "", "Evidence:", "",
            ]
            lines += [f"- {key.replace('_', ' ')}: {_inline(value)}" for key, value in f["evidence"].items()]
            lines += ["", f"**Suggested fix:** {_inline(f['suggested_fix'])}", ""]
    if not report["findings"]:
        lines.append("No findings. This does not prove the change is safe; see the README's limitations.")
    return "\n".join(lines) + "\n"


def write_reports(report: dict, output_dir: str | Path) -> tuple[Path, Path]:
    out = Path(output_dir).expanduser().resolve()
    repo = Path(report["repository"]).resolve()
    if out == repo or repo in out.parents:
        raise MergeGuardError("The output directory must be outside the analyzed repository")
    try:
        out.mkdir(parents=True, exist_ok=True)
        json_path, md_path = out / "report.json", out / "report.md"
        json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        md_path.write_text(markdown(report), encoding="utf-8")
    except OSError as exc:
        raise MergeGuardError(f"Could not write reports: {exc}")
    return json_path, md_path
