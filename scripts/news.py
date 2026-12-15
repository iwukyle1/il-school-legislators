"""Nightly news finder for the Fund Illinois Schools site.

Pulls recent articles about Illinois school funding from news feeds, keeps the ones
that are about funding, budgets, cuts or staffing, tags each with the school
district(s) it names, and writes data/news.json for the site.

Hide an article: add its link to data/news_hide.json (a JSON list of URLs).
Never fails the nightly job: problems are printed and the previous news.json is kept.

Usage: python scripts/news.py [--dry-run]
"""
import json, re, sys, html, time, datetime as dt, urllib.parse, email.utils
from pathlib import Path
import requests
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
UA = {"User-Agent": "Mozilla/5.0 (FundIllinoisSchools news finder; github.com/iwukyle1/il-school-legislators)"}
KEEP_DAYS = 180
MAX_ITEMS = 400

GNEWS = "https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"
QUERIES = [
    '"evidence-based funding" Illinois',
    'Illinois school district budget cuts',
    'Illinois school district layoffs teachers',
    'Illinois school district deficit',
    'Illinois school funding state budget',
    'Illinois school district "reduction in force"',
    'Illinois schools counselors social workers shortage',
    'Illinois school district referendum tax',
]
FEEDS = [
    "https://capitolnewsillinois.com/feed/",
    "https://www.ift-aft.org/blog-feed.xml",
]
TOPIC = re.compile(r"\b(fund(s|ed|ing)?|budget|deficit|cuts?|layoffs?|laid off|reduction in force|RIF|staff(ing)?|"
                   r"teachers?|counselors?|social workers?|nurses?|class sizes?|evidence[- ]based|EBF|referendum|tax(es)?|levy|"
                   r"shortfall|underfund\w*|state aid|layoff)\b", re.I)
ILLINOIS = re.compile(r"\bIllinois\b|\bIll\.|Chicago|Springfield|Cook County|DuPage|Peoria|Rockford|Aurora|Elgin|Joliet|"
                      r"Waukegan|Champaign|Urbana|Cicero|Bloomington|Decatur|Kankakee|Carbondale|Quincy|Moline|Rock Island", re.I)

def log(*a): print("[news]", *a, flush=True)

def fetch(url):
    for i in range(3):
        try:
            r = requests.get(url, headers=UA, timeout=30)
            if r.status_code == 200: return r.content
            log("HTTP", r.status_code, url)
        except Exception as e:
            log("error", url, e)
        time.sleep(2 * (i + 1))
    return None

def text(el, tag):
    x = el.find(tag)
    return html.unescape(re.sub(r"<[^>]+>", " ", x.text or "")).strip() if x is not None and x.text else ""

def parse(xml_bytes, default_source=""):
    out = []
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as e:
        log("bad feed", e); return out
    for it in root.iter("item"):
        title, link = text(it, "title"), text(it, "link")
        if not title or not link: continue
        src_el = it.find("source")
        source = (src_el.text or "").strip() if src_el is not None and src_el.text else default_source
        if source and title.endswith(" - " + source): title = title[: -len(source) - 3]
        pub = text(it, "pubDate")
        try: d = email.utils.parsedate_to_datetime(pub).date() if pub else None
        except Exception: d = None
        out.append({"t": title, "u": link, "s": source, "d": d.isoformat() if d else "",
                    "x": title + " " + text(it, "description")})
    return out

# ---------- match articles to school districts ----------
STOP = {"school", "district", "community", "consolidated", "unit", "high", "elementary", "township", "twp", "public",
        "schools", "comm", "cons", "c", "u", "sd", "cusd", "ccsd", "chsd", "hsd", "esd", "no", "of", "the", "and", "area",
        "city", "county", "park", "valley", "grove", "heights", "lake", "river", "united", "central", "north", "south",
        "east", "west", "new", "mount", "st"}

