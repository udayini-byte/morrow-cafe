"""Backend-independent description of a PHP file."""
from __future__ import annotations

from dataclasses import dataclass, field

# Literal values are plain dicts so both parser backends can emit them as JSON:
#   {"t": "str"|"num"|"var"|"other", "v": str, "line": int}
#   {"t": "class", "v": fqcn, "line": int}
#   {"t": "array", "v": [[key_literal|None, value_literal], ...], "line": int}


@dataclass
class Method:
    name: str
    line: int
    end_line: int
    visibility: str = "public"
    static: bool = False
    params: list[dict] = field(default_factory=list)  # name, type, optional
    return_type: str | None = None
    src: str = ""                                     # whitespace-free token text of the body
    returns: list[dict] = field(default_factory=list)  # literal returned by each `return`

    @property
    def required_params(self) -> int:
        return max((i + 1 for i, p in enumerate(self.params) if not p["optional"]), default=0)


@dataclass
class ClassInfo:
    fqcn: str
    kind: str
    line: int
    end_line: int
    extends: str | None = None
    traits: list[str] = field(default_factory=list)
    methods: dict[str, Method] = field(default_factory=dict)
    props: dict[str, dict] = field(default_factory=dict)  # name -> {line, type, value}
    path: str = ""

    @property
    def short(self) -> str:
        return self.fqcn.rsplit("\\", 1)[-1]


@dataclass
class Chain:
    """An expression such as `$user->orders->count()` or `Route::get(..)->name(..)`."""
    line: int
    root: dict                       # kind: var|static|func|new ; name
    segs: list[dict]                 # name, kind: prop|method|static|const|index, args, line
    pos: int = 0                     # start/end token positions, used for nesting
    end: int = 0
    cls: str | None = None           # enclosing class
    method: str | None = None        # enclosing method
    foreach_var: str | None = None   # set when the chain is the subject of a foreach
    assigned_to: str | None = None
    arg_of: str | None = None        # function / Class::method the chain is an argument of


@dataclass
class PhpFile:
    path: str
    namespace: str = ""
    imports: dict[str, str] = field(default_factory=dict)
    classes: list[ClassInfo] = field(default_factory=list)
    chains: list[Chain] = field(default_factory=list)
    class_refs: list[tuple[str, int]] = field(default_factory=list)  # (fqcn, line)
    error: dict | None = None
