#!/usr/bin/env python3
"""Refresh the data behind the Illinois school district legislator map.

Run nightly by .github/workflows/update.yml. Three independent jobs; if one
fails, the others still run and the site keeps the last good data:

  1. roster   - members, offices, phones and emails from ilga.gov
  2. votes    - new floor and committee roll calls on education, labor and
                pension bills, from the Open States API (needs OPENSTATES_API_KEY)
  3. funding  - a new ISBE Evidence-Based Funding Full Calculation, when ISBE posts one
  4. staff    - pupil-to-staff ratios from a new ISBE Report Card Public Data Set, when ISBE posts one
  5. cps      - each Chicago Public School's House and Senate district, when the city posts a new year's school list
  6. congress        - Illinois's members of Congress: names, offices, phones, contact forms, photos (scripts/congress.py)
  7. congress_geo    - congressional district maps and school-district shares (only when the Census posts a new map)
  8. congress_votes  - members of Congress's floor votes on education & labor bills, from Voteview, with AFL-CIO
                      key votes and AFT positions (data/aft_positions.json)
  9. slips           - IFT and Illinois AFL-CIO witness slips (support / oppose) on the state bills (scripts/positions.py)
 10. watch           - where each bill in data/watch.json stands on ilga.gov, and its Public Act number once it is law
                      (scripts/watch.py)

Usage:  python scripts/update.py [--only roster,votes,funding,staff,cps,congress,congress_geo,congress_votes,slips,watch] [--dry-run]
"""
import argparse, datetime as dt, io, json, os, re, sys, time, traceback, unicodedata
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
ILGA = "https://www.ilga.gov"
ISBE_PAGE = "https://www.isbe.net/Pages/ebfdistribution.aspx"
ISBE_RC_PAGE = "https://www.isbe.net/pages/illinois-state-report-card-data.aspx"
OS_API = "https://v3.openstates.org"
UA = {"User-Agent": "IL-school-district-legislator-map/1.0 (nightly data refresh; GitHub Pages)"}

# Bills sent to any of these committees count as education / labor / pension bills.
COMMITTEES = re.compile(
    r"^(Education|Higher Education|Labor & Commerce|Labor and Commerce|Labor|"
    r"Elementary (&|and) Secondary Education.*|Appropriations-Higher Education|"
    r"Personnel (and|&) Pensions|Pensions( and Investments| & Investments)?|"
    r"Appropriations-Elementary & Secondary Education|Approp-Elementary (&|and) Secondary Education|"
    r"Appropriations- ?Education|Education Policy|Child Care Accessibility & Early Childhood Education|"
    r"Early Childhood Education|Appropriations-Pensions & Personnel|Senate Special Committee on Pensions|"
    r"Community College Access & Affordability|Public Policy & Accountability for Education)$")
REFERRAL = re.compile(r"^(?:Re-)?(?:Assigned|Referred|assigned|referred) to (.+?)$")
CODE = {"yes": "Y", "no": "N", "other": "P", "abstain": "P", "not voting": "V", "excused": "E", "absent": "A"}
B36 = "0123456789abcdefghijklmnopqrstuvwxyz"
MONTHS = {m: i + 1 for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july",
                                          "august", "september", "october", "november", "december"])}

# ---------------------------------------------------------------- utilities
def log(*a):
    print(*a, flush=True)

def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))

def save(name, obj, pretty=False):
    txt = json.dumps(obj, ensure_ascii=False, indent=1 if pretty else None,
                     separators=None if pretty else (",", ":"))
    (DATA / name).write_text(txt, encoding="utf-8")

_BUNDLES = {}

def _signed_by(cert, issuer):
    try:
        cert.verify_directly_issued_by(issuer)
        return True
    except Exception:
        return False

