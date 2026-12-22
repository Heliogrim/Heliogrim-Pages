"""Extract icon symbols from editor-ui mockups, group them, write sprite.svg, contact-sheet.html, README.md.
Usage: python -I extract_icons.py [editor-ui dir]   (default: parent of this script's dir)"""
import re, sys, hashlib, html, collections
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
OUT = ROOT / "icons"
GRID = "0 0 16 16"
ATTR = re.compile(r'([\w:-]+)\s*=\s*"([^"]*)"')
TAG = re.compile(r'<([\w:-]+)((?:\s+[\w:-]+\s*=\s*"[^"]*")*)\s*(/?)>')
NUM = re.compile(r'-?\d*\.?\d+')

def norm_attrs(m):
    attrs = {k: re.sub(r'\s+', ' ', v).strip() for k, v in ATTR.findall(m.group(2))}
    for k in ("stroke", "fill"):  # colour is driven by currentColor
        if k in attrs and attrs[k] not in ("none", "currentColor"):
            attrs[k] = "currentColor"
    s = "".join(f' {k}="{v}"' for k, v in sorted(attrs.items()))
    return f"<{m.group(1)}{s}{m.group(3) and '/'}>"

def normalise(inner):
    inner = re.sub(r'<!--.*?-->', '', inner, flags=re.S)
    inner = re.sub(r'\s+', ' ', inner).strip()
    inner = re.sub(r'>\s+<', '><', inner)
    return TAG.sub(norm_attrs, inner)

def rounded(markup):  # near-duplicate key: numbers snapped to 0.5
    return NUM.sub(lambda m: str(round(float(m.group()) * 2) / 2), markup)

def info(markup):
    sw = re.findall(r'stroke-width="([\d.]+)"', markup)
    width = collections.Counter(sw).most_common(1)[0][0] if sw else "1.3"
    fill = any(v not in ("none",) for v in re.findall(r'\bfill="([^"]*)"', markup))
    return width, fill

# 1. extract
icons = []  # dicts: id, file, viewBox, markup
for f in sorted(ROOT.glob("*.html")):
    t = f.read_text(encoding="utf-8")
    spans = []
    for m in re.finditer(r'<symbol\b([^>]*)>(.*?)</symbol>', t, re.S):
        a = dict(ATTR.findall(m.group(1)))
        icons.append(dict(id=a.get("id"), file=f.name, vb=a.get("viewBox", ""), markup=normalise(m.group(2))))
        spans.append(m.span())
    for m in re.finditer(r'<svg\b([^>]*)>(.*?)</svg>', t, re.S):
        if any(s <= m.start() < e for s, e in spans):
            continue
        a = dict(ATTR.findall(m.group(1)))
        if a.get("viewBox") != GRID or "<use" in m.group(2) or not m.group(2).strip():
            continue
        icons.append(dict(id=None, file=f.name, vb=GRID, markup=normalise(m.group(2))))
for i in icons:
    i["width"], i["fill"] = info(i["markup"])
    i["key"] = (i["vb"], i["markup"])
    if not i["id"]:
        i["id"] = "inline-" + hashlib.md5(i["markup"].encode()).hexdigest()[:8]
        i["anon"] = True

# 2. distinct drawings
D = {}
for i in icons:
    d = D.setdefault(i["key"], dict(vb=i["vb"], markup=i["markup"], ids=collections.Counter(), files=set(), width=i["width"], fill=i["fill"]))
    d["ids"][i["id"]] += 1
    d["files"].add(i["file"])
drawings = list(D.values())
byid = collections.defaultdict(list)
for d in drawings:
    d["id"] = d["ids"].most_common(1)[0][0]
    byid[d["id"]].append(d)
for sid, ds in byid.items():
    ds.sort(key=lambda d: (-len(d["files"]), d["markup"]))
    for n, d in enumerate(ds):
        d["sid"] = sid if n == 0 else f"{sid}-v{n+1}"
# a drawing under several ids is one drawing; ids of other names are aliases; id-conflicts use all ids
idvars = collections.defaultdict(list)
for d in drawings:
    for i in d["ids"]:
        if not i.startswith("inline-"):
            idvars[i].append(d)
conflicts = {i: sorted(v, key=lambda d: d["sid"]) for i, v in idvars.items() if len(v) > 1}
identical = [d for d in drawings if len([i for i in d["ids"] if not i.startswith("inline-")]) > 1]
rk = collections.defaultdict(list)
for d in drawings:
    rk[(d["vb"], rounded(d["markup"]))].append(d)
near = [g for g in rk.values() if len(g) > 1]
off = [d for d in drawings if d["vb"] != GRID or d["fill"]]
drawings.sort(key=lambda d: (-len(d["files"]), d["sid"]))

# 3. sprite
def sym(d):
    return (f'<symbol id="{d["sid"]}" viewBox="{d["vb"]}" stroke-linecap="round" stroke-linejoin="round" '
            f'stroke-width="{d["width"]}">{d["markup"]}</symbol>')
