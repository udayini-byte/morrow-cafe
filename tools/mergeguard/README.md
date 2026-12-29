# MergeGuard CI runtime

This directory contains the MergeGuard CLI runtime snapshot used by the GitHub
Actions workflow. It uses the tokenizer parser and does not run PHPStan.

When MergeGuard's analyzer code changes, refresh the Python and tokenizer files
here from the maintained MergeGuard source before relying on the workflow for
new rules or fixes.
