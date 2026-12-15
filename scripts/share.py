"""Builds link previews for sharing (run while assembling the site, not saved in the repository).

Writes into the site folder given as the first argument (default _site):
  og/site.png            the preview image for every page
  og/<district id>.png   one preview image per school district
  d/<district id>.html   a share link for each district: shows the district's own preview on
                         Facebook, X, texts and email, then sends people to its page on the map

Usage: python scripts/share.py _site
"""
import json, sys, os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "_site")
BASE = "https://iwukyle1.github.io/il-school-legislators/"
W, H = 1200, 630
PURPLE, INK, MUTE, RED, BG, GREEN = (106, 63, 181), (20, 23, 28), (91, 98, 112), (201, 71, 61), (255, 255, 255), (31, 122, 77)
FONT_DIRS = ["/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/dejavu", "/usr/share/fonts/TTF"]


def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    for d in FONT_DIRS:
        p = os.path.join(d, name)
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default(size=size)


F = {k: font(*v) for k, v in {"brand": (30, True), "name": (52, True), "name2": (42, True), "big": (130, True), "mid": (34, False),
                               "midb": (34, True), "foot": (26, True), "small": (24, False)}.items()}


def wrap(d, text, f, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= width:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def money(n):
    n = abs(n)
    if n >= 1e9:
        return f"${n / 1e9:.2f} billion"
    if n >= 1e6:
        return f"${n / 1e6:.1f} million"
    return f"${round(n):,}"


def card(path, title, big, big_color, lines, sub):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 84], fill=PURPLE)
    d.rounded_rectangle([48, 20, 92, 64], 9, fill=BG)
    d.line([(58, 54), (58, 36), (70, 31), (82, 36), (82, 54)], fill=PURPLE, width=4, joint="curve")
    d.text((110, 42), "Fund Illinois Schools", font=F["brand"], fill=BG, anchor="lm")
    y = 112
    nf = F["name"] if d.textlength(title, font=F["name"]) <= W - 96 else F["name2"]
    for ln in wrap(d, title, nf, W - 96)[:2]:
        d.text((48, y), ln, font=nf, fill=INK)
        y += 58 if nf is F["name"] else 50
    y += 6
    if big:
        d.text((44, y), big, font=F["big"], fill=big_color)
        bw = d.textlength(big, font=F["big"])
        d.text((48 + bw + 18, y + 86), sub, font=F["midb"], fill=MUTE, anchor="ls")
        y += 150
    for i, ln in enumerate(lines[:2]):
        for part in wrap(d, ln, F["mid"], W - 96)[:2]:
            d.text((48, y), part, font=F["mid"], fill=INK if i == 0 else MUTE)
            y += 44
        y += 8
    d.rectangle([0, H - 64, W, H], fill=(246, 247, 249))
    d.text((48, H - 32), "Let's Fully Fund Our Public Schools", font=F["foot"], fill=PURPLE, anchor="lm")
    d.text((W - 48, H - 32), "iwukyle1.github.io/il-school-legislators", font=F["small"], fill=MUTE, anchor="rm")
    im.quantize(colors=48, method=Image.Quantize.MEDIANCUT).save(path, "PNG", optimize=False)


def page(id_, name, desc, title):
    e = lambda s: s.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<meta property="og:type" content="website"><meta property="og:site_name" content="Fund Illinois Schools">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{BASE}d/{id_}.html"><meta property="og:image" content="{BASE}og/{id_}.png">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="{BASE}index.html#sd-{id_}">
<meta http-equiv="refresh" content="0;url=../index.html#sd-{id_}">
</head><body><p><a href="../index.html#sd-{id_}">{e(name)}: see its funding and who represents it</a></p>
<script>location.replace('../index.html#sd-{id_}')</script></body></html>
"""


def main():
    (OUT / "og").mkdir(parents=True, exist_ok=True)
    (OUT / "d").mkdir(parents=True, exist_ok=True)
    schools = json.loads((DATA / "schools.json").read_text())
    ebf = json.loads((DATA / "ebf.json").read_text())
    E, P = ebf.get("d", {}), ebf.get("p", {})
    fy = (json.loads((DATA / "meta.json").read_text()).get("ebf_fy") if (DATA / "meta.json").exists() else "") or ""
    mc = {}
    if (DATA / "mcat.json").exists():
        mc = json.loads((DATA / "mcat.json").read_text()).get("d", {})
    allg = [e for e in E.values()]
    gap = sum(e[7] for e in allg if e[7] > 0)
    below = sum(1 for e in allg if e[6] < 0.9)
    card(OUT / "og" / "site.png", "Illinois public schools are short of what the state's own formula says they need",
         money(gap).replace(" billion", "B").replace(" million", "M"), RED,
         [f"{below} of {len(allg)} school districts are below 90% of full funding.",
          "Look up any district: its funding, what the state owes it, and who represents it."], "short statewide")
    n = 0
    for s in schools:
        id_, name = s[0], s[1]
        k = id_ if id_ in E else P.get(id_)
        e = E.get(k) if k else None
        lines = []
        if e:
            pct = round(e[6] * 100)
            if e[7] > 0:
                lines.append(f"{money(e[7])} short of what the state's own formula says it needs (${round(e[7] / (e[3] or 1)):,} per student).")
            else:
                lines.append("At or above the state's full funding target.")
        m = mc.get(id_) or (mc.get(P.get(id_)) if P.get(id_) else None)
        if m:
            unpaid = m[4] + m[6] - m[5] - m[7]
            if unpaid > 1000:
                lines.append(f"The state left {money(unpaid)} in busing costs unpaid in FY 2026.")
        title = f"{name}: {pct}% funded" if e else name
        desc = " ".join(lines) or "Funding and legislators for this Illinois school district."
        desc += " See who represents it and write to them."
        card(OUT / "og" / f"{id_}.png", name, f"{pct}%" if e else "", RED if e and e[6] < 0.9 else GREEN,
             lines, f"funded{(' · FY ' + str(fy)) if fy else ''}" if e else "")
        (OUT / "d" / f"{id_}.html").write_text(page(id_, name, desc + " Let's Fully Fund Our Public Schools.", title))
        n += 1
    print(f"[share] {n} district previews")


if __name__ == "__main__":
    main()
