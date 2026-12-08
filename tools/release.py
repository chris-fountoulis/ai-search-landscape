"""Cut a release when something changed since the last tag.

Usage: python tools/release.py [--dry-run]

Bumps the minor version when data/ or schema/ changed, the patch version otherwise.
Updates CITATION.cff, the README citation line and CHANGELOG.md, then prints
version=<x.y.z> and writes the release notes to release-notes.md.
Prints "nothing to release" and exits 0 when no tracked path changed.
"""

import datetime
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_URL = "https://github.com/chris-fountoulis/ai-search-landscape"
TRACKED = ("data/", "schema/", "tools/", "site/", "METHODOLOGY.md")
MINOR = ("data/", "schema/")


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()


def next_version(current, changed):
    major, minor, patch = (int(p) for p in current.split("."))
    if any(path.startswith(MINOR) for path in changed):
        return f"{major}.{minor + 1}.0"
    return f"{major}.{minor}.{patch + 1}"


def changelog_with_release(text, version, today, fallback):
    head, sep, rest = text.partition("## [Unreleased]\n")
    if not sep:
        raise SystemExit("CHANGELOG.md has no [Unreleased] section")
    body, nxt, tail = rest.partition("\n## [")
    notes = body.strip() or fallback
    new = f"{head}## [Unreleased]\n\n## [{version}] - {today}\n\n{notes}\n\n## [{tail}" if nxt else None
    if new is None:
        raise SystemExit("CHANGELOG.md has no earlier release section")
    prev = re.search(r"^\[Unreleased\]: .*/compare/v([\d.]+)\.\.\.HEAD$", new, re.M).group(1)
    new = re.sub(r"^\[Unreleased\]: .*$",
                 f"[Unreleased]: {REPO_URL}/compare/v{version}...HEAD\n"
                 f"[{version}]: {REPO_URL}/compare/v{prev}...v{version}", new, count=1, flags=re.M)
    return new, notes


def main(dry_run):
    last = git("describe", "--tags", "--abbrev=0")
    changed = [p for p in git("diff", "--name-only", f"{last}..HEAD").splitlines() if p.startswith(TRACKED)]
    if not changed:
        print("nothing to release")
        return
    current = last.lstrip("v")
    version = next_version(current, changed)
    today = datetime.date.today().isoformat()
    subjects = git("log", "--no-merges", "--format=* %s", f"{last}..HEAD")
    fallback = "### Changes\n\n" + (subjects or "* Maintenance.")

    def rewrite(name, fn):
        path = os.path.join(ROOT, name)
        with open(path, encoding="utf-8") as fh:
            old = fh.read()
        new = fn(old)
        if not dry_run:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(new)

    rewrite("CITATION.cff", lambda t: re.sub(r'^date-released: ".*"$', f'date-released: "{today}"',
                                             re.sub(r'^version: ".*"$', f'version: "{version}"', t, flags=re.M), flags=re.M))
    rewrite("README.md", lambda t: t.replace(f"(version {current})", f"(version {version})"))
    holder = {}

    def cl(t):
        new, holder["notes"] = changelog_with_release(t, version, today, fallback)
        return new

    rewrite("CHANGELOG.md", cl)
    with open(os.path.join(ROOT, "release-notes.md"), "w", encoding="utf-8") as fh:
        fh.write(holder["notes"] + "\n")
    print(f"version={version}")


if __name__ == "__main__":
    main("--dry-run" in sys.argv)
