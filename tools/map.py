"""Generate docs/map.md and docs/decisions/index.md, and lint the topic folders.

Usage: python -I tools/map.py [--check]   (run from the repository root; CI runs it before the build)

map.md: one line per page. Type comes from the path and file name, status from the page's
`**Status**:` line, so there is nothing to keep in sync by hand.
decisions/index.md: pointers to every ADR, ruling section, "Decided" section and answered
question; the text stays on the page where it was argued.
Lint (exit 1 with --check): every page in a topic folder is listed on that topic's index.md,
and every page is in the mkdocs.yml nav.
"""
import re
import sys
import unicodedata
from pathlib import Path

DOCS = Path("docs")
STATUS = re.compile(r"^\*\*Status\*\*:\s*(.+)$", re.M)
SECTIONS = [("systems", "Systems: as built, how to use"), ("topics", "Topics: research, work, explorations, designs"),
            ("plan", "Plan"), ("decisions", "Decisions"), ("sources", "Sources"), ("architecture", "Architecture"),
            ("guides", "Guides"), ("contribute", "Contribute"), ("legal", "Legal"), ("", "Site")]
GENERATED = {"map.md", "decisions/index.md"}


def kind(rel, text):
    parts = rel.split("/")
    name = parts[-1][:-3]
    if parts[0] == "systems":
        return "template" if name == "template" else "system"
    if parts[0] == "topics" and len(parts) == 3:
        if name in ("index", "research", "work"):
            return {"index": "hub", "research": "research", "work": "work"}[name]
        for k in ("exploration", "design", "review"):
            if name.endswith(k):
                return k
        m = STATUS.search(text)
        return "closed" if m and m.group(1).lower().startswith("closed") else "exploration"
    if parts[0] == "decisions":
        return "adr" if parts[1] == "adr" and name[:4].isdigit() else "questions" if name == "questions" else "decisions"
    return {"topics": "index", "sources": "source", "plan": "plan", "guides": "guide", "architecture": "architecture"}.get(parts[0], "page")


def plain(s):
    return re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", re.sub(r"<[^>]+>", "", s))


def status(text):
    m = STATUS.search(text)
    if not m:
        m = re.search(r"^\*\*Status\*\*\s*\|?\s*(.+)$", text, re.M)  # ADR header form
    if not m:
        return ""
    s = re.split(r"(?<=[a-z0-9)])\. ", plain(m.group(1)))[0].rstrip(".")
    return (s[:100] + " …") if len(s) > 100 else s


def title(text, rel):
    first = text.split("\n", 1)[0]
    return first.lstrip("# ").strip() if first.startswith("#") else rel


def cell(s):
    return s.replace("|", "\\|")


def slug(heading):
    """Python-Markdown toc slug of a heading's rendered text."""
    text = plain(heading).replace("**", "").replace("`", "")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^\w\s-]", "", text).strip().lower()
    return re.sub(r"[-\s]+", "-", text)


RULING = re.compile(r"\b(rulings?|owner decisions|owner-ruled|owner-settled|settled)\b|\*\*accepted\*\*, owner", re.I)
NOT_DECIDED = re.compile(r"(open decisions|decisions needed|for review|not decided|proposals|not required|to be confirmed"
                         r"|conflicts|does not guarantee|rulings require)", re.I)
QROW = re.compile(r"^\| *\*{0,2}((?:Q|D)\d+\.\d+[a-z]?)\*{0,2}\b[^|]*\| *(.+?) *\|?\s*$")


def scan_decisions(rel, text):
    rulings, decided, answers = [], [], []
    topic = rel.split("/")[1]
    in_table, anchor = False, ""
    for line in text.splitlines():
        h = re.match(r"^#{2,5} +(.+?)\s*$", line)
        if h:
            head = h.group(1)
            in_table = rel.endswith("/work.md") and head.lower().startswith("decisions")
            anchor = slug(head)
            if re.match(r"W\d+\.\d+ ", head):
                continue
            link = f"[{cell(plain(head))}](../{rel}#{anchor})"
            if RULING.search(head) and not NOT_DECIDED.search(head):
                rulings.append(f"| {link} | {topic} |")
            elif "**Decided**" in head:
                decided.append(f"| {link} | {topic} |")
        elif in_table:
            q = QROW.match(line)
            if q:
                one = plain(q.group(2))
                one = (one[:110] + " …") if len(one) > 110 else one
                answers.append(f"| {q.group(1)} | {cell(one)} | [{topic}](../{rel}#{anchor}) |")
    return rulings, decided, answers


