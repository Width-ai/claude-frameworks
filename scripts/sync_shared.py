#!/usr/bin/env python3
"""Copy shared files from their canonical location to every skill that bundles them.

Skills install one folder at a time, so a skill that needs shared code or instructions carries
its own copy. A shared Python file starts with a line naming its canonical file:

    # Shared module. Canonical copy: insurance/claims-document-pipeline/scripts/claimdocs.py

A shared Markdown file names it in one of its first three lines, as an HTML comment or, in a
file with YAML frontmatter (such as an agent), as a YAML comment:

    <!-- Shared file. Canonical copy: qualitative-analysis/interview-thematic-analysis/references/study-files.md -->
    # Shared file. Canonical copy: qualitative-analysis/agents/transcript-coder.md

Edit only the canonical copy, then run this script. scripts/validate.py fails while any copy
differs from its canonical file.

    python3 scripts/sync_shared.py           copy the canonical files over their copies
    python3 scripts/sync_shared.py --check   only list copies that differ
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HEADER = re.compile(r"^# Shared module\. Canonical copy: (\S+)")
MD_HEADER = re.compile(r"^(?:<!--|#)\s*Shared file\. Canonical copy: (\S+?)\s*(?:-->)?\s*$")


def canonical_of(path):
    """The canonical file a shared file names, or None."""
    with open(path, encoding="utf-8") as fh:
        head = [fh.readline() for _ in range(3)]
    if path.suffix == ".py":
        match = HEADER.match(head[0])
    else:
        match = next((m for m in (MD_HEADER.match(line.strip()) for line in head) if m), None)
    return match.group(1) if match else None


def shared_files():
    """(copy, canonical) for every file that declares a canonical copy, other than the canonical file itself."""
    pairs = []
    for path in sorted(p for pattern in ("*.py", "*.md") for p in ROOT.rglob(pattern)):
        if any(part.startswith(".") or part in ("node_modules", "__pycache__") for part in path.relative_to(ROOT).parts):
            continue
        name = canonical_of(path)
        if name:
            canonical = ROOT / name
            if path.resolve() != canonical.resolve():
                pairs.append((path, canonical))
    return pairs


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    stale = 0
    for copy, canonical in shared_files():
        if not canonical.exists():
            print(f"missing canonical file {canonical.relative_to(ROOT)} for {copy.relative_to(ROOT)}")
            stale += 1
            continue
        if copy.read_bytes() == canonical.read_bytes():
            continue
        stale += 1
        if args.check:
            print(f"differs: {copy.relative_to(ROOT)}")
        else:
            copy.write_bytes(canonical.read_bytes())
            print(f"updated: {copy.relative_to(ROOT)}")
    if not stale:
        print("All shared copies match their canonical files.")
    return 1 if args.check and stale else 0


if __name__ == "__main__":
    sys.exit(main())
