"""Builds PhpFile facts from a token stream (the built-in parser backend)."""
from __future__ import annotations

from .model import Chain, ClassInfo, Method, PhpFile

_NAMES = {"T_STRING", "T_NAME_QUALIFIED", "T_NAME_FULLY_QUALIFIED", "T_NAME_RELATIVE"}
_ARROWS = {"->", "?->"}
_OPEN = {"(": ")", "[": "]", "{": "}", "${": "}", "{$": "}", "#[": "]"}
_BUILTIN_TYPES = {"self", "static", "parent", "int", "string", "bool", "float", "array", "object",
                  "mixed", "void", "null", "false", "true", "iterable", "callable", "never"}


class _Builder:
    def __init__(self, path: str, tokens: list):
        self.f = PhpFile(path=path)
        self.kind = [t[0] for t in tokens]
        self.text = [t[1] for t in tokens]
        self.line = [t[2] for t in tokens]
        self.n = len(tokens)
        self.match: dict[int, int] = {}
        stack = []
        for i, t in enumerate(self.text):
            if t in _OPEN:
                stack.append(i)
            elif t in (")", "]", "}") and stack:
                opener = stack.pop()
                self.match[opener] = i
                self.match[i] = opener

    def t(self, i: int) -> str:
        return self.text[i] if 0 <= i < self.n else ""

    def k(self, i: int) -> str:
        return self.kind[i] if 0 <= i < self.n else ""

    # ---- names ---------------------------------------------------------
    def resolve(self, name: str) -> str:
        if name.startswith("\\"):
            return name[1:]
        low = name.lower()
        if low in _BUILTIN_TYPES:
            return low
        head, _, tail = name.partition("\\")
        if head in self.f.imports:
            return self.f.imports[head] + ("\\" + tail if tail else "")
        return f"{self.f.namespace}\\{name}" if self.f.namespace else name

    def imports(self) -> None:
        i, depth = 0, 0
        while i < self.n:
            t = self.text[i]
            if self.k(i) == "T_NAMESPACE" and self.k(i + 1) in _NAMES:
                self.f.namespace = self.t(i + 1)
            elif t == "{" and not (i >= 2 and self.k(i - 2) == "T_NAMESPACE"):
                depth += 1
            elif t == "}":
                depth -= 1
            elif self.k(i) == "T_USE" and depth <= 0 and self.t(i + 1) != "(":
                j, prefix, name, alias = i + 1, "", "", None
                while j < self.n and self.t(j) != ";":
                    if self.t(j) == "{":
                        prefix, name = name.rstrip("\\") + "\\", ""
                    elif self.t(j) in (",", "}"):
                        self._import(prefix, name, alias)
                        name, alias = "", None
                    elif self.k(j) == "T_AS":
                        alias = self.t(j + 1)
                        j += 1
                    elif self.k(j) in _NAMES or self.k(j) == "T_NS_SEPARATOR":
                        name += self.t(j)
                    j += 1
                self._import(prefix, name, alias)
                i = j
            i += 1

    def _import(self, prefix: str, name: str, alias: str | None) -> None:
        if name:
            full = (prefix + name).lstrip("\\")
            self.f.imports[alias or full.rsplit("\\", 1)[-1]] = full
            self.f.class_refs.append((full, 0))

    # ---- literals ------------------------------------------------------
    def split(self, start: int, end: int) -> list[tuple[int, int]]:
        """Split tokens [start, end) on top-level commas."""
        parts, i, first = [], start, start
        while i < end:
            if self.text[i] in _OPEN and i in self.match:
                i = self.match[i]
            elif self.text[i] == ",":
                parts.append((first, i))
                first = i + 1
            i += 1
        if first < end:
            parts.append((first, end))
        return parts

    def literal(self, a: int, b: int) -> dict:
        """Describe the expression in tokens [a, b)."""
        line = self.line[a] if a < self.n else 0
        if b - a == 1:
            if self.kind[a] == "T_CONSTANT_ENCAPSED_STRING":
                return {"t": "str", "v": self.text[a][1:-1], "line": line}
            if self.kind[a] in ("T_LNUMBER", "T_DNUMBER"):
                return {"t": "num", "v": self.text[a], "line": line}
            if self.kind[a] == "T_VARIABLE":
                return {"t": "var", "v": self.text[a][1:], "line": line}
        if b - a == 3 and self.t(a + 1) == "::" and self.t(a + 2) == "class":
            return {"t": "class", "v": self.resolve(self.t(a)), "line": line}
        opener = a if self.t(a) == "[" else a + 1 if self.kind[a] == "T_ARRAY" else None
        if opener is not None and self.match.get(opener) == b - 1:
            items = []
            for x, y in self.split(opener + 1, b - 1):
                arrow, i = None, x
                while i < y:
                    if self.text[i] in _OPEN and i in self.match:
                        i = self.match[i]
                    elif self.kind[i] == "T_DOUBLE_ARROW":
                        arrow = i
                        break
                    elif self.kind[i] in ("T_FN", "T_FUNCTION"):
                        break
                    i += 1
                if arrow is None:
                    items.append([None, self.literal(x, y)])
                else:
                    items.append([self.literal(x, arrow), self.literal(arrow + 1, y)])
            return {"t": "array", "v": items, "line": line}
        return {"t": "other", "v": "".join(self.text[a:b])[:300], "line": line}

    # ---- declarations --------------------------------------------------
    def classes(self) -> None:
        kinds = {"T_CLASS": "class", "T_TRAIT": "trait", "T_INTERFACE": "interface", "T_ENUM": "enum"}
        for i in range(self.n):
            if self.kind[i] not in kinds or self.t(i - 1) == "::":
                continue
            anonymous = self.k(i + 1) != "T_STRING"
            if anonymous and not (self.kind[i] == "T_CLASS" and self.t(i - 1) == "new"):
                continue
            j, extends = i + 1, None
            while j < self.n and self.t(j) != "{":
                if self.t(j) == "(" and j in self.match:
                    j = self.match[j]
                elif self.kind[j] == "T_EXTENDS":
                    extends = self.resolve(self.t(j + 1))
                j += 1
            if j not in self.match:
                continue
            name = f"anonymous@{self.line[i]}" if anonymous else self.resolve(self.t(i + 1))
            info = ClassInfo(fqcn=name, kind=kinds[self.kind[i]], line=self.line[i],
                             end_line=self.line[self.match[j]], extends=extends, path=self.f.path)
            self.body(info, j, self.match[j])
            self.f.classes.append(info)

    def body(self, info: ClassInfo, opener: int, closer: int) -> None:
        i, mods, start = opener + 1, set(), opener + 1
        while i < closer:
            kind, t = self.kind[i], self.text[i]
            if t in ("private", "protected", "public", "static", "abstract"):
                mods.add(t)
            elif kind == "T_USE":
                j = i + 1
                while j < closer and self.t(j) not in (";", "{"):
                    if self.k(j) in _NAMES:
                        info.traits.append(self.resolve(self.t(j)))
                    j += 1
                i = self.match.get(j, j) if self.t(j) == "{" else j
                mods = set()
            elif kind == "T_FUNCTION":
                i = self.method(info, i, mods)
                mods, start = set(), i + 1
            elif kind == "T_VARIABLE":
                j = i + 1
                while j < closer and self.t(j) != ";":
                    j = self.match.get(j, j) if self.t(j) in _OPEN else j
                    j += 1
                types = [self.resolve(self.t(x)) for x in range(start, i) if self.k(x) in _NAMES]
                info.props[t[1:]] = {
                    "line": self.line[i], "type": types[-1] if types else None,
                    "value": self.literal(i + 2, j) if self.t(i + 1) == "=" else None,
                }
                i, mods, start = j, set(), j + 1
            elif t == ";":
                mods, start = set(), i + 1
            elif t in _OPEN and i in self.match:
                i = self.match[i]
                if t == "#[":
                    start = i + 1
            i += 1

    def method(self, info: ClassInfo, i: int, mods: set) -> int:
        j = i + 1
        if self.t(j) == "&":
            j += 1
        name, paren = self.t(j), j + 1
        if paren not in self.match:
            return j
        close = self.match[paren]
        params = []
        for a, b in self.split(paren + 1, close):
            var = next((x for x in range(a, b) if self.kind[x] == "T_VARIABLE"), None)
            if var is None:
                continue
            types = [self.resolve(self.t(x)) for x in range(a, var)
                     if self.k(x) in _NAMES and self.t(x + 1) != "("]
            rest = self.text[a:b]
            params.append({"name": self.text[var][1:], "type": types[0] if types else None,
                           "optional": "=" in self.text[var:b] or "..." in rest})
            if any(m in rest for m in ("private", "protected", "public", "readonly")):
                info.props[self.text[var][1:]] = {
                    "line": self.line[var], "type": types[0] if types else None, "value": None}
        k, ret = close + 1, None
        while k < self.n and self.t(k) not in ("{", ";"):
            if self.k(k) in _NAMES or self.k(k) in ("T_STATIC", "T_ARRAY"):
                ret = ret or self.resolve(self.t(k))
            k += 1
        end = self.match.get(k, k) if self.t(k) == "{" else k
        method = Method(
            name=name, line=self.line[i], end_line=self.line[min(end, self.n - 1)],
            visibility=next((v for v in ("private", "protected") if v in mods), "public"),
            static="static" in mods, params=params, return_type=ret,
            src="".join(self.text[k:end + 1]))
        for x in range(k, end):
            if self.kind[x] == "T_RETURN":
                y = x + 1
                while y < end and self.t(y) != ";":
                    y = self.match.get(y, y) if self.t(y) in _OPEN else y
                    y += 1
                if y > x + 1:
                    method.returns.append(self.literal(x + 1, y))
        info.methods[name] = method
        return end

    # ---- expressions ---------------------------------------------------
    def chain_at(self, i: int) -> Chain | None:
        kind, prev = self.kind[i], self.t(i - 1)
        if prev in _ARROWS or prev == "::" or self.k(i - 1) == "T_FUNCTION":
            return None
        segs: list[dict] = []
        if kind == "T_VARIABLE":
            root, j = {"kind": "var", "name": self.text[i][1:]}, i + 1
        elif prev == "new" and (kind in _NAMES or kind == "T_STATIC"):
            root, j = {"kind": "new", "name": self.resolve(self.text[i])}, i + 1
            if self.t(j) == "(" and j in self.match:
                j = self.match[j] + 1
        elif (kind in _NAMES or kind == "T_STATIC") and self.t(i + 1) == "::":
            root, j = {"kind": "static", "name": self.resolve(self.text[i])}, i + 1
        elif kind in _NAMES and self.t(i + 1) == "(" and i + 1 in self.match:
            close = self.match[i + 1]
            root = {"kind": "func", "name": self.text[i].lstrip("\\"),
                    "args": [self.literal(a, b) for a, b in self.split(i + 2, close)]}
            j = close + 1
        else:
            return None
        while j < self.n:
            t = self.t(j)
            if (t in _ARROWS or t == "::") and self.t(j + 1) != "{":
                name = self.t(j + 1).lstrip("$")
                seg = {"name": name, "line": self.line[min(j + 1, self.n - 1)], "args": None,
                       "kind": "static" if t == "::" else "prop"}
                j += 2
                if self.t(j) == "(" and j in self.match:
                    close = self.match[j]
                    seg["kind"] = "static" if t == "::" else "method"
                    seg["args"] = [self.literal(a, b) for a, b in self.split(j + 1, close)]
                    j = close + 1
                elif t == "::":
                    seg["kind"] = "const"
                segs.append(seg)
            elif t == "[" and j in self.match:
                close = self.match[j]
                segs.append({"name": "".join(self.text[j + 1:close]), "kind": "index",
                             "args": None, "line": self.line[j]})
                j = close + 1
            else:
                break
        return Chain(line=self.line[i], root=root, segs=segs, pos=i, end=j - 1)

    def chains(self) -> None:
        scopes = []   # (start, end, class, method)
        for c in self.f.classes:
            scopes.extend((m.line, m.end_line, c.fqcn, m.name) for m in c.methods.values())
        for i in range(self.n):
            if self.kind[i] in _NAMES and self.t(i + 1) == "::":
                self.f.class_refs.append((self.resolve(self.text[i]), self.line[i]))
            elif self.kind[i] in _NAMES and self.t(i - 1) == "new":
                self.f.class_refs.append((self.resolve(self.text[i]), self.line[i]))
            chain = self.chain_at(i)
            if chain is None:
                continue
            for lo, hi, cls, meth in scopes:
                if lo <= chain.line <= hi:
                    chain.cls, chain.method = cls, meth
            if chain.cls is None:
                for c in self.f.classes:
                    if c.line <= chain.line <= c.end_line:
                        chain.cls = c.fqcn
            self.context(chain)
            self.f.chains.append(chain)

    def context(self, chain: Chain) -> None:
        start = chain.pos - 1 if chain.root["kind"] == "new" else chain.pos
        before, after = self.t(start - 1), chain.end + 1
        if before == "=" and self.k(start - 2) == "T_VARIABLE" and self.t(after) == ";":
            chain.assigned_to = self.t(start - 2)[1:]
        if before == "(" and self.k(start - 2) == "T_FOREACH" and self.k(after) == "T_AS":
            j, last = after + 1, None
            while j < self.n and self.t(j) != ")":
                if self.kind[j] == "T_VARIABLE":
                    last = self.text[j][1:]
                j += 1
            chain.foreach_var = last or "_"
        if before in ("(", ",") and self.t(after) in (")", ","):
            j = start - 1
            while j >= 0 and self.t(j) != "(":
                j = self.match[j] if self.t(j) in (")", "]", "}") and j in self.match else j - 1
                if self.t(j) in ("[", "{", ";"):
                    return
            if self.k(j - 1) in _NAMES:
                name = self.t(j - 1)
                if self.t(j - 2) == "::":
                    name = f"{self.resolve(self.t(j - 3))}::{name}"
                chain.arg_of = name.lstrip("\\")


def build(path: str, tokens: list) -> PhpFile:
    builder = _Builder(path, tokens)
    builder.imports()
    builder.classes()
    builder.chains()
    return builder.f