sprite_body = "\n".join(sym(d) for d in drawings)
OUT.mkdir(exist_ok=True)
(OUT / "sprite.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg">\n{sprite_body}\n</svg>\n', encoding="utf-8")

# 4. contact sheet
E = html.escape
def cell(d, extra=""):
    ids = ", ".join(sorted(d["ids"])) if len(d["ids"]) > 1 else ""
    return (f'<div class="c" title="{E(ids)}"><svg class="ic" viewBox="{d["vb"]}"><use href="#{d["sid"]}"/></svg>'
            f'<b>{E(d["sid"])}</b><i>{len(d["files"])} files &middot; w{d["width"]}{" &middot; fill" if d["fill"] else ""}</i>{extra}</div>')
def files(d):
    return f'<small>{E(", ".join(sorted(d["files"])))}</small>'
sec_conf = "".join(f'<div class="g"><h3>{E(i)}</h3>' + "".join(cell(d, files(d)) for d in v) + '</div>' for i, v in sorted(conflicts.items()))
sec_ident = "".join('<div class="g">' + cell(d, f'<small>ids: {E(", ".join(sorted(d["ids"])))}</small>') + '</div>' for d in identical)
sec_near = "".join('<div class="g">' + "".join(cell(d) for d in g) + '</div>' for g in sorted(near, key=lambda g: g[0]["sid"]))
sec_off = "".join(cell(d, f'<small>vb {E(d["vb"])}</small>') for d in off)
summary = (f'{len(drawings)} distinct drawings &middot; {len(conflicts)} conflicting ids &middot; '
           f'{len(identical)} identical drawings under different ids &middot; {len(near)} near-duplicate groups &middot; {len(off)} off-grid or filled')
page = f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Icon contact sheet</title>
<link rel="stylesheet" href="../editor-kit.css">
<style>
.ic{{width:var(--sz,16px);height:var(--sz,16px);fill:none;stroke:currentColor;overflow:visible}}
body{{--sz:16px;color:var(--n11)}} body.ember{{color:var(--ember)}} body.s24{{--sz:24px}} body.s12{{--sz:12px}}
body.w13 symbol *{{stroke-width:1.3!important}} body.w15 symbol *{{stroke-width:1.5!important}}
.bar{{display:flex;gap:18px;align-items:center;margin:10px 0 18px;flex-wrap:wrap}} .bar button{{background:var(--n3);color:var(--n11);border:1px solid var(--n6);padding:3px 9px;cursor:pointer}}
.bar button.on{{border-color:var(--ember);color:var(--ember)}} .grid,.g{{display:flex;flex-wrap:wrap;gap:8px}} .g{{margin:6px 0;padding:6px;border:1px solid var(--n5)}}
.g h3{{width:100%;margin:0;font-size:12px}} .c{{width:130px;padding:8px;background:var(--n2);border:1px solid var(--n5);display:flex;flex-direction:column;gap:3px;align-items:flex-start}}
.c b{{font-weight:500;word-break:break-all}} .c i,.c small{{font-style:normal;color:var(--n9);font-size:10px;word-break:break-word}} h2{{margin-top:32px}}
</style></head><body>
<svg width="0" height="0" style="position:absolute" xmlns="http://www.w3.org/2000/svg">{sprite_body}</svg>
<h1>Icon contact sheet</h1><p>{summary}</p>
<div class="bar"><span>Size <button data-g="s" data-v="s16" class="on">16</button><button data-g="s" data-v="s24">24</button><button data-g="s" data-v="s12">12</button></span>
<span>Stroke <button data-g="w" data-v="w0" class="on">original</button><button data-g="w" data-v="w13">1.3</button><button data-g="w" data-v="w15">1.5</button></span>
<span>Colour <button data-g="c" data-v="c0" class="on">coal n11</button><button data-g="c" data-v="ember">ember</button></span></div>
<h2>All icons ({len(drawings)}), by usage</h2><div class="grid">{"".join(cell(d) for d in drawings)}</div>
<h2>Conflicting ids ({len(conflicts)})</h2>{sec_conf}
<h2>Identical drawings under different ids ({len(identical)})</h2>{sec_ident}
<h2>Near-duplicates ({len(near)} groups)</h2>{sec_near}
<h2>Off-grid or filled ({len(off)})</h2><div class="grid">{sec_off}</div>
<script>
var G={{s:["s16","s24","s12"],w:["w0","w13","w15"],c:["c0","ember"]}};
document.querySelectorAll(".bar button").forEach(function(b){{b.onclick=function(){{
 var g=b.dataset.g;G[g].forEach(function(x){{document.body.classList.remove(x)}});document.body.classList.add(b.dataset.v);
 document.querySelectorAll('.bar button[data-g="'+g+'"]').forEach(function(o){{o.classList.toggle("on",o===b)}});}}}});
</script></body></html>
'''
(OUT / "contact-sheet.html").write_text(page, encoding="utf-8")

# 5. README
(OUT / "README.md").write_text(f'''# Editor icon inventory

Generated from `../*.html` ({len(set(i["file"] for i in icons))} files with icons, {len(icons)} icon definitions).

- Distinct drawings: {len(drawings)}
- Conflicting ids (same id, different drawing; suffixed `-v2`, `-v3` in the sprite): {len(conflicts)}
- Identical drawings under different ids: {len(identical)}
- Near-duplicate groups (same markup with numbers rounded to 0.5): {len(near)}
- Off-grid (viewBox not `0 0 16 16`) or filled: {len(off)}

Files: [`sprite.svg`](sprite.svg) (one symbol per drawing, `currentColor`), [`contact-sheet.html`](contact-sheet.html) (open in a browser; sprite is inlined so it works from file://), `extract_icons.py`. The owner's choices are in [icon picks](picks.md); the topic is [editor UI design](../../../topics/editor-ui/index.md).

Regenerate: `python -I extract_icons.py` from this folder (or pass the editor-ui dir as argument). Inline `<svg viewBox="0 0 16 16">` icons without a symbol get an `inline-<hash>` id.
''', encoding="utf-8")
print(summary)