def ca_bundle_for(host, port=443):
    """Some sites (ilga.gov) don't send their intermediate certificate. Browsers fetch it from the
    address listed in the site's certificate (AIA); Python doesn't, so we do the same here and still
    verify the full chain against the standard trusted roots."""
    if host in _BUNDLES:
        return _BUNDLES[host]
    import ssl, tempfile, certifi
    from cryptography import x509
    from cryptography.x509.oid import AuthorityInformationAccessOID, ExtensionOID
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.serialization import Encoding, pkcs7
    cert = x509.load_pem_x509_certificate(ssl.get_server_certificate((host, port)).encode())
    extra = []
    for _ in range(4):
        try:
            aia = cert.extensions.get_extension_for_oid(ExtensionOID.AUTHORITY_INFORMATION_ACCESS).value
        except x509.ExtensionNotFound:
            break
        urls = [d.access_location.value for d in aia if d.access_method == AuthorityInformationAccessOID.CA_ISSUERS]
        if not urls:
            break
        raw = requests.get(urls[0], headers=UA, timeout=30).content
        try:
            issuer = x509.load_der_x509_certificate(raw)
        except ValueError:
            try:
                issuer = x509.load_pem_x509_certificate(raw)
            except ValueError:
                issuer = pkcs7.load_der_pkcs7_certificates(raw)[0]
        extra.append(issuer.public_bytes(Encoding.PEM).decode())
        if issuer.issuer == issuer.subject:
            break
        cert = issuer
    # Only use what we fetched if it really chains up to one of the standard trusted roots;
    # otherwise a site could vouch for itself by pointing to a certificate of its own.
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        roots = x509.load_pem_x509_certificates(Path(certifi.where()).read_bytes())
    chain = [x509.load_pem_x509_certificate(p.encode()) for p in extra]
    root_fps = {r.fingerprint(hashes.SHA256()) for r in roots}
    if chain and chain[-1].issuer == chain[-1].subject:      # the site's chain ends in a root: must be a known one
        if chain[-1].fingerprint(hashes.SHA256()) not in root_fps:
            raise RuntimeError(f"{host}: certificate chain ends in an untrusted root")
        chain, extra = chain[:-1], extra[:-1]
    if chain:
        top = chain[-1]
        anchor = next((r for r in roots if r.subject == top.issuer and _signed_by(top, r)), None)
        if anchor is None:
            raise RuntimeError(f"{host}: fetched intermediate certificate does not chain to a trusted root")
        for lower, upper in zip(chain, chain[1:]):
            if not _signed_by(lower, upper):
                raise RuntimeError(f"{host}: fetched certificate chain is broken")
    fd, path = tempfile.mkstemp(suffix=".pem")
    with os.fdopen(fd, "w") as f:
        f.write(Path(certifi.where()).read_text() + "\n" + "".join(extra))
    log(f"  {host}: added {len(extra)} missing intermediate certificate(s) from the site's certificate")
    _BUNDLES[host] = path
    return path

def get(url, tries=4, **kw):
    kw.setdefault("timeout", 60)
    headers = {**UA, **kw.pop("headers", {})}
    from urllib.parse import urlsplit
    u = urlsplit(url); host, port = u.hostname, u.port or 443
    if host in _BUNDLES:
        kw["verify"] = _BUNDLES[host]
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, headers=headers, **kw)
            if r.status_code == 429:
                time.sleep(30 * (i + 1)); continue
            r.raise_for_status()
            return r
        except requests.exceptions.SSLError as e:
            last = e
            if "verify" in kw:
                raise RuntimeError(f"secure connection to {host} failed even with its full certificate chain: {e}")
            kw["verify"] = ca_bundle_for(host, port)
        except requests.RequestException as e:
            last = e
            time.sleep(5 * (i + 1))
    raise RuntimeError(f"GET failed after {tries} tries: {url} ({last})")

def norm(s):
    return unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode().lower().strip()

def name_parts(full):
    """'Emanuel "Chris" Welch' -> ('welch', 'emanuel')"""
    s = re.sub(r'["“”].*?["“”]', "", full).replace(",", " ")
    toks = [t for t in s.split() if t.lower().strip(".") not in ("jr", "ii", "iii", "iv", "sr")]
    return norm(toks[-1]) if toks else "", norm(toks[0]) if toks else ""

def roll_name(vn):
    """Roll-call name 'Davis, Will' / 'Davis' -> ('davis', 'will')"""
    vn = re.sub(r'["“”].*?["“”]', "", vn or "")
    last, first = (vn.split(",", 1) + [""])[:2] if "," in vn else (vn, "")
    last = re.sub(r"\s+(jr\.?|ii|iii|iv)$", "", norm(last)).strip()
    return last, norm(first).strip()

def last_match(member_last, roll_last):
    a, b = member_last.replace("-", " "), roll_last.replace("-", " ")
    return (a == b or b.endswith(" " + a) or a.replace(" ", "") == b.replace(" ", "")
            or (len(a) > 3 and b.startswith(a + " ")) or (len(b) > 3 and a.endswith(" " + b)))

ALIAS = {"william": ["will", "bill"], "christopher": ["chris", "c"], "robert": ["bob"], "lawrence": ["larry"],
         "michael": ["mike"], "emanuel": ["chris"], "jawaharial": ["omar"], "elizabeth": ["lisa"],
         "kambium": ["kam"], "daniel": ["dan"], "bradley": ["brad"], "suzanne": ["suzy"], "margaret": ["meg"],
         "lionel": ["li"], "david": ["dave"], "steven": ["steve"], "joseph": ["joe"], "charles": ["charlie"]}

def first_ok(member_first, roll_first):
    if not roll_first:
        return True
    f = roll_first.split()[0].strip(".")
    opts = {member_first, *ALIAS.get(member_first, [])}
    for k, v in ALIAS.items():
        if member_first in v:
            opts |= {k, *v}
    return any(o.startswith(f) or f.startswith(o) for o in opts if o) or (len(f) <= 2 and f[:1] == member_first[:1])

def same_person(a, b):
    la, fa = name_parts(a); lb, fb = name_parts(b)
    return last_match(la, lb) and (fa[:1] == fb[:1] or first_ok(fa, fb))

def b36(n):
    s = ""
    while True:
        s = B36[n % 36] + s; n //= 36
        if not n: return s

def decode_votes(s):
    out, e = [], 0
    for d, c in re.findall(r"([0-9a-z]+)([A-Z])", s or ""):
        e += int(d, 36); out.append((e, c))
    return out

