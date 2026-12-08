"""Illinois members of Congress: roster, contacts and photos, education & labor roll-call votes,
congressional district maps, and how much of each school district lies in each congressional district.

Called from update.py (jobs "congress", "congress_votes" and "congress_geo"). H is the update module,
passed in so this file can use its shared helpers (get, load, save, log, encode_votes, decode_ring).

Sources (no API keys):
  - Members, offices, phones, contact forms, terms: unitedstates/congress-legislators (public domain)
  - Photos: unitedstates/images (public domain, from the Government Publishing Office)
  - Roll calls and how each member voted: Voteview (UCLA), updated as votes are taken
  - Which bills count as education / labor: each bill's status file on govinfo.gov (Library of Congress
    policy area and committee referrals)
  - District maps: Census Bureau TIGERweb; population shares from 2020 Census blocks
"""
import csv, datetime as dt, html, io, json, re, struct, time, zipfile
from xml.etree import ElementTree as ET

CL = "https://unitedstates.github.io/congress-legislators"
PHOTO = "https://unitedstates.github.io/images/congress/225x275/{}.jpg"
VOTEVIEW = "https://voteview.com/static/data/out"
GOVINFO = "https://www.govinfo.gov/bulkdata/BILLSTATUS/{c}/{t}/BILLSTATUS-{c}{t}{n}.xml"
TIGER = "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/Legislative/MapServer"
BLOCKS = "https://www2.census.gov/geo/tiger/TIGER2020/TABBLOCK20/tl_2020_17_tabblock20.zip"
FIRST_CONGRESS = 113                      # bill status files on govinfo start with the 113th Congress (2013)
POLICY = {"Education", "Labor and Employment"}
LHHS = re.compile(r"Departments? of Labor, Health and Human Services,? and Education", re.I)
BILL = re.compile(r"^(HR|S|HJRES|SJRES|HCONRES|SCONRES|HRES|SRES)\s*(\d+)$")
SLUG = {"hr": "house-bill", "s": "senate-bill", "hjres": "house-joint-resolution", "sjres": "senate-joint-resolution",
        "hconres": "house-concurrent-resolution", "sconres": "senate-concurrent-resolution",
        "hres": "house-resolution", "sres": "senate-resolution"}
LABEL = {"hr": "H.R.", "s": "S.", "hjres": "H.J.Res.", "sjres": "S.J.Res.", "hconres": "H.Con.Res.",
         "sconres": "S.Con.Res.", "hres": "H.Res.", "sres": "S.Res."}
PARTY = {"Democrat": "D", "Republican": "R", "Independent": "I"}


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"

def current_congress(today=None):
    d = today or dt.date.today()
    y = d.year - (1 if (d.month == 1 and d.day < 3) else 0)
    return (y - 1789) // 2 + 1


# ------------------------------------------------------------------ roster
def office_lines(o):
    lines = [x for x in [o.get("building"), " ".join(filter(None, [o.get("address"), o.get("suite")])),
                         ", ".join(filter(None, [o.get("city"), " ".join(filter(None, [o.get("state"), o.get("zip")]))]))] if x]
    return lines

