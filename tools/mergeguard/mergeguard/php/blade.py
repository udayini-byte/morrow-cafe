"""Turns a Blade template into line-aligned PHP so it can be parsed like PHP."""
from __future__ import annotations

import re

_DIRECTIVE = re.compile(r"(?<![@\w])@(foreach|forelse|if|elseif|unless|isset|empty|php|json|include|for|while|switch)\b\s*(?=\()")
_ECHO = re.compile(r"\{\{--.*?--\}\}|(?<!@)\{\{(.*?)\}\}|\{!!(.*?)!!\}|@php\b(?!\s*\()(.*?)@endphp|<\?php(.*?)(?:\?>|$)", re.S)
_COMPONENT = re.compile(r"""<x[-:][\w.:-]*(?:\s+[^\s=/>]+(?:\s*=\s*(?:"[^"]*"|'[^']*'))?)*""")
_BOUND = re.compile(r"""\s:(?!:)[\w.-]+\s*=\s*(?:"([^"]*)"|'([^']*)')""")


def _balanced(src: str, start: int) -> int:
    """Index just past the parenthesis that closes src[start]."""
    depth, quote, i = 0, "", start
    while i < len(src):
        c = src[i]
        if quote:
            if c == "\\":
                i += 1
            elif c == quote:
                quote = ""
        elif c in "'\"":
            quote = c
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return -1


def to_php(source: str) -> str:
    snippets: list[tuple[int, str]] = []   # (offset in source, php statement)
    for m in _ECHO.finditer(source):
        for group in range(1, 5):
            body = m.group(group)
            if body is not None and body.strip():
                body = body.strip().rstrip(";")
                snippets.append((m.start(group), body + ";"))
    for tag in _COMPONENT.finditer(source):          # <x-list :items="$a->b" />
        for m in _BOUND.finditer(tag.group(0)):
            group = 1 if m.group(1) is not None else 2
            if "$" in m.group(group):
                snippets.append((tag.start() + m.start(group), f"__blade({m.group(group)});"))
    for m in _DIRECTIVE.finditer(source):
        end = _balanced(source, m.end())
        if end < 0:
            continue
        inner = source[m.end() + 1:end - 1]
        name = m.group(1)
        if name in ("foreach", "forelse"):
            code = f"foreach ({inner}) {{}}"
        elif name in ("for", "while", "switch", "include"):
            code = f"__blade({inner if name != 'for' else 'null'});"
        else:
            code = f"__blade({inner});"
        snippets.append((m.start(), code))

    out, line = ["<?php"], 1
    for offset, code in sorted(snippets):
        target = source.count("\n", 0, offset) + 1
        while line < target:
            out.append("\n")
            line += 1
        out.append(" " + code)
        line += code.count("\n")
    return "".join(out) + "\n"
