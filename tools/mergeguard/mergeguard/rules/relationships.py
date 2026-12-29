"""MG001-MG004: Eloquent relationship changes."""
from __future__ import annotations

from ..findings import Finding, Location
from ..index import Index, Relation
from ..php.model import Chain
from . import Context

# Methods that exist on a Collection and are normally called on a relation property.
COLLECTION_METHODS = {
    "all", "avg", "chunk", "contains", "count", "countBy", "each", "every", "except", "filter",
    "first", "firstOrFail", "firstWhere", "sole", "flatten", "flatMap", "containsStrict", "sortKeysDesc", "mapInto", "groupBy", "implode", "isEmpty", "isNotEmpty", "keyBy",
    "keys", "last", "map", "mapWithKeys", "max", "min", "pluck", "reduce", "reject", "reverse",
    "slice", "sortBy", "sortByDesc", "sum", "take", "toBase", "unique", "values", "where",
    "whereIn", "whereNotNull", "push", "join", "when", "tap", "sortKeys", "partition",
}
# Methods a single model also has, so calling them says nothing about cardinality.
MODEL_METHODS = {"toArray", "toJson", "load", "loadMissing", "fresh", "refresh", "only",
                 "makeHidden", "makeVisible", "append", "when", "tap"}


def _describe(rel: Relation) -> str:
    return "a collection" if rel.many else "a single model or null"


def _usage(chain: Chain, i: int, old_many: bool, by_string: bool) -> tuple[str, bool] | None:
    """How segment i's value is consumed. Returns (description, is_certain_runtime_error)."""
    nxt = chain.segs[i + 1] if i + 1 < len(chain.segs) else None
    arg_of = chain.arg_of if nxt is None else None
    if old_many:  # collection -> single
        if nxt is None:
            if chain.foreach_var:
                return "iterates over it with foreach", False
            if arg_of in ("count", "sizeof"):
                return f"passes it to {arg_of}()", True
            if arg_of and (arg_of.endswith("::collection") or arg_of == "collect"):
                return f"passes it to {arg_of.rsplit(chr(92), 1)[-1]}()", False
            if arg_of and arg_of.startswith("array_"):
                return f"passes it to {arg_of}()", True
            return None
        if by_string:
            return None
        if nxt["kind"] == "index":
            return "reads it by array index", False
        if nxt["kind"] == "method" and nxt["name"] in COLLECTION_METHODS - MODEL_METHODS:
            return f"calls the collection method {nxt['name']}() on it", False
        return None
    # single -> collection
    if by_string or nxt is None:
        return None
    if nxt["kind"] == "prop":
        return f"reads the model attribute '{nxt['name']}' from it", True
    if nxt["kind"] == "method" and nxt["name"] not in COLLECTION_METHODS | MODEL_METHODS:
        return f"calls the model method {nxt['name']}() on it", True
    return None


def _explain(rel_old: Relation, rel_new: Relation, what: str) -> str:
    base = (f"`{rel_new.name}` now returns {_describe(rel_new)} instead of {_describe(rel_old)}. "
            f"This code {what}. ")
    if rel_old.many:
        return base + ("On a single model this either fails (no related row gives null) or silently "
                       "does the wrong thing (foreach walks the model's public properties, and query "
                       "methods run against the whole table).")
    return base + "A collection does not have the attributes or methods of a single model."


def _affected(index: Index, rel: Relation, new: Relation):
    """Yields (path, line, usage text, certain, confidence)."""
    same_name = {owner for owner, name in index.relations if name == rel.name}
    for path, php in index.files.items():
        aliases: dict[tuple, str] = {}
        for chain in php.chains:
            scope = (chain.cls, chain.method)
            hits = []
            # direct property access, e.g. $user->orders
            for i, owner, how in index.receivers(path, chain):
                seg = chain.segs[i]
                by_string = (seg["kind"] == "method" and seg["name"] == "whenLoaded" and seg["args"]
                             and seg["args"][0].get("v") == rel.name)
                if not by_string and not (seg["kind"] == "prop" and seg["name"] == rel.name):
                    continue
                if owner and owner in index.classes:
                    if not index.is_a(owner, rel.owner):
                        continue
                    confidence = "high" if how == "typed" else "medium"
                elif owner is None and same_name == {rel.owner}:
                    confidence = "low"
                else:
                    continue
                hits.append((i, confidence, bool(by_string)))
            for i, confidence, by_string in hits:
                usage = _usage(chain, i, rel.many, by_string)
                if usage:
                    yield path, chain.segs[i]["line"], usage[0], usage[1], confidence
                if chain.assigned_to and i == len(chain.segs) - 1:
                    aliases[(*scope, chain.assigned_to)] = confidence
            # a variable that was assigned from the relation earlier in the same method
            key = (*scope, chain.root.get("name"))
            if chain.root["kind"] == "var" and key in aliases and not hits:
                probe = Chain(line=chain.line, root=chain.root, pos=chain.pos,
                              segs=[{"name": rel.name, "kind": "prop", "args": None, "line": chain.line},
                                    *chain.segs],
                              foreach_var=chain.foreach_var, arg_of=chain.arg_of)
                usage = _usage(probe, 0, rel.many, False)
                if usage:
                    yield (path, chain.line, f"{usage[0]} (via ${chain.root['name']})",
                           usage[1], aliases[key])


