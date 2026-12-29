"""Rule registry and the context shared by all rules."""
from __future__ import annotations

from dataclasses import dataclass

from ..gitrepo import FileChange
from ..index import Index
from ..php.model import ClassInfo


@dataclass
class Context:
    base: Index
    target: Index
    changes: list[FileChange]

    def change_for(self, path: str) -> FileChange | None:
        return next((c for c in self.changes if path in (c.path, c.old_path)), None)

    def changed_classes(self):
        """Yields (base ClassInfo, target ClassInfo | None) for classes in changed files."""
        touched = {c.old_path for c in self.changes if c.old_path}
        for name, old in self.base.classes.items():
            if old.path in touched:
                yield old, self.target.classes.get(name)


def is_model(index: Index, info: ClassInfo) -> bool:
    return "\\Models\\" in info.fqcn or any(
        (c.extends or "").endswith(("Eloquent\\Model", "Auth\\User")) for c in index.lineage(info.fqcn))


def all_rules():
    from . import methods, migrations, models, relationships, routes, validation
    return [relationships.run, methods.run, routes.run, models.run, migrations.run, validation.run]
