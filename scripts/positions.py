"""Union positions on bills.

Illinois bills: witness slips filed with the General Assembly for the Illinois Federation of Teachers (the state
federation only, not locals) and the Illinois AFL-CIO. Slips are public on ilga.gov; each one records an
organization's position (proponent / opponent) on a bill or amendment at a committee hearing.

Congress: AFL-CIO key votes (aflcio.org legislative scorecard) are matched to roll calls in congress.py;
AFT positions are kept by hand in data/aft_positions.json (the AFT publishes letters, not a scorecard).

Called from update.py (job "slips"). H is the update module.
"""
import datetime as dt, html, json, re, time
from concurrent.futures import ThreadPoolExecutor

SLIPS_PAGE = "https://www.ilga.gov/Legislation/BillStatus/WitnessSlips?{q}"
SLIPS_EXPORT = "https://www.ilga.gov/Legislation/BillStatus/ExportWitnessSlips?legdocid={d}&legislationname={n}"
FIRST_GA = 96                       # no electronic slips are posted for earlier General Assemblies

IFT_NAMES = {"ift", "illinoisfederationofteachers", "illinoisfederationofteachersift", "iftillinoisfederationofteachers"}
AFL_NAMES = {"ilaflcio", "illinoisaflcio", "illinoisstateaflcio", "ilstateaflcio", "aflcioillinois", "theillinoisaflcio"}
BLANK = {"", "self", "na", "none", "myself", "n/a"}


def org_of(firm, rep):
    """'I' (Illinois Federation of Teachers), 'A' (Illinois AFL-CIO) or None. Uses who the slip says it
    represents; the firm field only counts when that is blank. Locals and other affiliates never match."""
    who = rep if re.sub(r"[^a-z/]", "", rep.lower()) not in BLANK else firm
    if re.sub(r"[^a-z/]", "", rep.lower()) in {"self", "myself"}:
        return None
    n = re.sub(r"[^a-z0-9]", "", who.lower())
    if "local" in n or re.search(r"\d", n):
        return None
    core = n.replace("aflcio", "") if n not in AFL_NAMES else n
    core = re.sub(r"aft$", "", core)
    if core in IFT_NAMES or n in IFT_NAMES:
        return "I"
    if n in AFL_NAMES:
        return "A"
    return None


def parse_doc_links(page):
    """[(legdocid, label)] from a bill's witness slip page."""
    out, seen = [], set()
    for m in re.finditer(r'<a[^>]+href="[^"]*WitnessSlips\?LegDocId=(\d+)[^"]*"[^>]*>(.*?)</a>', page, re.S | re.I):
        d, lab = m.group(1), re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", m.group(2)))).strip()
        if d not in seen:
            seen.add(d); out.append((d, lab))
    return out


def parse_export(text, label):
    """-> [[org, pos, date, version, committee]] for IFT / Illinois AFL-CIO slips in one export file."""
    out = []
    for line in text.splitlines()[1:]:
        f = line.split("|")
        if len(f) < 7: continue
        org = org_of(f[2].strip(), f[3].strip())
        if not org: continue
        pos = {"proponent": "S", "opponent": "O"}.get(f[4].strip().lower(), "N")
        out.append([org, pos, f[6].strip()[:10], label, f[5].strip()])
    return sorted({tuple(x) for x in out})


def bill_key(q):
    p = dict(kv.split("=", 1) for kv in q.split("&") if "=" in kv)
    return f"{p.get('GAID')}-{p.get('DocTypeID')}-{p.get('DocNum')}"


def fetch_bill(H, q, ga_num):
    p = dict(kv.split("=", 1) for kv in q.split("&") if "=" in kv)
    cookies = {"ILGA.Web.GAId": p.get("GAID", ""), "ILGA.Web.GANum": str(ga_num)}
    page = H.get(SLIPS_PAGE.format(q=q), tries=3, cookies=cookies, timeout=60).text
    name = f"{p.get('DocTypeID')}{int(p.get('DocNum', 0)):04d}"
    rows = []
    for d, lab in parse_doc_links(page):
        txt = H.get(SLIPS_EXPORT.format(d=d, n=name), tries=3, cookies=cookies, timeout=60).text
        rows += [list(r) for r in parse_export(txt, lab or name)]
    return rows


def update_slips(meta, dry, H, budget_s=1200, workers=6, today=None):
    votes = H.load("votes.json")
    cache_path = H.DATA / "slips_cache.json"
    cache = json.loads(cache_path.read_text()) if cache_path.exists() else {}
    today = (today or dt.date.today()).isoformat()
    gas = [int(re.match(r"\d+", b[3]).group()) for b in votes["b"]]
    cur = max(gas)
    todo = []
    for b, ga in zip(votes["b"], gas):
        if ga < FIRST_GA: continue
        q = b[2].rsplit("&GA=", 1)[0]
        k = bill_key(q)
        # past sessions never change once read; the current session is re-read every night
        if k in cache and (ga < cur or cache[k].get("t") == today): continue
        todo.append((k, q, ga))
    todo.sort(key=lambda x: (-x[2], x[0]))
    t0, done, fails = time.time(), 0, 0

    def work(item):
        k, q, ga = item
        if time.time() - t0 > budget_s: return k, None
        try:
            return k, fetch_bill(H, q, ga)
        except Exception as e:
            return k, e

    with ThreadPoolExecutor(workers) as ex:
        for k, res in ex.map(work, todo):
            if res is None: continue
            if isinstance(res, Exception):
                fails += 1; continue
            cache[k] = {"t": today, "s": res}; done += 1
    left = sum(1 for k, q, ga in todo if k not in cache or cache[k].get("t") != today) if todo else 0
    out = {k: v["s"] for k, v in cache.items() if v.get("s")}
    if not dry:
        cache_path.write_text(json.dumps(cache, separators=(",", ":")))
        rp = H.DATA / "state_reasons.json"                  # hand-kept reasons, shown on the site with each label
        reasons = json.loads(rp.read_text()).get("bills", {}) if rp.exists() else {}
        H.save("slips.json", {"b": out, "r": reasons, "checked": today})
    meta["slips_checked"] = today
    n_i = sum(any(r[0] == "I" for r in v) for v in out.values()); n_a = sum(any(r[0] == "A" for r in v) for v in out.values())
    msg = [f"Witness slips: {done} bills read; IFT positions on {n_i} bills, Illinois AFL-CIO on {n_a}"]
    if left: msg.append(f"Witness slips: {left} bills still to read (continues next run)")
    if fails > 20: raise RuntimeError(f"witness slips: {fails} bills could not be read")
    return msg