def build_roster(current, offices, elect, today=None):
    """current: legislators-current records; offices: district-offices records; elect: members-elect overlay."""
    today = today or dt.date.today()
    offs = {o["id"]["bioguide"]: o.get("offices", []) for o in offices}
    out = []
    for l in current:
        t = l["terms"][-1]
        if t.get("state") != "IL": continue
        bg = l["id"]["bioguide"]; ch = "C" if t["type"] == "rep" else "U"
        name = l["name"].get("official_full") or f"{l['name']['first']} {l['name']['last']}"
        first = min(x["start"] for x in l["terms"] if x["type"] == t["type"])[:4]
        dc = [a for a in [re.sub(r"\s+Washington.*$", "", t.get("address", "")).strip(), "Washington, DC 20515" if ch == "C" else "Washington, DC 20510"] if a]
        ct = {"dc": dc, "phone": t.get("phone", ""), "form": t.get("contact_form", ""), "web": t.get("url", ""),
              "offices": [{"lines": [x for x in [" ".join(filter(None, [o.get("address"), o.get("suite")])),
                                                  ", ".join(filter(None, [o.get("city"), " ".join(filter(None, [o.get("state"), o.get("zip")]))]))] if x],
                           "phone": o.get("phone", "")} for o in offs.get(bg, [])]}
        wiki = l["id"].get("wikipedia")
        out.append({"k": f"C{t['district']}" if ch == "C" else f"U{bg}", "c": ch, "n": t.get("district", 0) if ch == "C" else 0,
                    "name": name, "p": PARTY.get(t.get("party"), t.get("party", "")[:1]), "bg": bg, "st": "cur",
                    "since": first, "end": t["end"], "photo": PHOTO.format(bg),
                    "wiki": f"https://en.wikipedia.org/wiki/{wiki.replace(' ', '_')}" if wiki else "", "ct": ct})
    # members-elect: shown until the official list names whoever now holds the seat
    start = dt.date.fromisoformat(elect.get("start", "1900-01-01")) if elect else None
    for seat in (elect or {}).get("seats", []):
        if start and any(r["k"] == seat.get("k") and r["end"] > elect["start"] for r in out):
            continue                                                    # official list already has the new term
        if start and seat.get("replaces") and not any(r["bg"] == seat["replaces"] for r in out) and today >= start:
            continue                                                    # outgoing member gone: official list has caught up
        keep = [r for r in out if not (r["k"] == seat.get("k") or (seat.get("replaces") and r["bg"] == seat["replaces"]))]
        bg = seat.get("bioguide", "")
        new = {"k": seat.get("k") or f"U{bg or seat['name'].replace(' ', '')}", "c": seat["c"], "n": seat.get("n", 0),
               "name": seat["name"], "p": seat["p"], "bg": bg, "st": "new", "since": elect["start"][:4], "end": "",
               "photo": PHOTO.format(bg) if bg else "", "wiki": seat.get("wiki", ""), "ct": None,
               "replaces": seat.get("replaces_name", "")}
        out = keep + [new]
    out.sort(key=lambda r: (r["c"] != "U", r["n"], r["name"]))
    return out

def update_congress(meta, dry, H, current=None, offices=None):
    if current is None:
        current = H.get(f"{CL}/legislators-current.json").json()
        offices = H.get(f"{CL}/legislators-district-offices.json").json()
    elect = json.loads((H.DATA / "congress_elect.json").read_text()) if (H.DATA / "congress_elect.json").exists() else {}
    reps = build_roster(current, offices, elect)
    if sum(r["c"] == "C" for r in reps) != 17 or sum(r["c"] == "U" for r in reps) != 2:
        raise RuntimeError(f"Congress roster looks wrong ({len(reps)} members); keeping the old one")
    old = {r["k"]: r for r in (H.load("congress_reps.json") if (H.DATA / "congress_reps.json").exists() else [])}
    changes = [f"Congress: {r['name']} now listed for {'IL-' + str(r['n']) if r['c'] == 'C' else 'U.S. Senate'}"
               for r in reps if old.get(r["k"], {}).get("name") not in (None, r["name"])]
    if not dry: H.save("congress_reps.json", reps)
    return changes


# ------------------------------------------------------------------ votes
def primary_committee(bill):
    """System code of the committee a bill was first referred to (the primary committee)."""
    c = bill.find("committees")
    if c is None: return ""
    if c.find("billCommittees") is not None: c = c.find("billCommittees")
    best = None
    for i, it in enumerate(c.findall("item")):
        code = (it.findtext("systemCode") or "").lower()
        dates = [a.findtext("date") or "" for a in it.findall("activities/item") if "referred" in (a.findtext("name") or "").lower()]
        k = (min(dates) if dates else "9999", i)
        if code and (best is None or k < best[0]): best = (k, code)
    return best[1] if best else ""

