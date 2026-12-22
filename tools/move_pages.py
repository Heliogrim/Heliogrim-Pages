"""Move docs pages by tools/path-map.yml and rewrite every relative link to match.

Usage: python -I tools/move_pages.py [--dry]   (run from the repository root)

For each docs/**/*.md page: relative targets in `](...)`, `src="..."` and `href="..."` are resolved
against the page's old folder, mapped through the path map, and written relative to the page's
new folder; anchors and queries are kept. Directory-style site URLs (`href="systems/"`) are left
alone, and so is fenced code. mkdocs.yml nav entries are mapped too. Then the files are renamed (git sees renames by
content). Text other than link targets is not touched; check with tools/parity.py afterwards.
"""
import os
import re
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
LINK = re.compile(r"(\]\()([^)\s]+)(\))|((?:src|href)=\")([^\"]+)(\")")
SKIP = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|#|/)", re.I)


def load_map():
    m = {}
    for line in (ROOT / "tools" / "path-map.yml").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            old, new = (s.strip() for s in line.split(":", 1))
            m[old] = new
    return m


def norm(p):
    """Collapse `a/../b` without touching the file system."""
    out = []
    for part in PurePosixPath(p).parts:
        if part == "..":
            if not out:
                return None  # points outside docs/
            out.pop()
        elif part != ".":
            out.append(part)
    return "/".join(out)


def rewrite(text, old_page, new_page, pmap):
    old_dir = PurePosixPath(old_page).parent
    new_dir = PurePosixPath(new_page).parent

    def fix(target):
        if SKIP.match(target) or target.endswith("/"):
            return target
        path, sep, rest = re.match(r"([^#?]*)([#?]?)(.*)", target).groups()
        if not path:
            return target
        old_abs = norm(str(old_dir / path))
        if old_abs is None or not (DOCS / old_abs).exists():
            return target  # not a docs file (or already broken): leave for the strict build
        new_abs = pmap.get(old_abs, old_abs)
        return os.path.relpath(new_abs, new_dir).replace("\\", "/") + sep + rest

    def sub(mt):
        if mt.group(1):
            return mt.group(1) + fix(mt.group(2)) + mt.group(3)
        return mt.group(4) + fix(mt.group(5)) + mt.group(6)

    # Fenced code is quoted text (an ADR draft, a template): its links are not this page's links.
    parts = re.split(r"(^[ \t]*(?:```|~~~).*?^[ \t]*(?:```|~~~)[ \t]*$)", text, flags=re.M | re.S)
    return "".join(p if i % 2 else LINK.sub(sub, p) for i, p in enumerate(parts))


def main(argv):
    dry = "--dry" in argv
    pmap = load_map()
    # Entries already applied (old gone, new present) are kept for old-link lookup and skipped here.
    pmap = {k: v for k, v in pmap.items() if not (not (DOCS / k).exists() and (DOCS / v).exists())}
    bad = [k for k in pmap if not (DOCS / k).exists()]
    if bad:
        sys.exit(f"path map names pages that do not exist: {bad}")
    pages = sorted(p.relative_to(DOCS).as_posix() for p in DOCS.rglob("*.md"))
    staged = {}
    for page in pages:
        text = (DOCS / page).read_text(encoding="utf-8")
        new_page = pmap.get(page, page)
        new_text = rewrite(text, page, new_page, pmap)
        if new_text != text or new_page != page:
            staged[page] = (new_page, new_text)
    nav = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    nav = re.sub(r"(:\s+|-\s+)([\w./-]+\.md)\b", lambda mt: mt.group(1) + pmap.get(mt.group(2), mt.group(2)), nav)
    moved = sum(1 for p, (n, _) in staged.items() if n != p)
    print(f"{moved} pages move, {len(staged)} pages change")
    if dry:
        return 0
    for page, (new_page, new_text) in staged.items():
        dst = DOCS / new_page
        dst.parent.mkdir(parents=True, exist_ok=True)
        if new_page != page:
            (DOCS / page).rename(dst)
        dst.write_text(new_text, encoding="utf-8", newline="")
    (ROOT / "mkdocs.yml").write_text(nav, encoding="utf-8", newline="")
    for d in sorted(DOCS.rglob("*"), reverse=True):  # drop folders the move emptied
        if d.is_dir() and not any(d.iterdir()):
            d.rmdir()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