def encode_votes(pairs):
    out, prev = [], 0
    for e, c in sorted(set(pairs)):
        out.append(b36(e - prev) + c); prev = e
    return "".join(out)

def ilga_id(url):
    m = re.search(r"/(House|Senate)/Members/Details/(\d+)", url or "")
    return (m.group(1), m.group(2)) if m else None

# ------------------------------------------------------------ ilga.gov parse
def parse_member_list(html):
    """-> (general_assembly_number, {district: {id, name, party, url}})"""
    ga = re.search(r"Members\s*-\s*(\d+)\w\w General Assembly", html)
    cut = html.find("Former Members")
    soup = BeautifulSoup(html[:cut] if cut > 0 else html, "html.parser")
    out = {}
    for h2 in soup.select("h2.card-title"):
        a = h2.find("a", href=re.compile(r"/Members/Details/\d+"))
        if not a: continue
        party = re.search(r"\((D|R|I)\)", h2.get_text(" "))
        p = h2.find_next_sibling("p")
        dist = re.search(r"(\d+)\w\w District", p.get_text(" ") if p else "")
        if not dist: continue
        out[int(dist.group(1))] = {"id": a["href"].rstrip("/").split("/")[-1], "name": a.get_text(" ", strip=True),
                                    "party": party.group(1) if party else "", "url": ILGA + a["href"]}
    # Dec 2026 layout: a table, one <tr class="member-card-container"> per member: name link | district | party
    for tr in soup.select("tr.member-card-container"):
        a = tr.find("a", href=re.compile(r"/Members/Details/\d+"))
        tds = tr.find_all("td")
        if not a or len(tds) < 2: continue
        dist = re.search(r"\d+", tds[1].get_text(" ", strip=True))
        if not dist: continue
        party = re.search(r"\b(D|R|I)\b", tds[2].get_text(" ", strip=True)) if len(tds) > 2 else None
        out[int(dist.group(0))] = {"id": a["href"].rstrip("/").split("/")[-1], "name": a.get_text(" ", strip=True),
                                   "party": party.group(1) if party else "", "url": ILGA + a["href"]}
    return (int(ga.group(1)) if ga else None), out

PHONE = re.compile(r"\(\d{3}\)\s*\d{3}-\d{4}")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

def parse_member_detail(html):
    soup = BeautifulSoup(html, "html.parser")
    rows = {}
    for row in soup.select(".card-body .row"):
        lab = row.select_one(".fw-bold")
        val = lab.find_next_sibling("div") if lab else None
        if not lab or not val: continue
        key = lab.get_text(" ", strip=True).rstrip(":")
        parts = re.split(r"<br\s*/?>", str(val), flags=re.I)
        lines = [BeautifulSoup(x, "html.parser").get_text(" ", strip=True) for x in parts]
        lines = [re.sub(r"\s+", " ", l) for l in lines if l.strip()]
        rows.setdefault(key, []).append(lines)
    other = " ".join(sum(rows.get("Other Contact Info", []), []))
    ct = {"s": (rows.get("Springfield Office") or [[]])[0], "d": rows.get("District Office", []),
          "e": sorted(set(EMAIL.findall(other)))}
    img = soup.select_one("img.member-photo")
    if img and img.get("src"):
        ct["ph"] = urljoin(ILGA + "/", img["src"])                 # official ilga.gov portrait
    text = re.sub(r"\s+", " ", (soup.select_one("main") or soup).get_text(" "))
    i = text.find("General Assembly (")
    head = text[i:i + 400] if i >= 0 else ""
    head = head[head.find(")") + 1:] if ")" in head else head      # drop "General Assembly (2025-2026)"
    head = head[:head.find("District")] if "District" in head else head
    return ct, parse_tenure(head)

def parse_tenure(head):
    """'Senator 2013 - 2019 (House); 2019 - Present (Senate)' -> [[ch,'YYYY-MM',end|None],...] (chamber '' = current)"""
    out = []
    pat = re.compile(r"(?:([A-Za-z]+),?\s+)?(\d{4})\s*[-–]\s*(Present|current|(?:([A-Za-z]+),?\s+)?(\d{4}))?\s*(\((House|Senate)\))?", re.I)
    for m in pat.finditer(head):
        mon1 = MONTHS.get((m.group(1) or "").lower(), 1)
        start = f"{m.group(2)}-{mon1:02d}"
        if m.group(3) and m.group(5):
            mon2 = MONTHS.get((m.group(4) or "").lower(), 1)
            end = f"{m.group(5)}-{mon2:02d}"
        else:
            end = None
        out.append(["H" if m.group(7) == "House" else "S" if m.group(7) == "Senate" else "", start, end])
    return out