def classify_bill(xml_bytes):
    """-> (title, include?, policy area) from a govinfo BILLSTATUS file (old and new layouts).
    A bill counts if the Library of Congress files it under Education or Labor and Employment, if the House
    Education and Workforce Committee was its primary committee, or if it is the Labor-HHS-Education spending bill."""
    root = ET.fromstring(xml_bytes)
    bill = root.find("bill") if root.find("bill") is not None else root
    title = (bill.findtext("title") or "").strip()
    policy = (bill.findtext("policyArea/name") or "").strip()
    inc = policy in POLICY or primary_committee(bill).startswith("hsed") or bool(LHHS.search(title))
    return title, inc, policy

def read_csv(text):
    return list(csv.DictReader(io.StringIO(text)))

def cast(code):
    c = int(float(code))
    return {1: "Y", 2: "Y", 3: "Y", 4: "N", 5: "N", 6: "N", 7: "P", 8: "P", 9: "V"}.get(c)

def vote_url(ch, congress, session, num, date):
    if ch == "H":
        return f"https://clerk.house.gov/Votes/{date[:4]}{int(num)}"
    return (f"https://www.senate.gov/legislative/LIS/roll_call_votes/vote{congress}{session}/"
            f"vote_{congress}_{session}_{int(num):05d}.htm")

AFL = "https://aflcio.org"
AFL_LIST = AFL + "/views/ajax?_wrapper_format=drupal_ajax&view_name=scorecard_key_votes&view_display_id=votes_list&view_args={y}%2F{ch}&page={p}"


def parse_afl_list(commands):
    """Rows of one AFL-CIO key-vote list page -> ([(date, url, title, 'S'|'O')], more pages?)."""
    page = "".join(c.get("data", "") for c in commands if isinstance(c, dict) and isinstance(c.get("data"), str))
    rows = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S):
        m = re.search(r'vote-month">\s*(\w+)\s*</div>\s*<div class="vote-day">\s*(\d+)\s*</div>\s*<div class="vote-year">\s*(\d{4})', tr)
        a = re.search(r'<a href="(/scorecard/votes/[^"]+)"[^>]*>(.*?)</a>', tr, re.S)
        p = re.search(r"scorecard/(good|bad)\.png", tr)
        if not (m and a and p): continue
        try:
            date = dt.datetime.strptime(f"{m.group(1)[:3]} {m.group(2)} {m.group(3)}", "%b %d %Y").date().isoformat()
        except ValueError:
            continue
        title = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", a.group(2)))).strip()
        rest = tr[a.end():].split("</td>", 1)[0]
        desc = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", rest))).strip()
        rows.append((date, AFL + a.group(1), title, "S" if p.group(1) == "good" else "O", desc))
    return rows, 'rel="next"' in page


def parse_afl_counts(page):
    text = re.sub(r"<[^>]+>", " ", page)
    m = re.search(r"YEAs:\s*(\d+)\s*NAYs:\s*(\d+)", text)
    return (int(m.group(1)), int(m.group(2))) if m else (None, None)


def afl_keyvotes(H, first_year, today):
    """AFL-CIO scorecard key votes from first_year on, cached in data/aflcio_keyvotes.json:
    {"v": {url: [date, 'H'|'S', 'S'|'O', title, yeas, nays, why]}, "done": ["2015-House", ...]}"""
    path = H.DATA / "aflcio_keyvotes.json"
    cache = json.loads(path.read_text()) if path.exists() else {"v": {}, "done": []}
    if any(len(x) < 7 for x in cache["v"].values()):
        cache["done"] = []                                      # re-read the lists once to pick up each vote's explanation
    for y in range(first_year, today.year + 1):
        for ch in ("House", "Senate"):
            tag = f"{y}-{ch}"
            if tag in cache["done"]: continue
            for p in range(12):
                rows, more = parse_afl_list(H.get(AFL_LIST.format(y=y, ch=ch, p=p), tries=3, headers={"Accept": "application/json"}).json())
                for date, url, title, pos, why in rows:
                    if url not in cache["v"]:
                        yea, nay = parse_afl_counts(H.get(url, tries=3).text)
                        cache["v"][url] = [date, ch[0], pos, title, yea, nay, why]
                        time.sleep(0.3)
                    else:
                        cache["v"][url][6:] = [why]
                if not more: break
            if y < today.year - 1: cache["done"].append(tag)     # past years are final; recent ones re-read
    path.write_text(json.dumps(cache, separators=(",", ":"), ensure_ascii=False))
    return cache["v"]