def write_decisions(pages):
    adrs, rulings, decided, answers = [], [], [], []
    for rel in pages:
        text = (DOCS / rel).read_text(encoding="utf-8")
        if rel.startswith("decisions/adr/") and rel.split("/")[-1][:4].isdigit():
            adrs.append(f"| [{cell(title(text, rel))}](adr/{rel.split('/')[-1]}) | {cell(status(text))} |")
        elif rel.startswith(("topics/", "systems/")) and not rel.endswith("/research.md") and rel.count("/") >= 2:
            r, d, a = scan_decisions(rel, text)
            rulings += r
            decided += d
            answers += a
    out = ["# Decisions", "",
           '**Status**: <span class="hg-status summary">generated</span> by `python -I tools/map.py`; do not edit by hand. '
           "A register of pointers: every decision's text stays on the page where it was argued, and that text is what counts. "
           "Open questions are in [questions for the owner](questions.md).", "",
           "## Which one wins", "",
           "| Rank | Kind | Who and how |", "|---|---|---|",
           "| 1 | ADR | Owner-accepted, written with context, options and consequences; changed only by a new ADR that supersedes it |",
           "| 2 | Owner ruling | Owner, in a design conversation, narrow scope; numbered per page or series (rulings 1 to 55 are the actor-system series) |",
           "| 3 | Answered question (`Q..`, `D..`) | Owner, answering a work-page question; usually a default or scope choice for one chunk |",
           "| 4 | Design **Decided** marker | Agreed in the design conversation, written down by whoever wrote the design |",
           "| 5 | Research verdict | Should / Can / Revisit / Ignore on the topic's research page: input, not a decision |",
           "| 6 | Proposal, builder's call | Agent; holds until anything above says otherwise |", "",
           "Within a rank the newer item wins and the older one is marked superseded. Across ranks the higher rank holds even when "
           "the lower item is newer: apply the higher one and add a question to [questions for the owner](questions.md) naming both. "
           "Reasoning: [consolidation plan, 2.3](../guides/docs-consolidation-plan.md#23-decisions).", "",
           f"## Architecture decision records ({len(adrs)})", "", "| ADR | Status |", "|---|---|", *adrs, "",
           f"## Owner rulings ({len(rulings)} sections)", "",
           "Sections that hold owner rulings. Numbering is per page or series, so cite a ruling with its page.", "",
           "| Section | Topic |", "|---|---|", *rulings, "",
           f"## Answered questions ({len(answers)})", "",
           "From the Decisions table on each work page. Search this page for an id such as `Q38.1`.", "",
           "| Id | Answer, shortened | Where |", "|---|---|---|", *answers, "",
           f"## Design sections marked Decided ({len(decided)})", "", "| Section | Topic |", "|---|---|", *decided, ""]
    (DOCS / "decisions" / "index.md").write_text("\n".join(out), encoding="utf-8", newline="\n")
    return len(adrs), len(rulings), len(answers), len(decided)


def main(argv):
    pages = sorted(p.relative_to(DOCS).as_posix() for p in DOCS.rglob("*.md"))
    content = [p for p in pages if p not in GENERATED]
    rows, problems = {}, []
    for rel in content:
        text = (DOCS / rel).read_text(encoding="utf-8")
        parts = rel.split("/")
        section = parts[0] if len(parts) > 1 else ""
        topic = parts[1] if section == "topics" and len(parts) == 3 else ""
        rows.setdefault(section, []).append(
            f"| [{cell(title(text, rel))}]({rel}) | {kind(rel, text)} | {cell(status(text))} | {topic} |")
        if topic and parts[2] != "index.md":
            hub = DOCS / "topics" / topic / "index.md"
            if not hub.exists() or f"({parts[2]})" not in hub.read_text(encoding="utf-8"):
                problems.append(f"{rel}: not listed on topics/{topic}/index.md")
    nav = Path("mkdocs.yml").read_text(encoding="utf-8").split("\nnav:\n", 1)[1]
    in_nav = set(re.findall(r"([\w./-]+\.md)", nav))
    problems += [f"{rel}: not in the mkdocs.yml nav" for rel in pages if rel not in in_nav and (DOCS / rel).exists()]

    out = ["# Site Map", "",
           '**Status**: <span class="hg-status summary">generated</span> by `python -I tools/map.py` (CI runs it before every build); '
           "do not edit by hand. One line per page. Type comes from the folder and file name, status from the page's own Status line. "
           "Decisions are indexed in the [decision register](decisions/index.md); "
           "for where an id is defined, run `python tools/related.py --id W38.2`.", ""]
    for key, label in SECTIONS:
        if key in rows:
            out += [f"## {label}", "", "| Page | Type | Status | Topic |", "|---|---|---|---|", *rows[key], ""]
    (DOCS / "map.md").write_text("\n".join(out), encoding="utf-8", newline="\n")
    counts = write_decisions(content)
    print(f"wrote docs/map.md: {len(content)} pages; docs/decisions/index.md: "
          "{} ADRs, {} ruling sections, {} answered questions, {} decided sections".format(*counts))
    for p in problems:
        print("lint:", p, file=sys.stderr)
    return 1 if problems and "--check" in argv else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
