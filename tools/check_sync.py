#!/usr/bin/env python3
"""RUN THIS FIRST, before reading or editing anything.

A stale clone is the single biggest cause of wasted work in this repo. It has
already happened once: a session reported "the repo is at v4.7, the tools/ folder
does not exist" while origin/master was at v4.9 with both tools present.

Usage:
    python3 tools/check_sync.py

Exit 0 = your clone matches origin. Safe to work.
Exit 1 = STALE. Do not edit. Pull first.
"""
import re
import subprocess
import sys


def git(*a):
    return subprocess.run(["git", *a], capture_output=True, text=True).stdout.strip()


def version_of(ref):
    try:
        txt = git("show", f"{ref}:animation_apply.py")
        m = re.search(r'"version":\s*\((\d+),\s*(\d+)\)', txt)
        return f"({m.group(1)}, {m.group(2)})" if m else "?"
    except Exception:
        return "?"


def main():
    git("fetch", "origin", "master", "--quiet")
    branch = git("rev-parse", "--abbrev-ref", "HEAD")
    local = git("rev-parse", "HEAD")
    remote = git("rev-parse", "origin/master")

    lv, rv = version_of("HEAD"), version_of("origin/master")
    behind = git("rev-list", "--count", f"HEAD..origin/master")

    print(f"branch          : {branch}")
    print(f"local  HEAD     : {local[:9]}  version {lv}")
    print(f"origin/master   : {remote[:9]}  version {rv}")
    print(f"commits behind  : {behind}")
    print()

    files = ["animation_apply.py", "tools/verify_step5.py",
             "tools/audit_scope_vs_painterly.py", "CONTEXT.md", "AGENTS.md"]
    for f in files:
        ok = git("cat-file", "-e", f"origin/master:{f}") == "" and \
            subprocess.run(["git", "cat-file", "-e", f"origin/master:{f}"],
                           capture_output=True).returncode == 0
        print(f"  {'present' if ok else 'MISSING'}  {f}  (on origin/master)")
    print()

    if lv != rv or behind != "0":
        print("STALE — DO NOT EDIT.")
        print("Your clone does not match origin/master. Everything you are about to")
        print("'find missing' may already be committed. Run:")
        print()
        print(f"    git fetch origin && git reset --hard origin/master")
        print()
        print(f"Then re-run this script. You should see version {rv}.")
        return 1

    print(f"IN SYNC at version {lv}. Safe to work.")
    print("Next: python3 tools/verify_step5.py   (must print 29/29 PASS)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