def district_patterns(schools):
    """[(id, place_regex, number_or_None, full_name_regex)]"""
    pats = []
    for s in schools:
        sid, name = s[0], s[1]
        m = re.search(r"(\d+[A-Z]?)\s*$", name)
        num = m.group(1) if m else None
        words = re.split(r"[\s\-/]+", re.sub(r"\d+[A-Z]?\s*$", "", name))
        place = []
        for w in words:
            if w.lower().strip(".") in STOP or not w: break
            place.append(re.escape(w.strip(".")))
        if not place: place = [re.escape(words[0])] if words and words[0] else []
        if not place: continue
        full = re.compile(r"\b" + re.escape(name) + r"\b", re.I)
        pats.append((sid, re.compile(r"\b" + r"[\s\-]+".join(place) + r"\b", re.I), num, full, " ".join(place)))
    return pats

def match(item, pats):
    x = item["x"]
    hits = set()
    nums = set(re.findall(r"\b(?:District|Dist\.?|SD|D|CUSD|CCSD|CHSD|HSD|ESD|No\.?)\s*#?\s*(\d+[A-Z]?)\b", x, re.I))
    for sid, place, num, full, _ in pats:
        if full.search(x): hits.add(sid); continue
        if num and num in nums and place.search(x): hits.add(sid)
    if re.search(r"\b(CPS|Chicago Public Schools)\b", x) and "1709930" in {p[0] for p in pats}: hits.add("1709930")
    return sorted(hits)

def main(dry=False):
    schools = json.loads((DATA / "schools.json").read_text())
    pats = district_patterns(schools)
    hide = set()
    hp = DATA / "news_hide.json"
    if hp.exists():
        try: hide = set(json.loads(hp.read_text()))
        except Exception as e: log("news_hide.json unreadable:", e)
    old = {}
    op = DATA / "news.json"
    if op.exists():
        try: old = json.loads(op.read_text())
        except Exception: old = {}
    items = {i["u"]: i for i in old.get("items", [])}
    # WSTU and every-district name searches would be too many; search WSTU districts by name
    wstu = []
    wp = DATA / "wstu.json"
    if wp.exists():
        try: wstu = json.loads(wp.read_text())
        except Exception: wstu = []
    names = {s[0]: s[1] for s in schools}
    queries = QUERIES + [f'"{names[i]}"' for i in wstu if i in names]
    got = 0
    for q in queries:
        b = fetch(GNEWS.format(q=urllib.parse.quote(q)))
        if b:
            for it in parse(b): items.setdefault(it["u"], it); got += 1
        time.sleep(1)
    for f in FEEDS:
        b = fetch(f)
        if b:
            for it in parse(b, urllib.parse.urlparse(f).netloc.replace("www.", "")): items.setdefault(it["u"], it); got += 1
    log("fetched", got, "articles")
    cutoff = (dt.date.today() - dt.timedelta(days=KEEP_DAYS)).isoformat()
    out = []
    for it in items.values():
        if it["u"] in hide: continue
        if it.get("d") and it["d"] < cutoff: continue
        x = it.get("x") or it["t"]
        if not TOPIC.search(x) or not ILLINOIS.search(x + " " + it.get("s", "")): continue
        it["sd"] = match({"x": x}, pats) if "x" in it else it.get("sd", [])
        out.append(it)
    # de-duplicate near-identical headlines
    seen, final = set(), []
    for it in sorted(out, key=lambda i: i.get("d", ""), reverse=True):
        key = re.sub(r"\W+", " ", it["t"].lower()).strip()[:80]
        if key in seen: continue
        seen.add(key); final.append(it)
    final = final[:MAX_ITEMS]
    for it in final: it.pop("x", None)
    res = {"updated": dt.date.today().isoformat(), "items": final}
    log(len(final), "articles kept,", sum(1 for i in final if i["sd"]), "matched to districts")
    if not dry and (final or not old):
        op.write_text(json.dumps(res, ensure_ascii=False, separators=(",", ":")))

if __name__ == "__main__":
    try:
        main("--dry-run" in sys.argv)
    except Exception as e:
        log("failed, keeping previous news.json:", e)
