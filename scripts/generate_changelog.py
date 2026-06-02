#!/usr/bin/env python3
"""Generate a categorized changelog draft from git commit subjects."""

from __future__ import annotations

import argparse
import subprocess
from collections import defaultdict
from pathlib import Path


CATEGORIES = {
    "feat": "Features",
    "fix": "Fixes",
    "docs": "Docs",
    "test": "Tests",
    "refactor": "Refactors",
    "chore": "Chores",
}


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], text=True).strip()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-ref", default="")
    parser.add_argument("--head-ref", default="HEAD")
    parser.add_argument("--limit", type=int, default=50)
    return parser.parse_args()


def collect_subjects(base_ref: str, head_ref: str, limit: int) -> list[str]:
    if base_ref:
        revspec = f"{base_ref}..{head_ref}"
        output = git("log", "--format=%s", revspec)
    else:
        output = git("log", f"-n{limit}", "--format=%s", head_ref)
    return [line.strip() for line in output.splitlines() if line.strip()]


def categorize(subjects: list[str]) -> dict[str, list[str]]:
    buckets: dict[str, list[str]] = defaultdict(list)
    for subject in subjects:
        prefix = subject.split(":", 1)[0].strip().lower()
        category = CATEGORIES.get(prefix, "Other")
        buckets[category].append(subject)
    return dict(buckets)


def main() -> int:
    args = parse_args()
    subjects = collect_subjects(args.base_ref, args.head_ref, args.limit)
    buckets = categorize(subjects)

    print("# Changelog Draft")
    print()
    if not subjects:
        print("No commits found for the requested range.")
        return 0

    ordered = [label for label in CATEGORIES.values() if label in buckets]
    if "Other" in buckets:
        ordered.append("Other")

    for label in ordered:
        print(f"## {label}")
        for subject in buckets[label]:
            print(f"- {subject}")
        print()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
