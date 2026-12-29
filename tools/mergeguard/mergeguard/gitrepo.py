"""Read-only access to a Git repository.

Only object-reading commands are used (rev-parse, merge-base, diff, ls-tree,
cat-file). Nothing is checked out, so no code from the analyzed branches ever
reaches the filesystem as an executable file.
"""
from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from . import MergeGuardError

# Settings that stop a hostile repository config from running programs.
_SAFE_CONFIG = [
    "-c", "core.fsmonitor=false",
    "-c", "core.hooksPath=/dev/null",
    "-c", "core.quotepath=false",
    "-c", "protocol.allow=never",
]
_HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
MAX_FILE_BYTES = 1_000_000


@dataclass
class FileChange:
    status: str                 # added | modified | deleted | renamed
    path: str                   # path on the target side (base side if deleted)
    old_path: str | None        # path on the base side (None if added)
    added_lines: list[int] = field(default_factory=list)
    removed_lines: list[int] = field(default_factory=list)
    patch: str = ""


class GitRepo:
    def __init__(self, path: str | os.PathLike):
        self.path = Path(path).expanduser().resolve()
        if not self.path.is_dir():
            raise MergeGuardError(f"Repository path is not a directory: {self.path}")
        self.root = Path(self._git("rev-parse", "--show-toplevel").decode().strip())

    def _git(self, *args: str, stdin: bytes | None = None) -> bytes:
        env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1",
                   GIT_TERMINAL_PROMPT="0")
        try:
            proc = subprocess.run(
                ["git", "-C", str(self.path), *_SAFE_CONFIG, *args],
                input=stdin, capture_output=True, env=env, timeout=120,
            )
        except FileNotFoundError:
            raise MergeGuardError("git is not installed or not on PATH")
        except subprocess.TimeoutExpired:
            raise MergeGuardError(f"git {args[0]} timed out")
        if proc.returncode != 0:
            message = proc.stderr.decode(errors="replace").strip()
            raise MergeGuardError(f"git {args[0]} failed: {message}")
        return proc.stdout

    def resolve(self, ref: str) -> str:
        if not ref or ref.startswith("-") or any(c.isspace() or c == "\0" for c in ref):
            raise MergeGuardError(f"Invalid branch name: {ref!r}")
        try:
            out = self._git("rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}")
        except MergeGuardError:
            raise MergeGuardError(f"Unknown branch or commit: {ref}")
        return out.decode().strip()

    def merge_base(self, a: str, b: str) -> str:
        return self._git("merge-base", a, b).decode().strip()

    def list_files(self, commit: str) -> list[str]:
        """Regular files only; symlinks and submodules are ignored."""
        out = self._git("ls-tree", "-r", "-z", "--full-tree", commit)
        files = []
        for entry in out.split(b"\0"):
            if entry:
                meta, name = entry.split(b"\t", 1)
                if meta.startswith(b"100"):
                    files.append(name.decode("utf-8", errors="replace"))
        return files

    def read_files(self, commit: str, paths: list[str]) -> dict[str, str]:
        """Batch-read blobs. Missing and oversized files are left out."""
        paths = [p for p in paths if "\n" not in p]
        if not paths:
            return {}
        request = "".join(f"{commit}:{p}\n" for p in paths).encode()
        out = self._git("cat-file", "--batch", stdin=request)
        result, pos = {}, 0
        for path in paths:
            end = out.index(b"\n", pos)
            header = out[pos:end].split()
            pos = end + 1
            if header[-1] == b"missing":
                continue
            size = int(header[-1])
            if header[-2] == b"blob" and size <= MAX_FILE_BYTES:
                result[path] = out[pos:pos + size].decode("utf-8", errors="replace")
            pos += size + 1
        return result

    def diff(self, base: str, target: str) -> list[FileChange]:
        flags = ["--no-ext-diff", "--no-textconv", "--no-color", "--find-renames"]
        raw = self._git("diff", *flags, "--name-status", "-z", base, target)
        parts = [p.decode("utf-8", errors="replace") for p in raw.split(b"\0") if p]
        changes, i = [], 0
        while i < len(parts):
            code = parts[i][0]
            if code in "RC":
                old, new = parts[i + 1], parts[i + 2]
                changes.append(FileChange("renamed" if code == "R" else "added", new,
                                          old if code == "R" else None))
                i += 3
                continue
            path = parts[i + 1]
            status = {"A": "added", "D": "deleted"}.get(code, "modified")
            changes.append(FileChange(status, path, None if status == "added" else path))
            i += 2
        for change in changes:
            if change.path.endswith(".php"):
                self._fill_patch(change, base, target, flags)
        return changes

    def _fill_patch(self, change: FileChange, base: str, target: str, flags: list[str]) -> None:
        paths = sorted({p for p in (change.old_path, change.path) if p})
        patch = self._git("--literal-pathspecs", "diff", *flags, "--unified=0",
                          base, target, "--", *paths).decode("utf-8", errors="replace")
        change.patch = patch
        for line in patch.splitlines():
            m = _HUNK.match(line)
            if m:
                old_start, old_n, new_start, new_n = (int(g) if g else None for g in m.groups())
                old_n = 1 if old_n is None else old_n
                new_n = 1 if new_n is None else new_n
                change.removed_lines.extend(range(old_start, old_start + old_n))
                change.added_lines.extend(range(new_start, new_start + new_n))