def fix_text(s):
    """Repair UTF-8 text that was read as Latin-1 (e.g. Workers\u00e2\u0080\u0099 -> Workers\u2019)."""
    try:
        return s.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return s


def match_keyvote(kv, ch, date, yea, nay):
    best = None
    for url, (d, c, pos, title, ky, kn, *_) in kv.items():
        if c != ch or d != date or ky is None: continue
        diff = abs(ky - yea) + abs(kn - nay)
        if diff <= 3 and (best is None or diff < best[0]): best = (diff, url, pos, title)
    return best


def update_congress_votes(meta, dry, H, fetch=None, budget_s=900, today=None):
    """Rebuild every Illinois member's education & labor roll-call record from FIRST_CONGRESS to now."""
    fetch = fetch or (lambda url: H.get(url, tries=2).text)
    reps = H.load("congress_reps.json")
    want = {r["bg"] for r in reps if r["bg"]}
    cache_path = H.DATA / "congress_bills.json"
    bills = json.loads(cache_path.read_text()) if cache_path.exists() else {}
    if meta.get("congress_bill_rule") != 2:                    # rule narrowed to the primary committee: recheck
        bills = {k: v for k, v in bills.items() if not v[1] or v[2] in POLICY or LHHS.search(v[0])}
    t0 = time.time(); pending = 0
    events, cc = [], current_congress(today)
    day = today or dt.date.today()
    try:
        kv = afl_keyvotes(H, 1789 + 2 * (FIRST_CONGRESS - 1), day)
    except Exception as e:
        H.log(f"  AFL-CIO scorecard could not be read ({e}); using the last copy")
        kp = H.DATA / "aflcio_keyvotes.json"
        kv = json.loads(kp.read_text())["v"] if kp.exists() else {}
    ap = H.DATA / "aft_positions.json"
    aft = json.loads(ap.read_text()).get("bills", {}) if ap.exists() else {}
    kv_used = set()
    for c in range(FIRST_CONGRESS, cc + 1):
        for ch in ("H", "S"):
            try:
                mem = read_csv(fetch(f"{VOTEVIEW}/members/{ch}{c}_members.csv"))
            except Exception as e:
                if c == cc: H.log(f"  {ch}{c}: no Voteview member file yet ({e})"); continue
                raise
            icpsr = {m["icpsr"]: m["bioguide_id"] for m in mem if m.get("bioguide_id") in want}
            if not icpsr: continue
            rolls = {r["rollnumber"]: r for r in read_csv(fetch(f"{VOTEVIEW}/rollcalls/{ch}{c}_rollcalls.csv"))}
            keep, best = {}, {}
            for num, r in rolls.items():                            # each key vote goes to its single closest roll call
                k = match_keyvote(kv, ch, r["date"][:10], int(float(r.get("yea_count") or 0)), int(float(r.get("nay_count") or 0))) if kv else None
                if k and (k[1] not in best or k[0] < best[k[1]][0]): best[k[1]] = (k[0], num, k)
            kmatch = {num: k for _, num, k in best.values()}
            for num, r in rolls.items():
                k = kmatch.get(num)
                m = BILL.match((r.get("bill_number") or "").replace(".", "").upper())
                if k:
                    kv_used.add(k[1])
                    if not m:                                       # nomination, amendment without a bill number, etc.
                        keep[num] = "kv-" + k[1].rstrip("/").rsplit("/", 1)[-1]
                        bills.setdefault(keep[num], [k[3], True, "AFL-CIO key vote", c])
                        continue
                if not m: continue
                t, n = m.group(1).lower(), m.group(2); key = f"{c}-{t}-{n}"
                if key not in bills:
                    if time.time() - t0 > budget_s: pending += 1; continue
                    try:
                        bills[key] = list(classify_bill(fetch(GOVINFO.format(c=c, t=t, n=n)).encode()))
                    except Exception:
                        bills[key] = ["", False, ""]            # no status file: not an education/labor bill
                    time.sleep(0.15)
                if bills[key][1] or num in kmatch: keep[num] = key
            if not keep: continue
            vtext = fetch(f"{VOTEVIEW}/votes/{ch}{c}_votes.csv")
            by_roll = {}
            for row in csv.DictReader(io.StringIO(vtext)):
                if row["rollnumber"] in keep and row["icpsr"] in icpsr:
                    v = cast(row["cast_code"])
                    if v: by_roll.setdefault(row["rollnumber"], []).append((icpsr[row["icpsr"]], v))
            for num, key in keep.items():
                r = rolls[num]
                if num not in by_roll: continue
                q = (r.get("vote_question") or "").strip(); d = (r.get("vote_desc") or "").strip()
                events.append(dict(key=key, date=r["date"][:10], ch=ch, desc=q + (f": {d}" if d and d.lower() not in q.lower() else ""),
                                   yea=int(float(r.get("yea_count") or 0)), nay=int(float(r.get("nay_count") or 0)),
                                   result=(r.get("vote_result") or "").strip(),
                                   url=vote_url(ch, c, r.get("session") or "1", r.get("clerk_rollnumber") or num, r["date"]),
                                   votes=by_roll[num], kv=kmatch.get(num), c=c))
    events.sort(key=lambda e: (e["date"], e["ch"], e["url"]))
    bidx, B, E, M = {}, [], [], {}
    for i, ev in enumerate(events):
        if ev["key"] not in bidx:
            bidx[ev["key"]] = len(B)
            if ev["key"].startswith("kv-"):
                k = ev["kv"]
                B.append([k[3].split(",")[0][:40], k[3], k[1], str(ev["c"]), "AFL-CIO key vote"])
            else:
                c, t, n = ev["key"].split("-")
                title, _, policy = bills[ev["key"]][:3]
                B.append([f"{LABEL[t]} {n}", fix_text(title) or (ev["kv"][3] if ev["kv"] else ""), f"https://www.congress.gov/bill/{ordinal(int(c))}-congress/{SLUG[t]}/{n}", c, policy])
                if ev["key"] in aft:
                    a = aft[ev["key"]]
                    B[-1].append([a[0], a[1], a[4] if len(a) > 4 else ""])
        E.append([bidx[ev["key"]], ev["date"], ev["desc"][:160], ev["ch"], "", 0, ev["yea"], ev["nay"], ev["result"], ev["url"],
                  [ev["kv"][2], ev["kv"][1], (kv.get(ev["kv"][1]) + [""] * 7)[6]] if ev["kv"] else 0])
        for bg, v in ev["votes"]:
            M.setdefault(bg, []).append((i, v))
    out = {"b": B, "e": E, "m": {bg: H.encode_votes(p) for bg, p in M.items()}, "from": str(1789 + 2 * (FIRST_CONGRESS - 1))}
    if not dry:
        H.save("congress_votes.json", out); cache_path.write_text(json.dumps(bills, separators=(",", ":")))
    if not pending: meta["congress_bill_rule"] = 2
    meta["congress_votes_through"] = max((e[1] for e in E), default="")
    meta["congress_votes_checked"] = (today or dt.date.today()).isoformat()
    msg = [f"Congress votes: {len(E)} education & labor roll calls on {len(B)} bills for {len(M)} members "
           f"({sum(1 for e in E if e[10])} AFL-CIO key votes; AFT positions on {sum(1 for b in B if len(b) > 5)} bills)"]
    if pending: msg.append(f"Congress votes: {pending} bills still to classify (continues next run)")
    return msg


