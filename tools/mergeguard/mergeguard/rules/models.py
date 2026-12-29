"""MG030-MG033: model mass assignment, casts and hidden attributes."""
from __future__ import annotations

from ..findings import Finding, Location
from ..index import Index
from ..php.model import ClassInfo
from . import Context, is_model

_WRITES = {"create", "update", "fill", "firstOrCreate", "updateOrCreate", "firstOrNew", "make"}


def _list(cls: ClassInfo, prop: str) -> list[str] | None:
    value = cls.props.get(prop, {}).get("value")
    if not value or value["t"] != "array":
        return None
    return [v["v"] for _, v in value["v"] if v["t"] == "str"]


def _casts(cls: ClassInfo) -> dict[str, str]:
    """Merges the $casts property and the Laravel 11 casts() method."""
    literals = [cls.props.get("casts", {}).get("value")]
    if "casts" in cls.methods:
        literals += cls.methods["casts"].returns
    out = {}
    for lit in literals:
        if lit and lit["t"] == "array":
            for key, value in lit["v"]:
                if key and key["t"] == "str":
                    out[key["v"]] = str(value["v"])
    return out


def _attribute_uses(index: Index, owner: str, attr: str, writes_only: bool):
    for path, php in index.files.items():
        for chain in php.chains:
            for i, cls, how in index.receivers(path, chain):
                seg = chain.segs[i]
                if not (cls in index.classes and index.is_a(cls, owner)):
                    continue
                if not writes_only and seg["kind"] == "prop" and seg["name"] == attr:
                    yield path, seg["line"], how
                if writes_only and seg["name"] in _WRITES:
                    for arg in seg["args"] or []:
                        if arg["t"] == "array":
                            for key, _ in arg["v"]:
                                if key and key.get("v") == attr:
                                    yield path, key["line"], how


def run(ctx: Context) -> list[Finding]:
    findings: list[Finding] = []
    for old, new in ctx.changed_classes():
        if new is None or not is_model(ctx.base, old):
            continue

        def at(prop: str) -> Location:
            if prop in new.props:
                return Location(new.path, new.props[prop]["line"])
            if prop in new.methods:
                return Location(new.path, new.methods[prop].line)
            line = old.props.get(prop, {}).get("line") or getattr(old.methods.get(prop), "line", old.line)
            return Location(old.path, line, "base")

        def add(rule, severity, title, why, changed, affected, fix, confidence, **evidence):
            findings.append(Finding(rule, severity, f"{new.short}: {title}", why, changed, affected,
                                    fix, confidence, evidence=evidence))

        fill_old, fill_new = _list(old, "fillable"), _list(new, "fillable")
        for attr in sorted(set(fill_old or []) - set(fill_new or [])) if fill_new is not None else []:
            uses = list(_attribute_uses(ctx.target, new.fqcn, attr, writes_only=True))
            why = (f"'{attr}' was removed from $fillable. Mass assignment now drops it silently "
                   "(or throws MassAssignmentException in strict mode).")
            fix = f"Restore '{attr}' in $fillable or assign it explicitly."
            for path, line, _ in uses:
                add("MG030", "high", f"'{attr}' is no longer fillable but is mass-assigned", why,
                    at("fillable"), Location(path, line), fix, "high",
                    affected_code=ctx.target.line_text(path, line))
            if not uses:
                add("MG030", "medium", f"'{attr}' is no longer fillable",
                    why + " No literal array using it was found; check $request->validated() writes.",
                    at("fillable"), at("fillable"), fix, "medium", removed=attr)

        guard_old, guard_new = _list(old, "guarded"), _list(new, "guarded")
        if guard_new is not None and guard_old != guard_new:
            opened = guard_new == []
            lost = sorted(set(guard_old or []) - set(guard_new))
            if opened or lost:
                add("MG031", "high", "mass assignment protection was loosened",
                    "$guarded is now empty, so every column can be set from request data." if opened
                    else f"No longer guarded: {', '.join(lost)}.",
                    at("guarded"), at("guarded"), "Guard sensitive columns or use an explicit $fillable.",
                    "high", before=guard_old, after=guard_new)

        casts_old, casts_new = _casts(old), _casts(new)
        for attr, cast in casts_old.items():
            if casts_new.get(attr) == cast:
                continue
            changed = at("casts")
            why = (f"The cast for '{attr}' changed from {cast} to {casts_new.get(attr, 'none')}. "
                   "Code reading it now receives a different PHP type.")
            uses = list(_attribute_uses(ctx.target, new.fqcn, attr, writes_only=False))
            for path, line, how in uses:
                add("MG032", "high", f"cast of '{attr}' changed and the attribute is used", why, changed,
                    Location(path, line), "Keep the cast or update the code that expects the old type.",
                    "high" if how == "typed" else "medium",
                    affected_code=ctx.target.line_text(path, line))
            if not uses:
                add("MG032", "medium", f"cast of '{attr}' changed", why, changed, changed,
                    "Check serialized API output and comparisons.", "medium",
                    before=cast, after=casts_new.get(attr))

        exposed = sorted(set(_list(old, "hidden") or []) - set(_list(new, "hidden") or []))
        if exposed:
            add("MG033", "high", f"attributes are no longer hidden: {', '.join(exposed)}",
                "They will now appear in toArray()/JSON output.", at("hidden"), at("hidden"),
                "Restore them in $hidden unless exposure is intentional.", "high", exposed=exposed)
    return findings
