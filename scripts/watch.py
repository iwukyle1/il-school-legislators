"""Bills we're watching: the current status of each Illinois bill listed in data/watch.json.

data/watch.json is edited by hand. Each key is "GA-TYPE-NUMBER" (104 = the 104th General Assembly, 2025-26),
for example "104-HB-5491"; the value is a short note shown on the site (or "").
Every night this reads each bill's status page from ilga.gov and writes data/watch_status.json:
the short title, sponsors, latest action, where the bill stands (with the constitutional deadline for the
next step, when there is one), the key steps so far, and the Public Act number once it becomes law.

Called from update.py (job "watch"). H is the update module.
"""
import datetime as dt, html, re

FTP = "https://www.ilga.gov/ftp/legislation/{ga}/BillStatus/HTML/{ga}00{t}{n:04d}.html"
PAGE = "https://www.ilga.gov/Legislation/BillStatus?DocNum={n}&GAID={gaid}&DocTypeID={t}"
PA_PAGE = "https://www.ilga.gov/Legislation/PublicActs/View/{pa}"


def text(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def iso(d):
    m, day, y = d.split("/")
    return f"{y}-{int(m):02d}-{int(day):02d}"


def plus(d, days):
    return (dt.date.fromisoformat(d) + dt.timedelta(days=days)).isoformat()


def nice(d):
    x = dt.date.fromisoformat(d)
    return f"{x.strftime('%B')} {x.day}, {x.year}"


def parse_status(page):
    """-> dict with title, house, senate (sponsor text), actions [[date, chamber, action]], pa.
    Handles both ilga.gov page layouts: the current one (h5 headings) and the older one still used for
    bills that have not moved recently (span.heading2 headings, "Short Description:")."""
    m = (re.search(r'<div id="content">.*?<h5[^>]*>(.*?)</h5>', page, re.S)
         or re.search(r"Short Description:</span>(.*?)</span>", page, re.S))
    title = text(m.group(1)) if m else ""
    def sponsors(label):
        m = re.search(label + r"</(?:h5|span)>(.*?)(?:<h5|<span class=\"heading2\"|</div>)", page, re.S)
        return text(m.group(1)).strip("()") if m else ""
    heads = list(re.finditer(r">\s*Actions\s*</(?:h5|span)>", page))
    tail = page[heads[-1].end():] if heads else ""
    acts = []
    for row in re.split(r"</tr>", tail, flags=re.I):          # older pages leave out the opening <tr>
        cells = [text(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S | re.I)]
        if len(cells) >= 3 and re.match(r"\d{1,2}/\d{1,2}/\d{4}$", cells[0]):
            acts.append([iso(cells[0]), cells[1], cells[2]])
    pa = None
    for a in acts:
        m = re.match(r"Public Act[ .]*(\d{2,3}-\d{4})", a[2])
        if m: pa = m.group(1)
    return {"title": title, "house": sponsors("House Sponsors"), "senate": sponsors("Senate Sponsors"),
            "actions": acts, "pa": pa}


KEY = re.compile(r"Third Reading.*Passed|Passed Both Houses|Concurs|Sent to the Governor|Governor Approved|"
                 r"Veto|Override|Effective Date|Public Act|Session Sine Die|Tabled|Bill Dead|"
                 r"Filed with the (Clerk|Secretary)", re.I)


def stage(acts, pa):
    """-> (where the bill stands, deadline text or '')."""
    low = [[d, c, a.lower()] for d, c, a in acts]
    def last(pat):
        hits = [x for x in low if re.search(pat, x[2])]
        return hits[-1] if hits else None
    if pa:
        eff = last(r"^effective date")
        e = next(a for d, c, a in acts if a.lower().startswith("effective date")) if eff else ""
        e = re.sub(r"(?i)^effective date\s*", "", e)
        return f"Law: Public Act {pa}" + (f", effective {e}" if e else ""), ""
    if last(r"veto stands|bill dead|session sine die"):
        return "Did not become law", ""
    if last(r"override"):
        return "Veto overridden", ""
    av = last(r"amendatory veto")
    if av:
        return "Amendatory veto: back with the General Assembly", ""
    tv = last(r"total veto")
    if tv:
        return "Vetoed by the Governor", ""
    if last(r"governor approved"):
        return "Signed by the Governor; waiting for a Public Act number", ""
    sent = last(r"sent to the governor")
    if sent:
        return (f"On the Governor's desk since {nice(sent[0])}",
                f"The Governor has 60 days to act, until {nice(plus(sent[0], 60))}; if he does nothing it becomes law.")
    both = last(r"passed both houses")
    if both:
        return (f"Passed both houses on {nice(both[0])}; not yet sent to the Governor",
                f"It must be sent to the Governor within 30 days, by {nice(plus(both[0], 30))}.")
    passed = [x for x in low if re.search(r"third reading.*passed", x[2])]
    if passed:
        return f"Passed the {passed[-1][1]} on {nice(passed[-1][0])}", ""
    if acts:
        ref = [(c, re.search(r"(?i)referred to (.+)$", a)) for d, c, a in acts]
        ref = [(c, m.group(1)) for c, m in ref if m]
        return (f"In the {ref[-1][0]} {ref[-1][1]}" if ref else f"In the {acts[-1][1]}"), ""
    return "", ""


def update_watch(meta, dry, H):
    p = H.DATA / "watch.json"
    wj = H.load("watch.json") if p.exists() else {}
    want = dict(wj.get("bills", {}))
    for k, v in (wj.get("full_funding") or {}).items():  # full-funding bills are always checked
        want.setdefault(k, v)
    sp = H.DATA / "watch_status.json"
    old = {b["k"]: b for b in H.load("watch_status.json").get("b", [])} if sp.exists() else {}
    out, changes, errs = [], [], []
    for k, note in want.items():
        m = re.match(r"(\d{2,3})-([A-Z]+)-(\d+)$", k.strip().upper())
        if not m:
            errs.append(f"{k}: expected the form 104-HB-5491"); continue
        ga, t, n = int(m.group(1)), m.group(2), int(m.group(3))
        bill = f"{t} {n}"
        try:
            s = parse_status(H.get(FTP.format(ga=ga, t=t, n=n)).content.decode("utf-8", "replace"))
            if not s["actions"]:
                raise RuntimeError("no actions found on the status page")
        except Exception as e:
            errs.append(f"{bill}: {e}")
            if k in old: out.append({**old[k], "note": note})
            continue
        where, deadline = stage(s["actions"], s["pa"])
        last = s["actions"][-1]
        steps = [a for a in s["actions"] if KEY.search(a[2])]
        rec = {"k": k, "bill": bill, "ga": ga, "title": s["title"], "note": note,
               "url": PAGE.format(n=n, gaid=ga - 86, t=t), "house": s["house"], "senate": s["senate"],
               "last": last, "stage": where, "deadline": deadline, "steps": steps,
               "pa": s["pa"], "pa_url": PA_PAGE.format(pa=s["pa"]) if s["pa"] else ""}
        prev = old.get(k)
        if not prev:
            changes.append(f"now tracking {bill}: {where}")
        elif prev.get("last") != last:
            changes.append(f"{bill}: {last[2]} ({last[0]})")
        out.append(rec)
    if not dry:
        H.save("watch_status.json", {"b": out, "checked": dt.date.today().isoformat()})
    if errs:
        if len(errs) == len(want) and want:
            raise RuntimeError("; ".join(errs))
        meta["errors"].append("watch: could not check " + "; ".join(errs))
    try:
        changes += update_fed(meta, dry, H)
    except Exception as e:
        meta["errors"].append(f"federal bills: {e}")
    return changes


# ---------- federal bills (Congress) ----------
# data/fed_watch.json is edited by hand like watch.json. Keys are "CONGRESS-TYPE-NUMBER", for example
# "119-HR-7032", "119-S-2451", "119-HRES-297" or "119-SRES-158". Every night this reads each bill's
# BILLSTATUS file from govinfo.gov (the official bulk data behind congress.gov; no key needed) and writes
# data/fed_status.json: title, sponsor, latest action, where the bill stands, and its cosponsors,
# with the Illinois cosponsors named.
FED_XML = "https://www.govinfo.gov/bulkdata/BILLSTATUS/{c}/{t}/BILLSTATUS-{c}{t}{n}.xml"
FED_PAGE = "https://www.congress.gov/bill/{c}th-congress/{kind}/{n}"
FED_KIND = {"HR": "house-bill", "S": "senate-bill", "HRES": "house-resolution", "SRES": "senate-resolution",
            "HJRES": "house-joint-resolution", "SJRES": "senate-joint-resolution"}
FED_LABEL = {"HR": "H.R.", "S": "S.", "HRES": "H.Res.", "SRES": "S.Res.", "HJRES": "H.J.Res.", "SJRES": "S.J.Res."}


def current_congress(today=None):
    d = today or dt.date.today()
    y = d.year - (1 if (d.month == 1 and d.day < 3) else 0)
    return (y - 1789) // 2 + 1


def fed_member(it):
    g = lambda tag: (it.findtext(tag) or "").strip()
    dist = g("district")
    name = " ".join(x for x in (g("firstName"), g("middleName"), g("lastName")) if x) or g("fullName")
    where = f"{g('party')}-{g('state')}" + (f"-{dist}" if dist else "")
    return {"name": f"{'Rep.' if dist else 'Sen.'} {name} ({where})", "party": g("party"), "state": g("state"),
            "bg": g("bioguideId"), "orig": g("isOriginalCosponsor").lower() == "true"}


def parse_fed(xml):
    import xml.etree.ElementTree as ET
    root = ET.fromstring(xml)
    b = root.find("bill") if root.find("bill") is not None else root
    title = (b.findtext("title") or "").strip()
    la = b.find("latestAction")
    last = [(la.findtext("actionDate") or "").strip(), re.sub(r"\s+", " ", (la.findtext("text") or "")).strip()] if la is not None else ["", ""]
    sp = b.find("sponsors/item")
    spm = fed_member(sp) if sp is not None else None
    sponsor = spm["name"] if spm else ""
    cos = [fed_member(it) for it in b.findall("cosponsors/item") if not (it.findtext("sponsorshipWithdrawnDate") or "").strip()]
    acts = [((a.findtext("actionDate") or "").strip(), re.sub(r"\s+", " ", (a.findtext("text") or "")).strip())
            for a in b.findall("actions/item")]
    acts.sort(key=lambda a: a[0])
    return {"title": title, "last": last, "sponsor": sponsor, "spm": spm, "cos": cos, "acts": acts,
            "introduced": (b.findtext("introducedDate") or "").strip()}


def fed_stage(acts, last, congress, now_congress):
    txt = " | ".join(a[1] for a in acts) + " | " + last[1]
    if re.search(r"(?i)became public law", txt):
        return "Became law"
    passed = []
    if re.search(r"(?i)passed (the )?house|agreed to in house|passed/agreed to in house", txt): passed.append("House")
    if re.search(r"(?i)passed (the )?senate|agreed to in senate|passed/agreed to in senate", txt): passed.append("Senate")
    if congress < now_congress:
        return f"Expired when the {congress}th Congress ended" + (f" (had passed the {' and '.join(passed)})" if passed else "") + "; it must be introduced again"
    if len(passed) == 2:
        return "Passed both chambers"
    if passed:
        return f"Passed the {passed[0]}"
    for d, a in reversed(acts + [tuple(last)]):
        m = re.search(r"(?i)referred to the (.+?)\.?$", a)
        if m:
            return "In the " + re.sub(r"\s*\(.*?\)\s*$", "", m.group(1)).rstrip(".")
    return last[1] or "Introduced"


def update_fed(meta, dry, H):
    p = H.DATA / "fed_watch.json"
    wj = H.load("fed_watch.json") if p.exists() else {}
    want = dict(wj.get("bills", {}))
    for k, v in (wj.get("full_funding") or {}).items():  # full-funding bills are always checked
        want.setdefault(k, v)
    if not want:
        return []
    sp = H.DATA / "fed_status.json"
    old = {b["k"]: b for b in H.load("fed_status.json").get("b", [])} if sp.exists() else {}
    now_c = current_congress()
    out, changes, errs = [], [], []
    for k, note in want.items():
        m = re.match(r"(\d{2,3})-([A-Z]+)-(\d+)$", k.strip().upper())
        if not m or m.group(2) not in FED_KIND:
            errs.append(f"{k}: expected the form 119-HR-7032"); continue
        c, t, n = int(m.group(1)), m.group(2), int(m.group(3))
        bill = f"{FED_LABEL[t]} {n}"
        try:
            s = parse_fed(H.get(FED_XML.format(c=c, t=t.lower(), n=n)).content)
            if not s["last"][0]:
                raise RuntimeError("no latest action in the status file")
        except Exception as e:
            errs.append(f"{bill}: {e}")
            if k in old: out.append({**old[k], "note": note})
            continue
        parties = {}
        for x in s["cos"]:
            parties[x["party"]] = parties.get(x["party"], 0) + 1
        rec = {"k": k, "bill": bill, "congress": c, "title": s["title"], "note": note,
               "url": FED_PAGE.format(c=c, kind=FED_KIND[t], n=n), "sponsor": s["sponsor"],
               "introduced": s["introduced"], "last": s["last"], "stage": fed_stage(s["acts"], s["last"], c, now_c),
               "cos": len(s["cos"]), "parties": parties, "il": [x["name"] for x in s["cos"] if x["state"] == "IL"],
               "ilm": ([[s["spm"]["bg"], "Sponsor"]] if s["spm"] and s["spm"]["state"] == "IL" and s["spm"]["bg"] else [])
                      + [[x["bg"], "Original co-sponsor" if x["orig"] else "Co-sponsor"] for x in s["cos"] if x["state"] == "IL" and x["bg"]]}
        prev = old.get(k)
        if not prev:
            changes.append(f"now tracking {bill}: {rec['stage']}")
        elif prev.get("last") != rec["last"]:
            changes.append(f"{bill}: {rec['last'][1]} ({rec['last'][0]})")
        elif prev.get("cos") != rec["cos"]:
            changes.append(f"{bill}: now {rec['cos']} cosponsors")
        out.append(rec)
    if not dry:
        H.save("fed_status.json", {"b": out, "checked": dt.date.today().isoformat(), "congress": now_c})
    if errs:
        if len(errs) == len(want):
            raise RuntimeError("; ".join(errs))
        meta["errors"].append("federal bills: could not check " + "; ".join(errs))
    return changes
