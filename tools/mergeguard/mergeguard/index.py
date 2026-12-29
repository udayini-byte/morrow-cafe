"""Cross-file index of one revision, with light-weight type inference."""
from __future__ import annotations

from dataclasses import dataclass

from .php.model import Chain, ClassInfo, Method, PhpFile

# Eloquent relation method -> does the property return a collection?
RELATIONS = {
    "hasOne": False, "belongsTo": False, "morphOne": False, "morphTo": False,
    "hasOneThrough": False, "hasMany": True, "belongsToMany": True, "morphMany": True,
    "morphToMany": True, "morphedByMany": True, "hasManyThrough": True,
}
# Static / builder calls that return one model instance.
_SINGLE = {"find", "findOrFail", "first", "firstOrFail", "create", "firstOrCreate",
           "updateOrCreate", "firstWhere", "make", "sole", "firstOrNew"}


@dataclass
class Relation:
    owner: str
    name: str
    type: str
    related: str | None
    args: list
    line: int
    path: str

    @property
    def many(self) -> bool:
        return RELATIONS[self.type]


def relation_of(cls: ClassInfo, method: Method) -> Relation | None:
    for ret in method.returns:
        if ret["t"] != "other":
            continue
        code = ret["v"]
        for name in RELATIONS:
            marker = f"$this->{name}("
            if code.startswith(marker):
                inner = code[len(marker):]
                first = inner.split(",")[0].split(")")[0]
                related = first[:-7].lstrip("\\") if first.endswith("::class") else None
                return Relation(cls.fqcn, method.name, name, related, [code], ret["line"], cls.path)
    return None


