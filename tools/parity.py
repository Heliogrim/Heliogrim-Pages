"""Check that no docs content was lost against a base commit.

Usage: python -I tools/parity.py <base-commit> [--exceptions tools/parity-exceptions.txt]

Every content line of every docs/**/*.md page at <base-commit> must still exist somewhere in
the working tree's docs/. A fenced code block counts as one unit. Link targets and HTML src/href
values are blanked before comparing, so moving pages and rewriting links is not a change;
every external URL is checked separately. Order and page do not matter: a line may move.

Intended removals go in the exceptions file, one per line: `<hash>  <reason>`. The hash is the
one this script prints for a missing line. Exit 1 if anything is missing and not excepted.
Plan: docs/guides/docs-consolidation-plan.md, section 3.
"""
import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINK = re.compile(r"(\]\()[^)\s]*(\))")
ATTR = re.compile(r"""((?:src|href)=["'])[^"']*(["'])""")
URL = re.compile(r"https?://[^\s)\"'<>\]]+")
TRIVIAL = re.compile(r"^[\s|:\-*#>`=_+.]*$")


def units(text):
    """Yield (normalised unit, raw first line) for one page."""
    lines = text.replace("\r\n", "\n").split("\n")
    fence = None
    for line in lines:
        if fence is not None:
            fence.append(line)
            if line.strip().startswith(("```", "~~~")):
                block = "\n".join(fence)
                yield block, fence[0]
                fence = None
            continue
        if line.strip().startswith(("```", "~~~")):
            fence = [line]
            continue
        norm = " ".join(ATTR.sub(r"\1\2", LINK.sub(r"\1\2", line)).split())
        if not TRIVIAL.match(norm):
            yield norm, line
    if fence:
        yield "\n".join(fence), fence[0]


def digest(s):
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:12]


def base_pages(commit):
    names = subprocess.run(["git", "ls-tree", "-r", "--name-only", commit, "docs/"], cwd=ROOT,
                           capture_output=True, text=True, check=True).stdout.split()
    for name in names:
        if name.endswith(".md"):
            blob = subprocess.run(["git", "show", f"{commit}:{name}"], cwd=ROOT,
                                  capture_output=True, check=True).stdout
            yield name, blob.decode("utf-8")


def work_pages():
    for p in sorted((ROOT / "docs").rglob("*.md")):
        yield p.relative_to(ROOT).as_posix(), p.read_text(encoding="utf-8")


def index(pages):
    found, urls = {}, {}
    for name, text in pages:
        for norm, raw in units(text):
            found.setdefault(digest(norm), (name, raw))
        for u in URL.findall(text):
            urls.setdefault(u.rstrip(".,;:"), name)
    return found, urls


def main(argv):
    if len(argv) < 2:
        sys.exit(__doc__)
    exc_file = Path(argv[argv.index("--exceptions") + 1]) if "--exceptions" in argv \
        else ROOT / "tools" / "parity-exceptions.txt"
    excepted = set()
    if exc_file.exists():
        excepted = {ln.split()[0] for ln in exc_file.read_text(encoding="utf-8").splitlines()
                    if ln.strip() and not ln.startswith("#")}
    old, old_urls = index(base_pages(argv[1]))
    new, new_urls = index(work_pages())
    missing = {h: v for h, v in old.items() if h not in new and h not in excepted}
    lost_urls = {u: p for u, p in old_urls.items() if u not in new_urls and digest(u) not in excepted}
    for h, (name, raw) in sorted(missing.items(), key=lambda kv: kv[1]):
        print(f"{h}  {name}: {raw.strip()[:140]}")
    for u, name in sorted(lost_urls.items(), key=lambda kv: kv[1]):
        print(f"{digest(u)}  {name}: URL {u}")
    print(f"parity: {len(old)} units, {len(old_urls)} URLs at {argv[1]}; "
          f"missing {len(missing)} units, {len(lost_urls)} URLs; {len(excepted)} exceptions")
    return 1 if missing or lost_urls else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
