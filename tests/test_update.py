"""Offline tests for scripts/update.py, using saved copies of the real pages.
Run:  python tests/test_update.py   (works on a scratch copy of data/, never the real files)"""
import json, shutil, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import update as U

T = ROOT / "tests"
tmp = Path(tempfile.mkdtemp()); shutil.copytree(ROOT / "data", tmp / "data"); U.DATA = tmp / "data"
fails = 0
def check(cond, msg):
    global fails
    print(("ok   " if cond else "FAIL ") + msg); fails += (not cond)

# --- member list
ga, H = U.parse_member_list((T / "ilga_house.html").read_text(encoding="utf-8"))
_, S = U.parse_member_list((T / "ilga_senate.html").read_text(encoding="utf-8"))
check(ga == 104, f"House page is the {ga}th General Assembly")
check(len(H) == 118 and len(S) == 59, f"parsed {len(H)} House and {len(S)} Senate seats")
check(H[21]["name"] == "Abdelnasser Rashid" and H[21]["party"] == "D" and H[21]["id"] == "3420", "House 21 = Rashid (D), id 3420")
check(S[39]["name"] == "Don Harmon", "Senate 39 = Don Harmon")
check(H[118]["name"] == "Scott Doody", "former members excluded (House 118 = Doody, not Jacobs)")

# --- member detail
ct, ten = U.parse_member_detail((T / "ilga_member.html").read_text(encoding="utf-8"))
check(ct["e"] == ["office@reprashid.com"], f"email {ct['e']}")
check(ct["s"][-1] == "(217) 782-5280" and ct["d"][0][0] == "6901 W. Cermak Road", "Springfield and district offices")
check(ten == [["", "2023-01", None]], f"tenure {ten}")
check(ct.get("ph", "").startswith("https://cdn.ilga.gov/assets/img/members/") and ct["ph"].endswith(".jpg"), f"photo {ct.get('ph')}")
check(U.parse_tenure("Senator 2013 - 2019 (House); 2019 - Present (Senate) ") ==
      [["H", "2013-01", "2019-01"], ["S", "2019-01", None]], "two-chamber tenure text")
check(U.parse_tenure("Assistant Majority Leader January 1991-January 1997; October 1997-January 2011; January 2013 - Present ")
      == [["", "1991-01", "1997-01"], ["", "1997-10", "2011-01"], ["", "2013-01", None]], "broken service tenure text")

# --- names
check(U.same_person("Aaron Ortiz", "Aarón M. Ortíz"), "Aaron Ortiz = Aarón M. Ortíz")
check(U.same_person('Emanuel "Chris" Welch', 'Emanuel "Chris" Welch'), "Welch = Welch")
check(not U.same_person("Lisa Davis", "William Davis"), "Lisa Davis != William Davis")
check(U.same_person("Bill Hauter", "William E Hauter"), "Bill Hauter = William E Hauter")
check(U.same_person("Anne Stava", "Anne Stava-Murray"), "Anne Stava = Anne Stava-Murray")

# --- vote encoding round trip
pairs = [(5, "Y"), (40, "N"), (41, "E"), (1300, "Y")]
check(U.decode_votes(U.encode_votes(pairs)) == pairs, "vote encoding round trip")
check(U.sw_bound("2027-01", True) == "2027-01-13", "105th GA seated 2027-01-13")