# ----------------------------------------------------------------- 1. roster
def update_roster(meta, dry):
    changes = []
    tenure = load("tenure.json")
    votes = load("votes.json")
    for ch, fname, path in (("H", "house_reps.json", "/House/Members"), ("S", "senate_reps.json", "/Senate/Members")):
        reps = load(fname)
        ga, members = parse_member_list(get(ILGA + path).text)
        if not members or len(members) < (100 if ch == "H" else 50):
            raise RuntimeError(f"ilga.gov {path}: only {len(members)} members parsed; page layout may have changed")
        meta["roster_ga"] = ga
        transitioned = (ga is not None and ga >= meta.get("elected_ga", 105)
                        and dt.date.today().isoformat() >= meta.get("swearing_in", "2027-01-13"))
        for r in reps:
            n, key = r[0], ch + str(r[0])
            m = members.get(n)
            if not m:
                if transitioned and r[3] != "vacant":
                    changes.append(f"{key}: seat not listed on ilga.gov (vacancy?) - kept {r[1]}")
                continue
            if same_person(r[1], m["name"]):
                if transitioned or ilga_id(r[4]):
                    r[1], r[2], r[4], r[5] = m["name"], m["party"] or r[2], m["url"], 1
                continue
            # A different person holds the seat on ilga.gov.
            # Before the new General Assembly is seated, ilga.gov still lists outgoing members,
            # so only senators in mid-term ('hold') can change then.
            if not transitioned and r[3] != "hold":
                continue
            changes.append(f"{key}: {r[1]} -> {m['name']} ({m['party']})")
            r[:] = [n, m["name"], m["party"], "cur", m["url"], 1, None]
            votes["m"][key] = ""               # the new member's own record starts empty
            tenure[key] = [[ch, dt.date.today().strftime("%Y-%m"), None]]
        # contacts + tenure for everyone with an ilga.gov page
        for r in reps:
            idt = ilga_id(r[4])
            if not idt: continue
            try:
                ct, ten = parse_member_detail(get(r[4]).text)
            except Exception as e:
                log(f"  contact page failed for {r[1]}: {e}"); continue
            keep_w = (r[6] or {}).get("w") if isinstance(r[6], dict) else None
            if keep_w: ct["w"] = keep_w
            if ct["s"] or ct["d"] or ct["e"]:
                r[6] = ct
            cur = [[t[0] or ch, t[1], t[2]] for t in ten]
            if cur:
                key = ch + str(r[0])
                old = tenure.get(key, [])
                # keep earlier service we already know about; add/refresh what ilga.gov lists
                merged = {(t[0], t[1]): t for t in old}
                for t in cur: merged[(t[0], t[1])] = t
                tenure[key] = sorted(merged.values(), key=lambda t: t[1])
            time.sleep(0.4)
        if not dry: save(fname, reps)
    if not dry:
        save("tenure.json", tenure); save("votes.json", votes)
    return changes

# ------------------------------------------------------------------ 2. votes
def os_get(path, key, **params):
    r = get(OS_API + path, params=params, headers={"X-API-KEY": key})
    time.sleep(2.2)          # free tier: about 30 requests a minute
    return r.json()

def sw_bound(ym, start):
    """Service windows are months; a new General Assembly is seated the second Wednesday of January."""
    y, m = int(ym[:4]), int(ym[5:7])
    if m == 1 and y % 2 == 1:
        d = dt.date(y, 1, 1); wed = [d + dt.timedelta(days=i) for i in range(14) if (d + dt.timedelta(days=i)).weekday() == 2][1]
        return (wed if start else wed - dt.timedelta(days=1)).isoformat()
    if start: return f"{ym}-01"
    nxt = dt.date(y + (m == 12), 1 if m == 12 else m + 1, 1)
    return (nxt - dt.timedelta(days=1)).isoformat()

def in_office(windows, ch, date):
    return any(w[0] == ch and date >= sw_bound(w[1], True) and (w[2] is None or date <= sw_bound(w[2], False))
               for w in windows)

