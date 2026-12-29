"""MG010, MG020-MG023: route changes and route -> controller consistency."""
from __future__ import annotations

from dataclasses import dataclass

from ..findings import Finding, Location
from ..index import Index
from . import Context

VERBS = {"get", "post", "put", "patch", "delete", "options", "any", "match", "view", "redirect"}
RESOURCE_ACTIONS = {"index": "get", "create": "get", "store": "post", "show": "get",
                    "edit": "get", "update": "put", "destroy": "delete"}


@dataclass
class Route:
    verb: str
    uri: str
    name: str | None
    controller: str | None
    action: str | None
    middleware: tuple
    path: str
    line: int


def _strings(lit: dict | None) -> list[str]:
    if not lit:
        return []
    if lit["t"] in ("str", "class"):
        return [lit["v"]]
    if lit["t"] == "array":
        return [s for _, v in lit["v"] for s in _strings(v)]
    return []


def extract(index: Index) -> list[Route]:
    routes: list[Route] = []
    for path, php in index.files.items():
        if not path.startswith("routes/"):
            continue
        chains = [c for c in php.chains if c.root["kind"] == "static" and c.root["name"].endswith("Route")]
        groups = []
        for chain in chains:
            if any(s["name"] == "group" for s in chain.segs):
                attrs = {"prefix": "", "name": "", "middleware": [], "controller": None}
                for seg in chain.segs:
                    args = seg["args"] or []
                    if seg["name"] in ("prefix", "name", "as") and args:
                        attrs["prefix" if seg["name"] == "prefix" else "name"] = "".join(_strings(args[0]))
                    elif seg["name"] == "middleware":
                        attrs["middleware"] += [s for a in args for s in _strings(a)]
                    elif seg["name"] == "controller" and args:
                        attrs["controller"] = args[0].get("v")
                    elif seg["name"] == "group" and args and args[0]["t"] == "array":
                        for key, value in args[0]["v"]:
                            k = (key or {}).get("v")
                            if k in ("prefix", "as"):
                                attrs["prefix" if k == "prefix" else "name"] = "".join(_strings(value))
                            elif k == "middleware":
                                attrs["middleware"] += _strings(value)
                groups.append((chain.pos, chain.end, attrs))
        for chain in chains:
            head = chain.segs[0] if chain.segs else None
            call = next((s for s in chain.segs if s["name"] in VERBS | {"resource", "apiResource"}), None)
            if not head or not call or any(s["name"] == "group" for s in chain.segs):
                continue
            outer = sorted((g for g in groups if g[0] < chain.pos and chain.end <= g[1]), key=lambda g: g[0])
            prefix = "/".join(a["prefix"].strip("/") for _, _, a in outer if a["prefix"])
            name_prefix = "".join(a["name"] for _, _, a in outer)
            middleware = [m for _, _, a in outer for m in a["middleware"]]
            group_controller = next((a["controller"] for _, _, a in reversed(outer) if a["controller"]), None)
            args = call["args"] or []
            name, only, excluded = None, None, []
            for seg in chain.segs:
                values = [s for a in (seg["args"] or []) for s in _strings(a)]
                if seg["name"] == "name" and values:
                    name = values[0]
                elif seg["name"] == "middleware":
                    middleware += values
                elif seg["name"] == "only":
                    only = values
                elif seg["name"] == "except":
                    excluded = values
            uri_index = 1 if call["name"] == "match" else 0
            if len(args) <= uri_index or args[uri_index]["t"] != "str":
                continue
            uri = "/".join(x for x in (prefix, args[uri_index]["v"].strip("/")) if x) or "/"
            if call["name"] in ("resource", "apiResource"):
                controller = args[1].get("v") if len(args) > 1 else None
                base = args[0]["v"].strip("/").replace("/", ".")
                for action, verb in RESOURCE_ACTIONS.items():
                    if call["name"] == "apiResource" and action in ("create", "edit"):
                        continue
                    if (only is not None and action not in only) or action in excluded:
                        continue
                    suffix = {"create": "/create", "show": "/{id}", "edit": "/{id}/edit",
                              "update": "/{id}", "destroy": "/{id}"}.get(action, "")
                    routes.append(Route(verb, uri + suffix, f"{name_prefix}{base}.{action}", controller,
                                        action, tuple(middleware), path, call["line"]))
                continue
            controller = action = None
            handler = args[uri_index + 1] if len(args) > uri_index + 1 else None
            if handler and handler["t"] == "array" and len(handler["v"]) == 2:
                controller, action = handler["v"][0][1].get("v"), handler["v"][1][1].get("v")
            elif handler and handler["t"] == "class":
                controller, action = handler["v"], "__invoke"
            elif handler and handler["t"] == "str":
                if "@" in handler["v"]:
                    controller, action = handler["v"].split("@", 1)
                    controller = index.by_short(controller) or controller
                else:
                    controller, action = group_controller, handler["v"]
            routes.append(Route(call["name"], uri, name_prefix + name if name else None,
                                controller, action, tuple(middleware), path, call["line"]))
    return routes


