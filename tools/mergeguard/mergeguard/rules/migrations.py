"""MG040-MG042: dangerous operations in migrations' up() method."""
from __future__ import annotations

import re

from ..findings import Finding, Location
from . import Context

_COLUMN_TYPES = {"string", "integer", "bigInteger", "unsignedBigInteger", "unsignedInteger", "boolean",
                 "text", "longText", "decimal", "float", "date", "dateTime", "timestamp", "json",
                 "uuid", "enum", "char", "foreignId", "foreignUuid", "tinyInteger", "smallInteger"}


def _column_refs(ctx: Context, column: str):
    """Places that mention a column by name or attribute (excluding migrations)."""
    pattern = re.compile(rf"(->\s*{re.escape(column)}\b(?!\s*\()|['\"](\w+\.)?{re.escape(column)}['\"])")
    for path, source in ctx.target.sources.items():
        if path.startswith("database/migrations/"):
            continue
        for number, text in enumerate(source.splitlines(), 1):
            if pattern.search(text):
                yield path, number


def run(ctx: Context) -> list[Finding]:
    findings: list[Finding] = []
    for change in ctx.changes:
        if not change.path.startswith("database/migrations/") or not change.path.endswith(".php"):
            continue
        if change.status in ("deleted", "modified", "renamed"):
            where = Location(change.old_path, 1, "base") if change.status == "deleted" else Location(change.path, 1)
            findings.append(Finding(
                "MG042", "high", f"Existing migration was {change.status}",
                "Databases that already ran this migration will not run it again, so environments drift apart.",
                where, where, "Leave the old migration alone and add a new one.", "high",
                evidence={"file": change.old_path}))
        php = ctx.target.files.get(change.path)
        if not php or php.error:
            continue
        chains = [c for c in php.chains if c.method == "up"]
        schema = [c for c in chains if c.root["kind"] == "static" and c.root["name"].endswith("Schema") and c.segs]

        def add(severity, title, why, line, fix, confidence="high", column=None):
            changed = Location(change.path, line)
            evidence = {"code": ctx.target.line_text(change.path, line)}
            refs = list(_column_refs(ctx, column))[:15] if column else []
            for path, number in refs or [(change.path, line)]:
                findings.append(Finding(
                    "MG040", severity, title, why, changed, Location(path, number), fix,
                    confidence if not refs else "medium",
                    evidence={**evidence, "affected_code": ctx.target.line_text(path, number)}))

        for chain in chains:
            if chain.root["kind"] == "static" and chain.root["name"].endswith("DB") and chain.segs:
                args = chain.segs[0]["args"] or []
                sql = str(args[0]["v"]) if args else ""
                if re.search(r"\b(drop|truncate|alter|delete|rename)\b", sql, re.I):
                    add("high", "Raw destructive SQL in migration", "This can lose data or lock tables.",
                        chain.line, "Review the SQL, back up data and provide a rollback.", "medium")

        for chain in schema:
            head = next((s for s in chain.segs
                         if s["name"] in ("table", "drop", "dropIfExists", "rename")), chain.segs[0])
            args = head["args"] or []
            table = args[0]["v"] if args and args[0]["t"] == "str" else "?"
            if head["name"] in ("drop", "dropIfExists"):
                add("critical", f"Migration drops table '{table}'", "All rows in the table are lost.",
                    chain.line, "Migrate data first and drop in a later release.")
            elif head["name"] == "rename":
                add("high", f"Migration renames table '{table}'", "Code and queries using the old name fail.",
                    chain.line, "Update models and queries, or deploy in expand/contract steps.")
            if head["name"] != "table":
                continue
            for inner in schema_body(chains, chain):
                first = inner.segs[0]
                values = [a["v"] for a in (first["args"] or []) if a["t"] == "str"]
                if first["name"] == "dropColumn":
                    listed = list(values)
                    for arg in first["args"] or []:
                        if arg["t"] == "array":
                            listed += [v["v"] for _, v in arg["v"] if v["t"] == "str"]
                    for column in listed:
                        add("critical", f"Migration drops column '{table}.{column}'",
                            "The data is lost and code that still reads or writes the column breaks.",
                            inner.line, "Remove all usages first, then drop the column in a later release.",
                            column=column)
                elif first["name"] == "renameColumn" and values:
                    add("high", f"Migration renames column '{table}.{values[0]}'",
                        "Code using the old column name breaks.", inner.line,
                        "Update every usage, or add the new column and backfill before removing the old one.",
                        column=values[0])
                elif any(s["name"] == "change" for s in inner.segs):
                    add("high", f"Migration changes column '{table}.{values[0] if values else '?'}'",
                        "Type or nullability changes can truncate data, fail on existing rows or lock the table.",
                        inner.line, "Test against production-like data and state every modifier explicitly.",
                        "medium")
                elif (first["name"] in _COLUMN_TYPES and values
                      and not any(s["name"] in ("nullable", "default", "useCurrent") for s in inner.segs)):
                    add("medium", f"Required column '{table}.{values[0]}' added without a default",
                        "Adding it can fail on a populated table, and existing inserts that omit it will fail.",
                        inner.line, "Make it nullable or give it a default, then backfill.", "medium")
    return findings


def schema_body(chains, outer):
    """$table->... statements inside a Schema::table closure."""
    return [c for c in chains if outer.pos < c.pos <= outer.end and c.root["kind"] == "var" and c.segs]