def update_votes(meta, dry, api_key):
    if not api_key:
        raise RuntimeError("OPENSTATES_API_KEY is not set (add it under Settings > Secrets and variables > Actions)")
    V = load("votes.json"); tenure = load("tenure.json")
    reps = {"H": load("house_reps.json"), "S": load("senate_reps.json")}
    bill_idx = {f"{b[3]}|{b[0]}": i for i, b in enumerate(V["b"])}
    seen = {e[9] for e in V["e"] if e[9]} | {f"{e[0]}|{e[1]}|{e[2]}|{e[3]}" for e in V["e"]}
    since = (dt.date.fromisoformat(meta.get("votes_checked", "2026-11-01")) - dt.timedelta(days=4)).isoformat()
    jur = os_get("/jurisdictions/il", api_key, include="legislative_sessions")
    sessions = sorted(jur.get("legislative_sessions", []), key=lambda s: s.get("start_date") or "")
    today = dt.date.today().isoformat()
    active = [s["identifier"] for s in sessions
              if (s.get("start_date") or "") <= today and ((s.get("end_date") or "9999") >= since)][-2:]
    log(f"  sessions checked: {active}, bills updated since {since}")
    # who could cast each vote: current members, matched by name within their dated service
    people = []
    for ch in "HS":
        for r in reps[ch]:
            last, first = name_parts(r[1]); key = ch + str(r[0])
            people.append((key, last, first, tenure.get(key, [])))
    new_votes = {}; added = 0; newest = meta.get("votes_through", "")
    for sess in active:
        page, maxp = 1, 1
        while page <= maxp:
            js = os_get("/bills", api_key, jurisdiction="il", session=sess, updated_since=since,
                        include=["votes", "actions", "sources"], per_page=20, page=page, sort="updated_asc")
            maxp = (js.get("pagination") or {}).get("max_page", 1); page += 1
            for b in js.get("results", []):
                refs = []
                for a in b.get("actions") or []:
                    m = REFERRAL.match((a.get("description") or "").strip())
                    if m:
                        c = re.sub(r"\s*Committee$", "", m.group(1).strip()).rstrip(";")
                        if COMMITTEES.match(c): refs.append(((a.get("date") or "")[:10], c))
                bkey = f"{sess}|{b['identifier']}"
                if not refs and bkey not in bill_idx: continue
                if bkey not in bill_idx:
                    url = next((s["url"] for s in b.get("sources") or [] if "ilga.gov" in s.get("url", "")), "")
                    q = re.search(r"DocNum=(\d+).*?GAID=(\d+).*?DocTypeID=(\w+)", url)
                    ga = re.match(r"(\d+)", sess).group(1)
                    num = re.sub(r"\D", "", b["identifier"]); typ = re.sub(r"[^A-Z]", "", b["identifier"])
                    link = (f"DocNum={q.group(1)}&GAID={q.group(2)}&DocTypeID={q.group(3)}&GA={ga}" if q else
                            f"DocNum={num}&DocTypeID={typ}&GA={ga}")
                    V["b"].append([b["identifier"], (b.get("title") or "")[:120], link, sess, "; ".join(sorted({c for _, c in refs}))])
                    bill_idx[bkey] = len(V["b"]) - 1
                bi = bill_idx[bkey]
                for v in b.get("votes") or []:
                    src = next((s["url"] for s in v.get("sources") or []), "")
                    pdf = re.sub(r"^https?://(beta\.|www\.)?ilga\.gov/", "", src)
                    org = (v.get("organization") or {}).get("classification", "")
                    ch = "H" if org == "lower" or "/house/" in src.lower() else "S" if org == "upper" or "/senate/" in src.lower() else ""
                    date = (v.get("start_date") or "")[:10]
                    motion = v.get("motion_text") or ""
                    dk = f"{bi}|{date}|{motion}|{ch}"
                    if not ch or not date or (pdf and pdf in seen) or dk in seen: continue
                    comm = ""
                    if "committeevotes" in pdf.lower():
                        prior = [c for d0, c in refs if d0 <= date]
                        comm = prior[-1] if prior else (refs[-1][1] if refs else "")
                    cnt = {c["option"]: int(c["value"] or 0) for c in v.get("counts") or []}
                    V["e"].append([bi, date, motion, ch, comm, 1 if v.get("result") == "pass" else 0,
                                   cnt.get("yes", 0), cnt.get("no", 0),
                                   sum(x for k, x in cnt.items() if k not in ("yes", "no")), pdf])
                    ei = len(V["e"]) - 1; seen.add(pdf); seen.add(dk); added += 1
                    newest = max(newest, date)
                    for pv in v.get("votes") or []:
                        rl, rf = roll_name(pv.get("voter_name"))
                        hits = [k for k, ml, mf, w in people if k[0] == ch and last_match(ml, rl)
                                and first_ok(mf, rf) and in_office(w, ch, date)]
                        if len(hits) == 1:
                            new_votes.setdefault(hits[0], []).append((ei, CODE.get(pv.get("option"), "P")))
    for key, pairs in new_votes.items():
        V["m"][key] = encode_votes(decode_votes(V["m"].get(key, "")) + pairs)
    meta["votes_checked"] = today
    if newest: meta["votes_through"] = newest
    if not dry and added: save("votes.json", V)
    return [f"{added} new roll calls"] if added else []