# ------------------------------------------------------------------ district maps and population shares
def encode_ring(pts):
    """Same encoding the map's other boundary files use (lon/lat x 1e4, zig-zag deltas)."""
    out, px, py = [], 0, 0
    for x, y in pts:
        ix, iy = round(x * 1e4), round(y * 1e4)
        for v in (ix - px, iy - py):
            v = ~(v << 1) if v < 0 else v << 1
            while v >= 32:
                out.append(chr((32 | (v & 31)) + 63)); v >>= 5
            out.append(chr(v + 63))
        px, py = ix, iy
    return "".join(out)

def read_dbf(raw, fields):
    n, hlen, rlen = struct.unpack("<IHH", raw[4:12])
    specs, pos, off = {}, 32, 1
    while raw[pos] != 0x0D:
        name = raw[pos:pos + 11].split(b"\0")[0].decode(); ln = raw[pos + 16]
        specs[name] = (off, ln); off += ln; pos += 32
    sl = [specs[f] for f in fields]
    for i in range(n):
        rec = raw[hlen + i * rlen: hlen + (i + 1) * rlen]
        if rec[:1] == b"*": continue
        yield [rec[o:o + l].decode("latin-1").strip() for o, l in sl]

def pip(xs, ys, rings, np, chunk=128):
    """Even-odd point-in-polygon for many points at once (edges processed in blocks)."""
    inside = np.zeros(len(xs), dtype=bool)
    for r in rings:
        a = np.asarray(r, dtype=float)
        x1, y1 = a[:, 0], a[:, 1]; x2, y2 = np.roll(x1, 1), np.roll(y1, 1)
        ok = y1 != y2; x1, y1, x2, y2 = x1[ok], y1[ok], x2[ok], y2[ok]
        k = (x2 - x1) / (y2 - y1)
        for s in range(0, len(x1), chunk):
            X1, Y1, Y2, K = (v[s:s + chunk, None] for v in (x1, y1, y2, k))
            hit = ((Y1 > ys) != (Y2 > ys)) & (xs < K * (ys - Y1) + X1)
            inside ^= (np.count_nonzero(hit, axis=0) & 1).astype(bool)
    return inside