# --- votes ingestion with a fake Open States response
fake = {"/jurisdictions/il": {"legislative_sessions": [
            {"identifier": "104th", "start_date": "2025-01-08", "end_date": "2027-01-12"},
            {"identifier": "105th", "start_date": "2027-01-13", "end_date": ""}]},
        "/bills": {"pagination": {"max_page": 1}, "results": [{
            "identifier": "HB 9999", "title": "SCH CD-TEST BILL", "session": "104th",
            "actions": [{"date": "2026-02-01", "description": "Assigned to Elementary & Secondary Education: School Curriculum & Policies Committee"}],
            "sources": [{"url": "https://www.ilga.gov/legislation/BillStatus.asp?DocNum=9999&GAID=18&DocTypeID=HB&LegId=1&SessionID=114"}],
            "votes": [{"motion_text": "Third Reading", "start_date": "2026-11-20", "result": "pass",
                       "organization": {"classification": "lower"},
                       "counts": [{"option": "yes", "value": 100}, {"option": "no", "value": 10}],
                       "sources": [{"url": "https://ilga.gov/Documents/legislation/votehistory/104/house/10400HB9999_test.pdf"}],
                       "votes": [{"voter_name": "Rashid", "option": "yes"}, {"voter_name": "Davis, Will", "option": "no"},
                                 {"voter_name": "Davis, Lisa", "option": "yes"}, {"voter_name": "Hernandez, Lisa", "option": "excused"},
                                 {"voter_name": "Davis", "option": "yes"}, {"voter_name": "Somebody Else", "option": "yes"}]},
                      {"motion_text": "Do Pass", "start_date": "2026-02-10", "result": "pass",
                       "organization": {"classification": "lower"}, "counts": [],
                       "sources": [{"url": "https://ilga.gov/Documents/legislation/votehistory/104/house/committeevotes/10400HB9999_x.pdf"}],
                       "votes": [{"voter_name": "Crawford", "option": "yes"}]}]},
            {"identifier": "HB 1", "title": "NOT AN ED BILL", "session": "104th",
             "actions": [{"date": "2026-02-01", "description": "Assigned to Revenue & Finance Committee"}], "sources": [],
             "votes": [{"motion_text": "Third Reading", "start_date": "2026-11-20", "result": "pass",
                        "organization": {"classification": "lower"}, "counts": [], "sources": [{"url": "x/house/y.pdf"}],
                        "votes": [{"voter_name": "Rashid", "option": "yes"}]}]}]}}
U.os_get = lambda path, key, **p: fake[path]
meta = U.load("meta.json"); before = U.load("votes.json")
out = U.update_votes(meta, False, "test-key")
V = U.load("votes.json")
check(out == ["2 new roll calls"], f"ingested: {out}")
check(V["b"][-1][0] == "HB 9999" and "GA=104" in V["b"][-1][2], "new bill added with ilga.gov link")
last = len(V["e"]) - 1
check(V["e"][last][4].startswith("Elementary & Secondary"), f"committee vote labeled: {V['e'][last][4]}")
got = {k: [c for e, c in U.decode_votes(V["m"][k]) if e >= len(before["e"])] for k in V["m"]}
check(got.get("H21") == ["Y"], "Rashid recorded Yes")
check(got.get("H30") == ["N"] and got.get("H32") == ["Y"], "Will Davis No / Lisa Davis Yes kept apart")
check(got.get("H75", []) == [], "bare 'Davis' (ambiguous) not assigned to Jed Davis")
check(got.get("H2") == ["E"], "'Hernandez, Lisa' -> Elizabeth Hernandez, Excused")
check(got.get("H31") == ["Y"], "committee vote recorded for Crawford")
check(len(V["e"]) - len(before["e"]) == 2, "non-education bill skipped")
out2 = U.update_votes(meta, False, "test-key")
check(out2 == [], "re-running adds nothing (no duplicates)")

# --- funding: re-read the FY 2027 workbook if it is available locally
x = Path("/home/claude/ebf/FY27-EBF-Full-Calc.xlsx")
if x.exists():
    old = U.load("ebf.json"); meta["ebf_fy"] = 2026
    out = U.update_funding(meta, False, x.read_bytes(), 2027)
    new = U.load("ebf.json")
    check(meta["ebf_fy"] == 2027 and len(new["d"]) == 850, f"funding: {out}")
    check(new["d"]["1704020"][6] == old["d"]["1704020"][6], "Argo adequacy unchanged on re-read")
# ISBE page link detection
import re
html = (T / "isbe_ebf.html").read_text(encoding="utf-8")
fy = sorted({int(v) for v in re.findall(r"/Documents/FY(\d\d)-EBF-Full-Calc\.xlsx", html)})
check(fy and fy[-1] == 27, f"ISBE page lists FY{fy[-1] if fy else '?'} as the newest Full Calculation")
print("\nALL PASSED" if not fails else f"\n{fails} FAILED")
sys.exit(1 if fails else 0)
