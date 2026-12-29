"""MG050-MG053: validation rule changes."""
from __future__ import annotations

from ..findings import Finding, Location
from ..index import Index
from . import Context


def _parts(lit: dict) -> set[str]:
    if lit["t"] == "str":
        return set(lit["v"].split("|"))
    if lit["t"] == "array":
        return {p for _, v in lit["v"] for p in _parts(v)}
    return {str(lit["v"])}


def rule_sets(index: Index):
    """{(path, class, method): {field: (parts, line)}} for rules() and validate() calls."""
    out: dict[tuple, dict] = {}

    def add(key, lit):
        if lit and lit["t"] == "array":
            for field, value in lit["v"]:
                if field and field["t"] == "str":
                    out.setdefault(key, {})[field["v"]] = (_parts(value), field["line"])

    for path, php in index.files.items():
        for cls in php.classes:
            if "rules" in cls.methods and "Request" in (cls.extends or ""):
                for ret in cls.methods["rules"].returns:
                    out.setdefault((path, cls.fqcn, "rules"), {})
                    add((path, cls.fqcn, "rules"), ret)
        for chain in php.chains:
            calls = [(s["name"], s["args"] or []) for s in chain.segs if s["name"] in ("validate", "validateWithBag", "make")]
            for name, args in calls:
                if name == "make" and not chain.root["name"].endswith("Validator"):
                    continue
                for arg in args:
                    if arg["t"] == "array" and any(k for k, _ in arg["v"]):
                        add((path, chain.cls, chain.method), arg)
                        break
    return out


def _bound(parts: set[str], name: str) -> float | None:
    for part in parts:
        if part.startswith(name + ":"):
            try:
                return float(part.split(":", 1)[1])
            except ValueError:
                return None
    return None


def run(ctx: Context) -> list[Finding]:
    findings: list[Finding] = []
    before, after = rule_sets(ctx.base), rule_sets(ctx.target)
    for key, old in before.items():
        path, cls, method = key
        change = ctx.change_for(path)
        if not change or (change.path, cls, method) not in after:
            continue
        new_path = change.path
        new = after[(new_path, cls, method)]
        where = (cls or new_path).rsplit("\\", 1)[-1]

        def add(rule, severity, title, why, line, fix, side="target", affected=None, confidence="medium", **ev):
            changed = Location(path if side == "base" else new_path, line, side)
            findings.append(Finding(rule, severity, f"{where}: {title}", why, changed,
                                    affected or changed, fix, confidence, evidence=ev))

        for field, (parts, line) in old.items():
            if field not in new:
                why = (f"'{field}' is no longer validated, so validated() and validate() no longer return it.")
                fix = f"Keep a rule for '{field}' or update the code that reads it."
                uses = []
                for p, source in ctx.target.sources.items():
                    for number, text in enumerate(source.splitlines(), 1):
                        if "valid" in text and (f"['{field}']" in text or f"validated('{field}'" in text):
                            uses.append(Location(p, number))
                for use in uses:
                    add("MG050", "high", f"rule for '{field}' removed but the value is still read", why,
                        line, fix, "base", use, "medium",
                        affected_code=ctx.target.line_text(use.file, use.line))
                if not uses:
                    add("MG050", "medium", f"rule for '{field}' removed", why, line, fix, "base",
                        before=sorted(parts))
                continue
            now, new_line = new[field]
            dropped, added = parts - now, now - parts
            evidence = {"before": sorted(parts), "after": sorted(now)}
            protective = [p for p in dropped if p.startswith(("required", "unique", "exists", "confirmed",
                                                              "max:", "mimes", "email", "in:", "Rule::"))
                          and not any(a.split(":")[0] == p.split(":")[0] for a in added)]
            if protective:
                add("MG051", "medium", f"validation loosened for '{field}'",
                    f"Removed: {', '.join(sorted(protective))}. Invalid data can now reach the application.",
                    new_line, "Confirm the constraint is enforced elsewhere or restore it.", **evidence)
            tighter = [p for p in added if p.startswith(("required", "unique", "exists", "confirmed",
                                                         "email", "in:", "regex", "integer"))]
            old_max, new_max = _bound(parts, "max"), _bound(now, "max")
            old_min, new_min = _bound(parts, "min"), _bound(now, "min")
            if old_max is not None and new_max is not None and new_max < old_max:
                tighter.append(f"max:{new_max:g}")
            if new_min is not None and (old_min is None or new_min > old_min):
                tighter.append(f"min:{new_min:g}")
            if tighter:
                add("MG052", "medium", f"validation tightened for '{field}'",
                    f"New constraints: {', '.join(sorted(tighter))}. Requests that used to pass may now get 422.",
                    new_line, "Check forms and API clients, or version the change.", **evidence)
        for field, (parts, line) in new.items():
            if field not in old and "required" in parts:
                add("MG053", "high", f"new required field '{field}'",
                    "Existing forms and API clients that do not send it will be rejected.", line,
                    "Use 'sometimes' or 'nullable' during rollout, or update every client.",
                    after=sorted(parts))
    return findings
