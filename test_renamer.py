#!/usr/bin/env python3
"""Plain-assert tests for renamer.py. Run: python3 test_renamer.py"""
import os
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
RENAMER = HERE / "renamer.py"


def run(*args):
    result = subprocess.run(
        [sys.executable, str(RENAMER), *args],
        capture_output=True, text=True)
    return result


def make(path, content="x", mtime=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    if mtime is not None:
        os.utime(path, (mtime, mtime))
    return path


def names(folder):
    return sorted(p.name for p in Path(folder).iterdir() if p.is_file())


def test_dry_run_changes_nothing():
    with tempfile.TemporaryDirectory() as d:
        make(Path(d) / "alpha.txt")
        make(Path(d) / "beta.txt")
        r = run("--pattern", "{name}_{seq}.{ext}", "--dir", d)
        assert r.returncode == 0, r.stderr
        assert "DRY-RUN" in r.stdout, r.stdout
        assert names(d) == ["alpha.txt", "beta.txt"], names(d)


def test_apply_seq_padding_and_date():
    with tempfile.TemporaryDirectory() as d:
        ts = datetime(2024, 1, 15, 12, 0, 0).timestamp()
        make(Path(d) / "alpha.txt", mtime=ts)
        make(Path(d) / "beta.txt", mtime=ts)
        r = run("--pattern", "{date}_{seq}_{name}.{ext}", "--dir", d,
                "--apply", "--pad", "3", "--start", "1")
        assert r.returncode == 0, r.stderr
        assert names(d) == ["2024-01-15_001_alpha.txt",
                            "2024-01-15_002_beta.txt"], names(d)


def test_ext_filter():
    with tempfile.TemporaryDirectory() as d:
        make(Path(d) / "photo.png")
        make(Path(d) / "notes.txt")
        r = run("--pattern", "renamed_{seq}.{ext}", "--dir", d,
                "--ext", "txt", "--apply")
        assert r.returncode == 0, r.stderr
        assert names(d) == ["photo.png", "renamed_001.txt"], names(d)


def test_ext_filter_comma_list():
    with tempfile.TemporaryDirectory() as d:
        make(Path(d) / "a.jpg")
        make(Path(d) / "b.png")
        make(Path(d) / "c.txt")
        r = run("--pattern", "img_{seq}.{ext}", "--dir", d,
                "--ext", "jpg,png", "--apply")
        assert r.returncode == 0, r.stderr
        assert names(d) == ["c.txt", "img_001.jpg", "img_002.png"], names(d)


def test_conflict_gets_suffix():
    with tempfile.TemporaryDirectory() as d:
        make(Path(d) / "a.txt", content="first")
        make(Path(d) / "b.txt", content="second")
        r = run("--pattern", "same.{ext}", "--dir", d, "--apply")
        assert r.returncode == 0, r.stderr
        assert names(d) == ["same.txt", "same_2.txt"], names(d)
        contents = sorted((Path(d) / n).read_text() for n in names(d))
        assert contents == ["first", "second"], contents
        assert "conflicts_resolved=1" in r.stdout, r.stdout


def test_recursive():
    with tempfile.TemporaryDirectory() as d:
        make(Path(d) / "top.txt")
        make(Path(d) / "sub" / "inner.txt")
        # Without --recursive: sub/inner.txt untouched.
        r = run("--pattern", "r_{seq}.{ext}", "--dir", d, "--apply")
        assert r.returncode == 0, r.stderr
        assert names(d) == ["r_001.txt"], names(d)
        assert (Path(d) / "sub" / "inner.txt").exists()
        # With --recursive: inner file renamed too.
        r = run("--pattern", "r_{seq}.{ext}", "--dir", d,
                "--recursive", "--apply")
        assert r.returncode == 0, r.stderr
        assert (Path(d) / "sub" / "r_002.txt").exists() or \
               (Path(d) / "sub" / "r_001.txt").exists(), \
               list(Path(d).rglob("*"))
        assert not (Path(d) / "sub" / "inner.txt").exists()


def test_lower_and_parent_token():
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d) / "Holiday"
        make(folder / "My PHOTO.JPG")
        r = run("--pattern", "{parent}_{name}.{ext}", "--dir", str(folder),
                "--lower", "--apply")
        assert r.returncode == 0, r.stderr
        assert names(folder) == ["Holiday_my photo.JPG"], names(folder)


def test_unknown_token_rejected():
    with tempfile.TemporaryDirectory() as d:
        make(Path(d) / "a.txt")
        r = run("--pattern", "{bogus}.{ext}", "--dir", d)
        assert r.returncode == 2, (r.returncode, r.stdout, r.stderr)
        assert names(d) == ["a.txt"], names(d)


def main():
    test_dry_run_changes_nothing()
    test_apply_seq_padding_and_date()
    test_ext_filter()
    test_ext_filter_comma_list()
    test_conflict_gets_suffix()
    test_recursive()
    test_lower_and_parent_token()
    test_unknown_token_rejected()
    print("ALL TESTS PASSED")


if __name__ == "__main__":
    main()