# ---------------------------------------------------------------- 3. funding
def update_funding(meta, dry, xlsx_bytes=None, fy=None):
    if xlsx_bytes is None:
        html = get(ISBE_PAGE).text
        found = sorted({int(x) for x in re.findall(r"/Documents/FY(\d\d)-EBF-Full-Calc\.xlsx", html)})
        if not found: raise RuntimeError("no 'FYxx-EBF-Full-Calc.xlsx' link found on ISBE's EBF page")
        fy = 2000 + found[-1]
        if fy <= meta.get("ebf_fy", 0): return []
        xlsx_bytes = get(f"https://www.isbe.net/Documents/FY{found[-1]}-EBF-Full-Calc.xlsx").content
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes), read_only=True, data_only=True)
    ws = wb["Base Calc"]
    rows = ws.iter_rows(values_only=True)
    hdr = None
    for r in rows:
        if r and any(isinstance(c, str) and c.strip() == "Adequacy Funding Gap" for c in r):
            hdr = [str(c).strip() if c else "" for c in r]; break
    if not hdr: raise RuntimeError("EBF workbook: header row with 'Adequacy Funding Gap' not found")
    def col(pat):
        for i, h in enumerate(hdr):
            if re.fullmatch(pat, h): return i
        raise RuntimeError(f"EBF workbook: column /{pat}/ not found")
    C = dict(org=col(r"Organization Type"), ase=col(r"Total ASE"), tgt=col(r"Final Adequacy Target.*"),
             res=col(r"Final Resources"), pct=col(r"Final Percent of Adequacy"), gap=col(r"Adequacy Funding Gap"),
             tier=col(r"Tier Assignment"), new=col(r"Calculated New FY ?\d+ Funding.*"),
             net=col(r"Total NET FY ?\d+ State Contribution"))
    xw = load("crosswalk.json"); old = load("ebf.json")
    f = lambda v: float(v) if v not in (None, "") else 0.0
    d, missing = {}, []
    for r in rows:
        if not r or not r[0] or r[C["org"]] not in ("Unit", "Elementary", "High School"): continue
        rc = str(r[0]).strip().upper()
        g = xw.get(rc)
        if not g: missing.append(f"{rc} {r[1]}"); continue
        d[g] = [rc, str(r[1]).strip(), str(r[2] or "").strip().title(), round(f(r[C["ase"]]), 2), round(f(r[C["tgt"]])),
                round(f(r[C["res"]])), round(f(r[C["pct"]]), 4), round(f(r[C["gap"]])), int(f(r[C["tier"]])),
                round(f(r[C["new"]])), round(f(r[C["net"]]))]
    if len(d) < 800: raise RuntimeError(f"EBF workbook: only {len(d)} districts matched; not replacing FY{meta.get('ebf_fy')} data")
    tax, tax_note = {}, None
    try:  # operating tax rate and property wealth per student, for the "taxes more, gets less" comparison
        ws2 = wb["ADJUSTED OTR"]; rows2 = ws2.iter_rows(values_only=True); h2 = None
        for r in rows2:
            if r and r[0] and str(r[0]).strip() == "District ID": h2 = [str(c).strip() if c else "" for c in r]; break
        ci = next(i for i, h in enumerate(h2) if re.fullmatch(r"TY \d{4} OTR", h))
        ce = next(i for i, h in enumerate(h2) if re.fullmatch(r"\d{4} Real EAV", h))
        ty = int(re.search(r"\d{4}", h2[ci]).group())
        for r in rows2:
            if not r or not r[0]: continue
            g = xw.get(str(r[0]).strip().upper())
            if not g or not r[ci]: continue
            ase = d.get(g, [0, 0, 0, 0])[3]
            tax[g] = [round(f(r[ci]), 4), round(f(r[ce]) / ase) if ase else None]
        if len(tax) < 800: raise RuntimeError(f"only {len(tax)} districts")
    except Exception as e:
        tax_note = f"EBF tax rates not updated: {e}"; tax = {}
    if not dry:
        save("ebf.json", {"d": d, "p": old.get("p", {})})
        if tax:
            save("tax.json", {"src": f'ISBE FY {fy} EBF Full Calculation, "Adjusted OTR" sheet: tax year {ty} operating tax rate and {ty} real EAV (Illinois Department of Revenue)',
                              "ty": ty, "fy": fy, "cols": ["otr_per_100", "eav_per_student"], "d": tax})
    meta["ebf_fy"] = fy
    out = [f"EBF updated to FY {fy} ({len(d)} districts)"]
    if missing: out.append(f"EBF: {len(missing)} districts not on the map (new or consolidated): " + "; ".join(missing[:8]))
    if tax_note: out.append(tax_note)
    return out

# ------------------------------------------------------------------ 4. staff
# Columns of the Report Card Public Data Set's "General" sheet, in the order kept in staff.json.
STAFF_COLS = ["Pupil Teacher Ratio - Elementary", "Pupil Teacher Ratio - High School", "Pupil Admin Ratio",
              "Pupil School Counselor Ratio", "Pupil School Nurse Ratio", "Pupil School Psychologist Ratio",
              "Pupil School Social Worker Ratio", "Total Teacher FTE", "School Counselor FTE", "School Nurse FTE",
              "School Psychologist FTE", "School Social Worker FTE", "# Student Enrollment"]

def rc_links(html):
    """Report Card Public Data Set links on ISBE's data library page -> {year: url}."""
    out = {}
    for m in re.finditer(r'/Documents/((\d{2,4})-(?:RC|Report-Card)-Pub(?:lic)?-Data-Set\.xlsx)', html, re.I):
        y = int(m.group(2)); y = y + 2000 if y < 100 else y
        out[y] = "https://www.isbe.net/Documents/" + m.group(1)
    return out

