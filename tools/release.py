"""Cut a release when something changed since the last tag.

Usage: python tools/release.py [--dry-run]

Bumps the minor version when data/ or schema/ changed, the patch version otherwise.
Updates CITATION.cff, the README citation line and CHANGELOG.md, writes the release
notes to release-notes.md and prints version=<x.y.z>.
Prints "nothing to release" and exits 0 when no tracked path changed.
With --dry-run it only prints the version it would cut and writes nothing.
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
TAG_GLOB = "v[0-9]*.[0-9]*.[0-9]*"
NOTE_TYPES = ("feat", "fix", "data")  # commit types that belong in public release notes


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()


def last_tag():
    try:
        return git("describe", "--tags", "--abbrev=0", "--match", TAG_GLOB)
    except subprocess.CalledProcessError:
        raise SystemExit("no release tag (vX.Y.Z) found on this branch")


def next_version(current, changed):
    major, minor, patch = (int(p) for p in current.split("."))
    if any(path.startswith(MINOR) for path in changed):
        return f"{major}.{minor + 1}.0"
    return f"{major}.{minor}.{patch + 1}"


def no_dashes(text):
    return re.sub(r"\s*[\u2013\u2014]\s*", ", ", text)


def notes_from_subjects(subjects):
    keep = []
    for s in subjects:
        m = re.match(r"^(\w+)(\([^)]*\))?!?:\s*(.+)$", s)
        if m and m.group(1) in NOTE_TYPES:
            keep.append("* " + no_dashes(m.group(3)))
    return "### Changes\n\n" + ("\n".join(keep) if keep else "* Maintenance and tooling updates.")


def changelog_with_release(text, version, today, fallback):
    if f"## [{version}]" in text:
        raise SystemExit(f"CHANGELOG.md already has a section for {version}")
    head, sep, rest = text.partition("## [Unreleased]\n")
    if not sep:
        raise SystemExit("CHANGELOG.md has no [Unreleased] section")
    body, nxt, tail = rest.partition("\n## [")
    if not nxt:
        raise SystemExit("CHANGELOG.md has no earlier release section")
    notes = no_dashes(body.strip()) or fallback
    new = f"{head}## [Unreleased]\n\n## [{version}] - {today}\n\n{notes}\n\n## [{tail}"
    link = re.search(r"^\[Unreleased\]: .*/compare/v([\d.]+)\.\.\.HEAD$", new, re.M)
    if not link:
        raise SystemExit("CHANGELOG.md has no [Unreleased] compare link")
    new = re.sub(r"^\[Unreleased\]: .*$",
                 f"[Unreleased]: {REPO_URL}/compare/v{version}...HEAD\n"
                 f"[{version}]: {REPO_URL}/compare/v{link.group(1)}...v{version}", new, count=1, flags=re.M)
    return new, notes


def main(dry_run):
    last = last_tag()
    changed = [p for p in git("diff", "--name-only", f"{last}..HEAD").splitlines() if p.startswith(TRACKED)]
    if not changed:
        print("nothing to release")
        return
    current = last.lstrip("v")
    version = next_version(current, changed)
    if dry_run:
        print(f"version={version} (dry run, nothing written)")
        return
    if git("status", "--porcelain", "--untracked-files=no"):
        raise SystemExit("working tree has uncommitted changes")
    today = datetime.date.today()
    subjects = git("log", "--no-merges", "--format=%s", f"{last}..HEAD").splitlines()
    fallback = notes_from_subjects(subjects)

    def rewrite(name, fn):
        path = os.path.join(ROOT, name)
        with open(path, encoding="utf-8") as fh:
            new = fn(fh.read())
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(new)

    rewrite("CITATION.cff", lambda t: re.sub(r'^date-released: ".*"$', f'date-released: "{today.isoformat()}"',
                                             re.sub(r'^version: ".*"$', f'version: "{version}"', t, flags=re.M), flags=re.M))
    rewrite("README.md", lambda t: re.sub(r"Growth Of Influence \(\d{4}\)", f"Growth Of Influence ({today.year})",
                                          t.replace(f"(version {current})", f"(version {version})")))
    holder = {}

    def cl(t):
        new, holder["notes"] = changelog_with_release(t, version, today.isoformat(), fallback)
        return new

    rewrite("CHANGELOG.md", cl)
    with open(os.path.join(ROOT, "release-notes.md"), "w", encoding="utf-8") as fh:
        fh.write(holder["notes"] + "\n")
    print(f"version={version}")


if __name__ == "__main__":
    main("--dry-run" in sys.argv)
