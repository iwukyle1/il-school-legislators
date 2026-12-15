"""Committee hearing check for the bills we watch.

Reads the House and Senate "Legislation In Hearings" schedules on ilga.gov and lists any bill
from data/watch.json (its "full_funding" and "bills" lists) that is scheduled for a committee
hearing. Writes data/hearings.json, which the site shows as a banner asking people to file
witness slips. When a bill newly appears, writes hearing_alert.txt (not saved in data/) so the nightly job can
open a GitHub issue (GitHub emails the repository owner about new issues).

Never fails the nightly job.
"""
import json, re, sys, html, datetime as dt
from pathlib import Path
import requests
sys.path.insert(0, str(Path(__file__).resolve().parent))
try:  # reuse the nightly update's downloader: it fixes ilga.gov's missing intermediate certificate
    import update as H
except Exception:
    H = None

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
UA = {"User-Agent": "Mozilla/5.0 (FundIllinoisSchools hearing check)"}
PAGES = {"House": "https://www.ilga.gov/House/Schedules/Legislation",
         "Senate": "https://www.ilga.gov/Senate/Schedules/Legislation"}


def log(*a):
    print("[hearings]", *a, flush=True)


def clean(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def rows(page):
    """Yield the text cells of every table row on the page."""
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S | re.I):
        cells = [clean(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S | re.I)]
        if cells:
            yield cells


def main():
    w = json.loads((DATA / "watch.json").read_text())
    ff = w.get("full_funding") or {}
    watch = dict(w.get("bills") or {})
    for k, v in ff.items():
        watch.setdefault(k, v)
    st = {}
    sp = DATA / "watch_status.json"
    if sp.exists():
        st = {b["k"]: b for b in json.loads(sp.read_text()).get("b", [])}
    want = {}
    for k in watch:
        ga, t, n = k.split("-")
        want[(t, str(int(n)))] = k
    found = {}
    for chamber, url in PAGES.items():
        try:
            r = H.get(url) if H else requests.get(url, headers=UA, timeout=40)
            if not H:
                r.raise_for_status()
        except Exception as e:
            log("could not read", url, e)
            return
        for cells in rows(r.text):
            m = re.match(r"^(HB|SB|HR|SR|HJR|SJR)\s*0*(\d+)\b", cells[0])
            if not m:
                continue
            k = want.get((m.group(1), m.group(2)))
            if not k or k in found:
                continue
            found[k] = {"k": k, "bill": f"{m.group(1)} {m.group(2)}", "chamber": chamber,
                        "committee": cells[3] if len(cells) > 3 else "",
                        "note": (ff.get(k) or watch.get(k) or ""),
                        "full_funding": k in ff,
                        "url": (st.get(k) or {}).get("url") or "",
                        "schedule": url}
    old = {}
    hp = DATA / "hearings.json"
    if hp.exists():
        try:
            old = {i["k"]: i for i in json.loads(hp.read_text()).get("items", [])}
        except Exception:
            old = {}
    items = sorted(found.values(), key=lambda i: (not i["full_funding"], i["bill"]))
    for i in items:
        i["since"] = (old.get(i["k"]) or {}).get("since") or dt.date.today().isoformat()
    (DATA / "hearings.json").write_text(json.dumps({"checked": dt.date.today().isoformat(), "items": items},
                                                  ensure_ascii=False, separators=(",", ":")))
    new = [i for i in items if i["k"] not in old]
    log(len(items), "watched bills scheduled for hearings,", len(new), "new")
    if new:
        lines = [f"- **{i['bill']}** ({i['chamber']}{', ' + i['committee'] if i['committee'] else ''}): {i['note']}  \n  Bill: {i['url']}  \n  Schedule: {i['schedule']}" for i in new]
        (ROOT / "hearing_alert.txt").write_text(
            "These bills you watch are now scheduled for a committee hearing. The site is showing a banner asking people to file witness slips.\n\n"
            + "\n".join(lines) + "\n\nFile a slip: open the bill on ilga.gov and choose Witness Slips.\n")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log("failed:", e)