def read_rc_general(xlsx_bytes):
    """Stream the 'General' sheet (it is huge) and return district-level rows as dicts of the columns we need."""
    import zipfile, xml.etree.ElementTree as ET
    z = zipfile.ZipFile(io.BytesIO(xlsx_bytes))
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rid = next((s.get(R) for s in wb.iter("{%s}sheet" % ns["m"]) if s.get("name") == "General"), None)
    if not rid: raise RuntimeError("Report Card workbook: no 'General' sheet")
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    target = next(r.get("Target") for r in rels if r.get("Id") == rid)
    path = "xl/" + target.lstrip("/").replace("xl/", "", 1)
    ss = []
    if "xl/sharedStrings.xml" in z.namelist():
        for _, el in ET.iterparse(z.open("xl/sharedStrings.xml")):
            if el.tag.endswith("}si"):
                ss.append("".join(t.text or "" for t in el.iter("{%s}t" % ns["m"]))); el.clear()
    col_of = lambda ref: re.match(r"[A-Z]+", ref).group(0)
    hdr, want, rows = None, None, []
    for _, el in ET.iterparse(z.open(path)):
        if not el.tag.endswith("}row"): continue
        vals = {}
        for c in el.findall("m:c", ns):
            t, v = c.get("t"), c.find("m:v", ns)
            if t == "s" and v is not None: x = ss[int(v.text)]
            elif t == "inlineStr": x = "".join(q.text or "" for q in c.iter("{%s}t" % ns["m"]))
            else: x = v.text if v is not None else None
            vals[col_of(c.get("r"))] = x
        el.clear()
        if hdr is None:
            hdr = {(h or "").strip(): k for k, h in vals.items()}
            need = ["RCDTS", "Level", "District"] + STAFF_COLS
            miss = [h for h in need if h not in hdr]
            if miss: raise RuntimeError(f"Report Card workbook: columns not found: {miss}")
            want = {h: hdr[h] for h in need}
            # student demographics: every "% Student Enrollment - ..." column (race/ethnicity, low income, EL, IEP, homeless)
            demo = {h: k for h, k in hdr.items() if re.match(r"%\s*Student Enrollment\s*-\s*\S", h)}
            DEMO_COLS[:] = list(demo)
            continue
        if vals.get(want["Level"]) != "District": continue
        row = {h: vals.get(k) for h, k in want.items()}
        row["__demo"] = [vals.get(demo[h]) for h in DEMO_COLS]
        rows.append(row)
    return rows

DEMO_COLS = []   # filled in by read_rc_general from the workbook's own headers

def update_staff(meta, dry, xlsx_bytes=None, year=None):
    if xlsx_bytes is None:
        links = rc_links(get(ISBE_RC_PAGE).text)
        if not links: raise RuntimeError("no Report Card Public Data Set link found on ISBE's Report Card Data Library page")
        year = max(links)
        if year <= meta.get("staff_year", 0) and meta.get("demo_year") == meta.get("staff_year"): return []
        xlsx_bytes = get(links[year]).content
    xw = load("crosswalk.json")
    def num(v):
        """ISBE suppresses small counts (e.g. '*n<10'); anything that is not a number is kept as unknown."""
        try: return round(float(str(v).replace(",", "")), 2)
        except (TypeError, ValueError): return None
    d, dm, missing = {}, {}, []
    for r in read_rc_general(xlsx_bytes):
        rc = re.sub(r"[^0-9A-Z]", "", (r["RCDTS"] or "").upper())[:13]      # district codes can hold letters, e.g. 200U
        g = xw.get(rc)
        if not g: missing.append(f"{rc} {r['District']}"); continue
        d[g] = [num(r[c]) for c in STAFF_COLS]
        if DEMO_COLS: dm[g] = [num(v) for v in r["__demo"]]
    if len(d) < 800: raise RuntimeError(f"Report Card workbook: only {len(d)} districts matched; not replacing {meta.get('staff_year')} data")
    if not dry:
        save("staff.json", {"y": year, "c": STAFF_COLS, "d": d})
        if dm:
            save("demo.json", {"y": year, "c": [re.sub(r"^%\s*Student Enrollment\s*-\s*", "", c) for c in DEMO_COLS], "d": dm})
    meta["staff_year"] = year
    if dm: meta["demo_year"] = year
    out = [f"Staffing ratios updated to the {year} Report Card ({len(d)} districts)"]
    out.append(f"Student demographics: {len(DEMO_COLS)} columns" if dm else "Student demographics: no '% Student Enrollment' columns found")
    if missing: out.append(f"Report Card: {len(missing)} districts not on the map: " + "; ".join(missing[:8]))
    return out

# ------------------------------------------------------------------ 5. cps
# Chicago Public Schools: each school's House district (and so its Senate district), from the City of Chicago's
# yearly "School Locations" file plus CPS's "School Profile Information" file for full names, grades and websites.
SOCRATA_CATALOG = "https://api.us.socrata.com/api/catalog/v1"
CHI_DATA = "https://data.cityofchicago.org"

def latest_chi_dataset(title):
    """Newest '<title> SYxxyy' dataset on the City of Chicago data portal -> ('SYxxyy', id) or (None, None)."""
    r = get(SOCRATA_CATALOG, params={"domains": "data.cityofchicago.org", "q": title, "limit": 100}).json()
    best = (None, None)
    for x in r.get("results", []):
        m = re.fullmatch(re.escape(title) + r" (SY(\d{2})(\d{2}))", x["resource"]["name"].strip())
        if m and int(m.group(3)) == (int(m.group(2)) + 1) % 100 and (best[0] is None or m.group(1)[2:] > best[0][2:]):
            best = (m.group(1), x["resource"]["id"])
    return best