def run(ctx: Context) -> list[Finding]:
    findings: list[Finding] = []
    for key, old in ctx.base.relations.items():
        owner, name = key
        change = ctx.change_for(old.path)
        if not change or owner not in ctx.target.classes:
            continue
        new = ctx.target.relation(owner, name)
        model = owner.rsplit("\\", 1)[-1]
        before = ctx.base.line_text(old.path, old.line)

        if new is None:
            if ctx.target.has_method(owner, name):
                continue
            findings.extend(_removed(ctx, old, before))
            continue
        if (old.type, old.args) == (new.type, new.args):
            continue

        changed = Location(new.path, new.line)
        after = ctx.target.line_text(new.path, new.line)
        if old.many == new.many:
            findings.append(Finding(
                "MG003", "medium", f"{model}::{name} relationship definition changed",
                f"The relationship changed from {old.type} to {new.type} or uses different keys/target. "
                "Queries may return different rows.",
                changed, changed, "Check keys, the pivot/foreign columns and add a test for this relation.",
                "medium", evidence={"before": before, "after": after}))
            continue

        count = 0
        for path, line, what, certain, confidence in _affected(ctx.target, old, new):
            count += 1
            confirmed = certain and confidence == "high"
            fix = (f"Keep `{name}` as {old.type} and add a separate {new.type} relation "
                   f"(for example `latest{model if not new.related else new.related.rsplit(chr(92), 1)[-1]}`), "
                   "or update this usage to handle the new return type.")
            findings.append(Finding(
                "MG001", "critical" if confirmed else "high" if confidence != "low" else "medium",
                f"{model}::{name} changed from {old.type} to {new.type}; this code {what}",
                _explain(old, new, what), changed, Location(path, line), fix, confidence,
                "confirmed_error" if confirmed else "potential_risk",
                {"before": before, "after": after, "affected_code": ctx.target.line_text(path, line),
                 "affected_file_changed_in_pr": ctx.change_for(path) is not None}))
        if not count:
            findings.append(Finding(
                "MG001", "medium", f"{model}::{name} changed from {old.type} to {new.type}",
                f"The property now returns {_describe(new)} instead of {_describe(old)}. No incompatible "
                "usage was found, but dynamic access and API consumers cannot be checked statically.",
                changed, changed, "Search API clients and tests for this relation before merging.",
                "low", evidence={"before": before, "after": after}))
    return findings


def _removed(ctx: Context, old: Relation, before: str) -> list[Finding]:
    out = []
    changed = Location(old.path, old.line, "base")
    model = old.owner.rsplit("\\", 1)[-1]
    for path, php in ctx.target.files.items():
        for chain in php.chains:
            spots = []
            for i, owner, how in ctx.target.receivers(path, chain):
                seg = chain.segs[i]
                if owner in ctx.target.classes and ctx.target.is_a(owner, old.owner):
                    strings = [a.get("v", "") for a in (seg["args"] or []) if a["t"] == "str"]
                    loads = seg["name"] in ("with", "load", "loadMissing", "whenLoaded", "has",
                                            "whereHas", "withCount", "loadCount")
                    if (seg["name"] == old.name and seg["kind"] in ("prop", "method")) or (
                            loads and any(s.split(".")[0].split(":")[0] == old.name for s in strings)):
                        spots.append((seg["line"], how))
            for line, how in spots:
                sure = how == "typed"
                out.append(Finding(
                    "MG002", "critical" if sure else "high",
                    f"{model}::{old.name} relationship was removed or renamed but is still used",
                    f"`{old.name}` no longer exists on {model}. Property access returns null and method "
                    "or eager-load access throws.",
                    changed, Location(path, line), f"Restore `{old.name}` or update this reference.",
                    "high" if sure else "medium", "confirmed_error" if sure else "potential_risk",
                    {"before": before, "affected_code": ctx.target.line_text(path, line)}))
    return out
