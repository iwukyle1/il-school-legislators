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
    want = H.load("watch.json").get("bills", {}) if p.exists() else {}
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
    return changes