def decode_ring(s):
    pts, i, x, y = [], 0, 0, 0
    while i < len(s):
        for k in (0, 1):
            r = sh = 0
            while True:
                b = ord(s[i]) - 63; i += 1; r |= (b & 31) << sh; sh += 5
                if b < 32: break
            v = ~(r >> 1) if r & 1 else r >> 1
            if k == 0: x += v
            else: y += v
        pts.append((x / 1e4, y / 1e4))
    return pts

def in_rings(px, py, rings):
    inside = False
    for ring in rings:
        n = len(ring)
        for i in range(n):
            x1, y1 = ring[i]; x2, y2 = ring[i - 1]
            if (y1 > py) != (y2 > py) and px < (x2 - x1) * (py - y1) / (y2 - y1) + x1:
                inside = not inside
    return inside

def house_district_at(lon, lat, polys):
    for n, rings in polys:
        if in_rings(lon, lat, rings): return n, True
    # just outside every shape (map outlines are simplified, e.g. along the lakefront): nearest district
    best = min(((min((x - lon) ** 2 + (y - lat) ** 2 for ring in rings for x, y in ring), n) for n, rings in polys))
    return best[1], False

def update_cps(meta, dry, loc_rows=None, prof_rows=None, sy=None, psy=None):
    if loc_rows is None:
        sy, lid = latest_chi_dataset("Chicago Public Schools - School Locations")
        psy, pid = latest_chi_dataset("Chicago Public Schools - School Profile Information")
        if not lid: raise RuntimeError("no 'Chicago Public Schools - School Locations SYxxyy' dataset found on data.cityofchicago.org")
        if f"{sy}/{psy}" == meta.get("cps_sy"): return []
        loc_rows = get(f"{CHI_DATA}/resource/{lid}.json", params={"$limit": 5000}).json()
        prof_rows = get(f"{CHI_DATA}/resource/{pid}.json", params={"$limit": 5000}).json() if pid else []
    prof = {str(p.get("school_id")): p for p in (prof_rows or [])}
    polys = [(n, [decode_ring(s) for s in rings]) for n, rings in load("house_geo.json")]
    out, near = [], 0
    for r in loc_rows:
        try: lat, lon = float(r["lat"]), float(r["long"])
        except (KeyError, TypeError, ValueError): continue
        sid = str(r.get("school_id", "")); p = prof.get(sid, {})
        h, exact = house_district_at(lon, lat, polys); near += not exact
        web = p.get("website"); web = web.get("url") if isinstance(web, dict) else (web or "")
        name = (p.get("long_name") or (r.get("short_name") or "").title()).strip()
        out.append([sid, name, p.get("grades_offered") or r.get("grade_cat") or "", p.get("network") or "",
                    h, web or "", (r.get("address") or p.get("address") or "").title(), round(lat, 5), round(lon, 5)])
    if len(out) < 400: raise RuntimeError(f"CPS school locations: only {len(out)} schools read; not replacing {meta.get('cps_sy')} data")
    out.sort(key=lambda s: s[1].lower())
    if not dry:
        save("cps.json", {"y": sy, "py": psy, "s": out})
    meta["cps_sy"] = f"{sy}/{psy}"
    return [f"CPS schools updated to {sy} locations ({len(out)} schools; {near} just outside the simplified map outlines, placed in the nearest district)"]

# -------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="roster,votes,funding,staff,cps,congress,congress_geo,congress_votes,slips,watch")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    import congress, positions, watch
    meta = load("meta.json")
    meta["errors"] = []; changes = []
    jobs = {"roster": lambda: update_roster(meta, a.dry_run),
            "votes": lambda: update_votes(meta, a.dry_run, os.environ.get("OPENSTATES_API_KEY", "").strip()),
            "funding": lambda: update_funding(meta, a.dry_run),
            "staff": lambda: update_staff(meta, a.dry_run),
            "cps": lambda: update_cps(meta, a.dry_run),
            "congress": lambda: congress.update_congress(meta, a.dry_run, sys.modules[__name__]),
            "congress_geo": lambda: congress.update_congress_geo(meta, a.dry_run, sys.modules[__name__]),
            "congress_votes": lambda: congress.update_congress_votes(meta, a.dry_run, sys.modules[__name__]),
            "slips": lambda: positions.update_slips(meta, a.dry_run, sys.modules[__name__]),
            "watch": lambda: watch.update_watch(meta, a.dry_run, sys.modules[__name__])}
    for name in a.only.split(","):
        log(f"== {name}")
        try:
            c = jobs[name]() or []
            changes += c
            for x in c: log("  " + x)
        except Exception as e:
            traceback.print_exc()
            meta["errors"].append(f"{name}: {e}")
    meta["updated"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if changes:
        meta["changes"] = ([f"{meta['updated'][:10]} {c}" for c in changes] + meta.get("changes", []))[:40]
    if not a.dry_run: save("meta.json", meta, pretty=True)
    if meta["errors"]:
        log("\nPROBLEMS:\n  " + "\n  ".join(meta["errors"]))

if __name__ == "__main__":
    main()