def assign(xs, ys, polys, np):
    """polys: [(key, rings)] -> array of keys (None where no polygon contains the point)."""
    out = np.full(len(xs), None, dtype=object)
    for key, rings in polys:
        allp = [p for r in rings for p in r]
        bx0 = min(p[0] for p in allp); bx1 = max(p[0] for p in allp)
        by0 = min(p[1] for p in allp); by1 = max(p[1] for p in allp)
        cand = np.nonzero((xs >= bx0) & (xs <= bx1) & (ys >= by0) & (ys <= by1))[0]
        if not len(cand): continue
        hit = cand[pip(xs[cand], ys[cand], rings, np)]
        out[hit] = key
    return out

def tiger_layer(H):
    info = H.get(f"{TIGER}?f=json").json()
    best = max(((int(m.group(1)), l["id"], l["name"]) for l in info["layers"]
                for m in [re.match(r"(\d+)(?:st|nd|rd|th) Congressional Districts$", l["name"])] if m), default=None)
    if not best: raise RuntimeError("no congressional district layer on TIGERweb")
    return best

def tiger_districts(H, layer, offset):
    q = {"where": "STATE='17'", "outFields": "*", "returnGeometry": "true", "outSR": "4326", "f": "json",
         "maxAllowableOffset": str(offset), "geometryPrecision": "5"}
    js = H.get(f"{TIGER}/{layer}/query", params=q, timeout=180).json()
    out = []
    for f in js.get("features", []):
        a = f["attributes"]; fld = next(k for k in a if re.fullmatch(r"CD\d+", k))
        if not str(a[fld]).strip().isdigit(): continue          # "ZZ" = Lake Michigan water area, not a district
        out.append((int(a[fld]), [[(x, y) for x, y in ring] for ring in f["geometry"]["rings"]]))
    if len(out) != 17: raise RuntimeError(f"TIGERweb returned {len(out)} Illinois congressional districts, expected 17")
    return sorted(out)

