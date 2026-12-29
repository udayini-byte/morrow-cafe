"""MG012-MG014: removed, renamed or re-signatured methods and removed classes."""
from __future__ import annotations

from ..findings import Finding, Location
from ..index import relation_of
from . import Context


def _calls(ctx: Context, owner: str, name: str, extra_names: set[str]):
    """Yields (path, chain, segment, how) for calls that may reach owner::name."""
    index = ctx.target
    for path, php in index.files.items():
        for chain in php.chains:
            for i, cls, how in index.receivers(path, chain):
                seg = chain.segs[i]
                if seg["kind"] not in ("method", "static") or seg["name"] not in {name} | extra_names:
                    continue
                if cls and cls in index.classes:
                    if index.is_a(cls, owner):
                        yield path, chain, seg, how
                elif cls is None:
                    owners = {c.fqcn for c in ctx.base.classes.values() if name in c.methods}
                    if owners == {owner}:
                        yield path, chain, seg, "unknown"


def run(ctx: Context) -> list[Finding]:
    findings: list[Finding] = []
    removed_classes = set()
    for old, new in ctx.changed_classes():
        if new is None:
            removed_classes.add(old.fqcn)
            continue
        for name, method in old.methods.items():
            if relation_of(old, method) or name.startswith("__"):
                continue
            current = new.methods.get(name)
            if current is None:
                if ctx.target.has_method(new.fqcn, name):
                    continue
                findings.extend(_removed_method(ctx, old, new, method))
            elif current.required_params > method.required_params:
                findings.extend(_signature(ctx, new, method, current))
    findings.extend(_removed_classes(ctx, removed_classes))
    return findings


def _removed_method(ctx, old, new, method) -> list[Finding]:
    renamed = [n for n, m in new.methods.items() if n not in old.methods and m.src == method.src]
    what = f"renamed to {renamed[0]}" if renamed else "removed"
    scope_alias = set()
    if method.name.startswith("scope") and len(method.name) > 5:
        scope_alias = {method.name[5].lower() + method.name[6:]}
    changed = Location(old.path, method.line, "base")
    out = []
    for path, _chain, seg, how in _calls(ctx, new.fqcn, method.name, scope_alias):
        sure = how == "typed"
        out.append(Finding(
            "MG012", "critical" if sure else "high" if how == "named" else "medium",
            f"{new.short}::{method.name}() was {what} but is still called",
            f"The method no longer exists on {new.fqcn}. Calling it throws unless a parent class, macro "
            "or magic method provides it.",
            changed, Location(path, seg["line"]),
            f"Call {renamed[0]}() instead." if renamed else f"Restore {method.name}() or update the caller.",
            "high" if sure else "medium" if how == "named" else "low",
            "confirmed_error" if sure else "potential_risk",
            {"before": ctx.base.line_text(old.path, method.line),
             "affected_code": ctx.target.line_text(path, seg["line"])}))
    is_controller = "\\Http\\Controllers\\" in new.fqcn
    if not out and method.visibility == "public" and is_controller:
        out.append(Finding(
            "MG011", "low", f"Public controller method {new.short}::{method.name}() was {what}",
            "No direct reference was found. Route checks are reported separately; dynamic dispatch "
            "cannot be checked.", changed, changed, "Confirm no route or action() helper still uses it.",
            "low", evidence={"before": ctx.base.line_text(old.path, method.line)}))
    return out


def _signature(ctx, new, before, after) -> list[Finding]:
    out = []
    if "\\Http\\Controllers\\" in new.fqcn:
        return out
    for path, _chain, seg, how in _calls(ctx, new.fqcn, after.name, set()):
        if len(seg["args"] or []) >= after.required_params or "..." in ctx.target.line_text(path, seg["line"]):
            continue
        sure = how == "typed"
        out.append(Finding(
            "MG013", "critical" if sure else "medium",
            f"{new.short}::{after.name}() now requires {after.required_params} argument(s)",
            f"This call passes {len(seg['args'] or [])}. PHP throws ArgumentCountError.",
            Location(new.path, after.line), Location(path, seg["line"]),
            "Pass the new argument or give the parameter a default value.",
            "high" if sure else "low", "confirmed_error" if sure else "potential_risk",
            {"parameters_before": [p["name"] for p in before.params],
             "parameters_after": [p["name"] for p in after.params],
             "affected_code": ctx.target.line_text(path, seg["line"])}))
    return out


def _removed_classes(ctx, removed: set[str]) -> list[Finding]:
    out = []
    for path, php in ctx.target.files.items():
        seen = set()
        for fqcn, line in php.class_refs:
            if fqcn not in removed or (fqcn, line) in seen:
                continue
            seen.add((fqcn, line))
            if line == 0:   # an import: find its line for the report
                short = fqcn.rsplit("\\", 1)[-1]
                line = next((n for n, t in enumerate(ctx.target.sources[path].splitlines(), 1)
                             if t.strip().startswith("use ") and short in t), 1)
            old = ctx.base.classes[fqcn]
            out.append(Finding(
                "MG014", "critical", f"Class {fqcn} was removed or renamed but is still referenced",
                "Loading this class will fail once the reference is reached.",
                Location(old.path, old.line, "base"), Location(path, line),
                "Update the reference or restore the class.", "high", "confirmed_error",
                {"affected_code": ctx.target.line_text(path, line)}))
    return out
