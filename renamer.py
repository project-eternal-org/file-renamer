#!/usr/bin/env python3
"""File Renamer & Organizer — batch-rename files with a pattern.

Safety first: DRY-RUN by default. Nothing is renamed unless --apply
is given. Existing files are never overwritten: conflicts get a
_2, _3, ... suffix and are reported.

Pattern tokens:
  {name}    original file stem (name without extension)
  {ext}     extension without dot (e.g. txt)
  {seq}     sequence number, zero-padded to --pad digits (default 3)
  {date}    file modification date, YYYY-MM-DD
  {parent}  parent folder name

If the pattern does not contain {ext}, the original extension is
appended automatically so files keep their type.

Usage:
  python3 renamer.py --pattern "{date}_{seq}_{name}.{ext}" --dir ./photos
  python3 renamer.py --pattern "{seq}_{name}.{ext}" --dir ./photos --apply

Pure Python 3.9+ standard library. Nothing to install.
"""
import argparse
import os
import re
import sys
from datetime import datetime
from pathlib import Path

TOKENS = ("name", "ext", "seq", "date", "parent")


def parse_ext_filters(raw_values):
    """Normalize --ext values (repeatable and/or comma-separated)."""
    exts = set()
    for raw in raw_values or []:
        for part in raw.split(","):
            part = part.strip().lstrip(".").lower()
            if part:
                exts.add(part)
    return exts


def collect_files(base, recursive, ext_filter):
    """Return sorted list of files under base matching the ext filter."""
    base = Path(base)
    if recursive:
        candidates = [p for p in base.rglob("*") if p.is_file()]
    else:
        candidates = [p for p in base.iterdir() if p.is_file()]
    if ext_filter:
        candidates = [
            p for p in candidates
            if p.suffix.lstrip(".").lower() in ext_filter
        ]
    return sorted(candidates, key=lambda p: str(p))


def render_name(pattern, path, seq, pad, case):
    stem = path.stem
    if case == "lower":
        stem = stem.lower()
    elif case == "upper":
        stem = stem.upper()
    ext = path.suffix.lstrip(".")
    date = datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d")
    values = {
        "name": stem,
        "ext": ext,
        "seq": str(seq).zfill(pad),
        "date": date,
        "parent": path.parent.name,
    }
    rendered = pattern
    for token, value in values.items():
        rendered = rendered.replace("{" + token + "}", value)
    # Keep files usable: append original extension if pattern omitted it.
    if "{ext}" not in pattern and ext:
        if not rendered.lower().endswith("." + ext.lower()):
            rendered = rendered + "." + ext
    # Never let a rendered name escape its directory.
    rendered = rendered.replace("/", "_").replace("\\", "_").strip()
    return rendered


def unique_target(target, planned):
    """Return a non-colliding target path, appending _2, _3, ... if needed."""
    if target not in planned and not target.exists():
        return target, False
    stem, suffix = target.stem, target.suffix
    n = 2
    while True:
        candidate = target.with_name(f"{stem}_{n}{suffix}")
        if candidate not in planned and not candidate.exists():
            return candidate, True
        n += 1


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Batch-rename files using a pattern. Dry-run by default.")
    parser.add_argument("--pattern", required=True,
                        help='e.g. "{date}_{seq}_{name}.{ext}"')
    parser.add_argument("--dir", default=".",
                        help="directory containing files (default: .)")
    parser.add_argument("--ext", action="append", default=[],
                        help="only rename files with this extension "
                             "(repeatable, or comma-separated, e.g. --ext jpg,png)")
    parser.add_argument("--recursive", action="store_true",
                        help="also process subdirectories")
    parser.add_argument("--start", type=int, default=1,
                        help="sequence start number (default: 1)")
    parser.add_argument("--pad", type=int, default=3,
                        help="zero-padding width for {seq} (default: 3)")
    case_group = parser.add_mutually_exclusive_group()
    case_group.add_argument("--lower", action="store_const", const="lower",
                            dest="case", help="lowercase {name}")
    case_group.add_argument("--upper", action="store_const", const="upper",
                            dest="case", help="uppercase {name}")
    parser.add_argument("--apply", action="store_true",
                        help="actually rename (default: dry-run, changes nothing)")
    args = parser.parse_args(argv)

    base = Path(args.dir)
    if not base.is_dir():
        print(f"error: not a directory: {args.dir}", file=sys.stderr)
        return 2
    if args.pad < 1:
        print("error: --pad must be >= 1", file=sys.stderr)
        return 2
    unknown = [t for t in re.findall(r"\{(\w+)\}", args.pattern)
               if t not in TOKENS]
    if unknown:
        print(f"error: unknown token(s) in pattern: "
              f"{', '.join('{' + t + '}' for t in unknown)} "
              f"(valid: {', '.join('{' + t + '}' for t in TOKENS)})",
              file=sys.stderr)
        return 2

    ext_filter = parse_ext_filters(args.ext)
    files = collect_files(base, args.recursive, ext_filter)

    mode = "APPLY" if args.apply else "DRY-RUN"
    print(f"[{mode}] dir={base} files={len(files)} pattern={args.pattern!r}"
          + (f" ext={','.join(sorted(ext_filter))}" if ext_filter else "")
          + (" recursive" if args.recursive else ""))

    planned = set()
    renamed = skipped = conflicts = 0
    seq = args.start
    for path in files:
        new_name = render_name(args.pattern, path, seq, args.pad, args.case)
        seq += 1
        if not new_name:
            print(f"SKIP (empty name): {path.name}")
            skipped += 1
            continue
        target = path.with_name(new_name)
        if target == path:
            print(f"SKIP (unchanged): {path.name}")
            skipped += 1
            continue
        target, conflicted = unique_target(target, planned)
        if conflicted:
            conflicts += 1
        planned.add(target)
        label = "RENAMED" if args.apply else "DRY-RUN"
        note = " (conflict resolved)" if conflicted else ""
        print(f"{label}: {path} -> {target}{note}")
        if args.apply:
            os.rename(path, target)
        renamed += 1

    verb = "renamed" if args.apply else "would rename"
    print(f"Summary: {verb}={renamed} skipped={skipped} "
          f"conflicts_resolved={conflicts} total={len(files)}")
    if not args.apply:
        print("Dry-run only — nothing was changed. Re-run with --apply to rename.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