def place_cps(H, fine, dry, np):
    cps = H.load("cps.json"); arr = np.array
    ks = assign(arr([x[8] for x in cps["s"]]), arr([x[7] for x in cps["s"]]), fine, np)
    for x, k in zip(cps["s"], ks):
        x[9:] = [int(k) if k is not None else None]
    if not dry: H.save("cps.json", cps)
    return [f"{sum(k is not None for k in ks)} CPS schools placed in congressional districts"]

def update_congress_geo(meta, dry, H, force=False):
    """Runs in full only when the Census posts a new congressional map (or the first time);
    otherwise only re-places CPS schools if the yearly CPS refresh replaced the school list."""
    import numpy as np
    num, layer, lname = tiger_layer(H)
    need_geo = force or meta.get("congress_geo_layer") != lname or not (H.DATA / "congress_geo.json").exists()
    need_cps = (H.DATA / "cps.json").exists() and any(len(x) < 10 for x in H.load("cps.json")["s"])
    if not need_geo and not need_cps:
        return []
    fine = tiger_districts(H, layer, 0.0008)                    # detailed outlines for placing blocks and schools
    if not need_geo:
        return place_cps(H, fine, dry, np)
    show = tiger_districts(H, layer, 0.004)                     # simplified outlines for the map
    H.log(f"  {lname}: 17 districts")
    z = zipfile.ZipFile(io.BytesIO(H.get(BLOCKS, timeout=600).content))
    raw = z.read(next(n for n in z.namelist() if n.endswith(".dbf")))
    pts = [(float(lon), float(lat), int(pop)) for pop, lat, lon in read_dbf(raw, ["POP20", "INTPTLAT20", "INTPTLON20"]) if pop and int(pop) > 0]
    xs = np.array([p[0] for p in pts]); ys = np.array([p[1] for p in pts]); pop = np.array([p[2] for p in pts])
    H.log(f"  {len(pts)} populated 2020 Census blocks, {int(pop.sum())} residents")
    cd = assign(xs, ys, fine, np)
    miss = np.array([k is None for k in cd])
    if miss.any():                                              # just outside every simplified outline: nearest one
        verts = [(k, np.array([p for r in rr for p in r])) for k, rr in fine]
        for i in np.nonzero(miss)[0]:
            cd[i] = min(verts, key=lambda kv: float(((kv[1][:, 0] - xs[i]) ** 2 + (kv[1][:, 1] - ys[i]) ** 2).min()))[0]
        H.log(f"  {int(miss.sum())} blocks just outside the outlines placed in the nearest district")
    schools = H.load("schools.json")
    out, diffs = {}, []
    for sch in schools:
        sid, stored = sch[0], sch[5]
        inside = assign(xs, ys, [(sid, [H.decode_ring(r) for r in sch[7]])], np) == sid
        if not inside.any(): continue
        tally = {}
        for k, p in zip(cd[inside], pop[inside]): tally[int(k)] = tally.get(int(k), 0) + int(p)
        out[sid] = sorted(([k, v] for k, v in tally.items()), key=lambda kv: -kv[1])
        diffs.append(abs(sum(tally.values()) - stored) / max(1, stored))
    diffs.sort()
    H.log(f"  school districts matched: {len(out)}/{len(schools)}; residents found vs. stored: median difference "
          f"{diffs[len(diffs)//2]:.1%}, 90th percentile {diffs[int(len(diffs)*.9)]:.1%}")
    if len(out) < 0.95 * len(schools):
        raise RuntimeError(f"only {len(out)} of {len(schools)} school districts matched to congressional districts; not saving")
    notes = place_cps(H, fine, dry, np) if (H.DATA / "cps.json").exists() else []
    if not dry:
        H.save("congress_geo.json", [[k, [encode_ring(r) for r in rings]] for k, rings in show])
        H.save("sd_congress.json", out)
    meta["congress_geo_layer"] = lname
    return [f"Congressional districts built from TIGERweb '{lname}' ({len(out)} school districts)"] + notes