class Index:
    def __init__(self, files: dict[str, PhpFile], sources: dict[str, str]):
        self.files = files
        self.sources = sources
        self.classes: dict[str, ClassInfo] = {}
        for f in files.values():
            for c in f.classes:
                self.classes.setdefault(c.fqcn, c)
        self.relations: dict[tuple[str, str], Relation] = {}
        for c in self.classes.values():
            for m in c.methods.values():
                rel = relation_of(c, m)
                if rel:
                    if rel.related and "\\" not in rel.related:
                        rel.related = self.qualify(rel.related, c)
                    self.relations[(c.fqcn, m.name)] = rel
        self._scopes: dict[tuple, list[Chain]] = {}
        for path, f in files.items():
            for chain in f.chains:
                self._scopes.setdefault((path, chain.cls, chain.method), []).append(chain)

    def qualify(self, short: str, context: ClassInfo) -> str:
        f = self.files.get(context.path)
        if f and short in f.imports:
            return f.imports[short]
        if f and f"{f.namespace}\\{short}" in self.classes:
            return f"{f.namespace}\\{short}"
        return self.by_short(short) or short

    def by_short(self, short: str) -> str | None:
        hits = [n for n in self.classes if n.rsplit("\\", 1)[-1].lower() == short.lower()]
        models = [n for n in hits if "\\Models\\" in n]
        hits = models or hits
        return hits[0] if len(hits) == 1 else None

    def line_text(self, path: str, line: int) -> str:
        lines = self.sources.get(path, "").splitlines()
        return lines[line - 1].strip()[:200] if 0 < line <= len(lines) else ""

    def lineage(self, fqcn: str) -> list[ClassInfo]:
        """The class, its parents and their traits (only those inside the project)."""
        seen, queue, out = set(), [fqcn], []
        while queue:
            name = queue.pop(0)
            if name in seen or name not in self.classes:
                continue
            seen.add(name)
            info = self.classes[name]
            out.append(info)
            queue.extend(info.traits)
            if info.extends:
                queue.append(info.extends)
        return out

    def is_a(self, fqcn: str, ancestor: str) -> bool:
        return fqcn == ancestor or any(c.fqcn == ancestor for c in self.lineage(fqcn))

    def has_method(self, fqcn: str, name: str) -> bool:
        return any(name in c.methods for c in self.lineage(fqcn))

    def relation(self, fqcn: str, name: str) -> Relation | None:
        for c in self.lineage(fqcn):
            if (c.fqcn, name) in self.relations:
                return self.relations[(c.fqcn, name)]
        return None

    # ---- type inference ------------------------------------------------
    def var_type(self, path: str, chain: Chain, name: str, depth: int = 0) -> tuple[str | None, str]:
        """Returns (class, how): how is 'typed' (from code) or 'named' (guessed from the name)."""
        cls = self.classes.get(chain.cls) if chain.cls else None
        if name == "this" and cls:
            if cls.short.endswith(("Resource", "Collection")) and "\\Resources" in cls.fqcn:
                model = self.by_short(cls.short.removesuffix("Resource").removesuffix("Collection"))
                if model:
                    return model, "named"
            return cls.fqcn, "typed"
        if depth < 4:
            found: tuple[str | None, str] | None = None
            for other in self._scopes.get((path, chain.cls, chain.method), []):
                if other.pos >= chain.pos:
                    continue
                if other.assigned_to == name:
                    found = self.expr_type(path, other, depth + 1)
                elif other.foreach_var == name:
                    found = self.expr_type(path, other, depth + 1)
            if found and found[0]:
                return found
        if cls and chain.method in cls.methods:
            for p in cls.methods[chain.method].params:
                if p["name"] == name and p["type"]:
                    return p["type"], "typed"
        guess = self.by_short(name)
        return (guess, "named") if guess else (None, "unknown")

    def expr_type(self, path: str, chain: Chain, depth: int = 0) -> tuple[str | None, str]:
        """Element type of a whole expression (for collections, the item class)."""
        cls, how, start = self.root_type(path, chain, depth)
        for seg in chain.segs[start:]:
            if cls is None:
                break
            rel = self.relation(cls, seg["name"])
            if rel:
                cls = rel.related
            elif seg["kind"] in ("prop",):
                declared = next((c.props[seg["name"]]["type"] for c in self.lineage(cls)
                                 if seg["name"] in c.props), None)
                cls = declared
        return cls, how

    def root_type(self, path: str, chain: Chain, depth: int = 0) -> tuple[str | None, str, int]:
        """Returns (class of the root, how, index of the first unconsumed segment)."""
        root, segs = chain.root, chain.segs
        names = [s["name"] for s in segs]
        if root["kind"] == "new":
            return root["name"], "typed", 0
        if root["kind"] == "func" and root["name"] == "auth" and "user" in names:
            return self.by_short("User"), "typed", names.index("user") + 1
        if root["kind"] == "static":
            target = root["name"]
            if target in ("self", "static") and chain.cls:
                target = chain.cls
            if target == "parent" and chain.cls in self.classes:
                target = self.classes[chain.cls].extends or target
            if target.endswith("Auth") and names[:1] == ["user"]:
                return self.by_short("User"), "typed", 1
            if target in self.classes:
                for i, s in enumerate(segs):
                    if s["name"] in _SINGLE or s["name"] in ("all", "get", "paginate"):
                        return target, "typed", i + 1
                return target, "typed", 0
            return target, "typed", 0
        if root["kind"] == "var":
            if names[:1] == ["user"] and segs[0]["kind"] == "method" and root["name"] == "request":
                return self.by_short("User"), "typed", 1
            cls, how = self.var_type(path, chain, root["name"], depth)
            return cls, how, 0
        return None, "unknown", 0

    def receivers(self, path: str, chain: Chain):
        """Yields (segment index, class of the object the segment is applied to, how)."""
        cls, how, start = self.root_type(path, chain)
        if chain.root["kind"] == "static":
            own = chain.cls if chain.root["name"] in ("self", "static") else chain.root["name"]
            for i in range(start):
                yield i, own, "typed"
        for i in range(start, len(chain.segs)):
            seg = chain.segs[i]
            yield i, cls, how
            if cls is None:
                continue
            rel = self.relation(cls, seg["name"])
            if rel:
                cls = rel.related
            elif seg["kind"] == "prop":
                cls = next((c.props[seg["name"]]["type"] for c in self.lineage(cls)
                            if seg["name"] in c.props), None)
            elif not (seg["name"] in _SINGLE or seg["name"] in ("where", "with", "query", "latest", "load", "fresh")):
                method = next((c.methods[seg["name"]] for c in self.lineage(cls)
                               if seg["name"] in c.methods), None)
                ret = method.return_type if method else None
                cls = cls if ret in ("self", "static") else ret if ret in self.classes else None