def run(ctx: Context) -> list[Finding]:
    before, after = extract(ctx.base), extract(ctx.target)
    findings: list[Finding] = []
    target = ctx.target

    # MG010: a route that points at a missing controller or method.
    old_broken = {(r.controller, r.action) for r in before
                  if r.controller in ctx.base.classes and not ctx.base.has_method(r.controller, r.action)}
    for route in after:
        cls = route.controller
        if not cls or (cls, route.action) in old_broken:
            continue
        missing_class = cls not in target.classes and cls in ctx.base.classes
        missing_method = cls in target.classes and not target.has_method(cls, route.action)
        if not (missing_class or missing_method):
            continue
        old = ctx.base.classes.get(cls)
        method = old.methods.get(route.action) if old else None
        changed = (Location(old.path, method.line if method else old.line, "base")
                   if old and ctx.change_for(old.path) else Location(route.path, route.line))
        findings.append(Finding(
            "MG010", "critical",
            f"Route {route.verb.upper()} {route.uri} points to missing {cls.rsplit(chr(92), 1)[-1]}::{route.action}()",
            "Requests to this route will fail with a server error.", changed,
            Location(route.path, route.line), "Restore the action or update the route definition.",
            "high", "confirmed_error", {"affected_code": target.line_text(route.path, route.line)}))

    after_by_key = {(r.verb, r.uri): r for r in after}
    after_names = {r.name for r in after if r.name}
    for route in before:
        now = after_by_key.get((route.verb, route.uri))
        evidence = {"before": ctx.base.line_text(route.path, route.line)}
        old_location = Location(route.path, route.line, "base")
        if now is None:
            findings.append(Finding(
                "MG021", "medium", f"Route {route.verb.upper()} {route.uri} was removed or changed",
                "Clients, links or redirects using this verb and URI will get 404/405.",
                old_location, old_location, "Keep the old route, redirect it, or update all consumers.",
                "medium", evidence=evidence))
        else:
            lost = [m for m in route.middleware if m not in now.middleware]
            if lost:
                guard = any(m.startswith(("auth", "can:", "verified", "throttle", "signed")) for m in lost)
                findings.append(Finding(
                    "MG022", "high" if guard else "medium",
                    f"Middleware removed from {route.verb.upper()} {route.uri}: {', '.join(lost)}",
                    "The route is no longer protected by this middleware at route level.",
                    Location(now.path, now.line), Location(now.path, now.line),
                    "Confirm the protection now happens elsewhere, or restore the middleware.",
                    "medium", evidence={**evidence, "after": target.line_text(now.path, now.line)}))
        if route.name and route.name not in after_names:
            findings.extend(_name_users(ctx, route, old_location, evidence))
    return findings


def _name_users(ctx: Context, route: Route, changed: Location, evidence: dict) -> list[Finding]:
    out = []
    for path, php in ctx.target.files.items():
        for chain in php.chains:
            calls = []
            if chain.root["kind"] == "func" and chain.root["name"] in ("route", "to_route"):
                calls.append((chain.root.get("args"), chain.line))
            calls += [(s["args"], s["line"]) for s in chain.segs if s["name"] == "route" and s["args"]]
            for args, line in calls:
                if args and args[0].get("v") == route.name:
                    out.append(Finding(
                        "MG020", "critical", f"Route name '{route.name}' no longer exists but is still used",
                        "Generating this URL throws RouteNotFoundException.", changed,
                        Location(path, line), "Restore the route name or update this reference.",
                        "high", "confirmed_error",
                        {**evidence, "affected_code": ctx.target.line_text(path, line)}))
    return out
