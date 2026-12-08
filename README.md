# Illinois school district legislator map

Search any Illinois school district to see its boundary, its Evidence-Based Funding adequacy, and every state senator and representative who serves its residents — with each legislator's office contacts and their education and labor voting record.

The site refreshes itself every night. Nobody has to touch it.

## What updates automatically

| What | Source | When |
|---|---|---|
| Who holds each seat; appointments and resignations; names, offices, phones, emails | ilga.gov member pages | nightly |
| New floor and committee votes on education, labor and pension bills | Open States API (scraped from ilga.gov roll calls) | nightly; usually 1–3 days after a vote |
| Illinois's 17 U.S. House members and 2 U.S. senators: who holds each seat, DC and district offices, phones, contact forms, photos | unitedstates/congress-legislators (GitHub) | nightly; the members elected in 2026 (listed in `data/congress_elect.json`) are shown now, ahead of the Jan 3, 2027 swearing-in |
| Congressional votes on education and labor bills (House and Senate floor) | Voteview roll calls + govinfo bill status | nightly; usually a few days after a vote |
| Congressional district map and which school districts / CPS schools each covers | Census TIGERweb + 2020 Census blocks | rebuilt automatically when the Census posts a new district layer |
| IFT and Illinois AFL-CIO positions on state bills (supported / opposed) | Witness slips filed with the General Assembly (ilga.gov) for the Illinois Federation of Teachers and the Illinois AFL-CIO; state federations only, not locals | nightly for the current session; past sessions are read once |
| AFL-CIO positions on congressional votes | AFL-CIO legislative scorecard key votes (aflcio.org), matched to roll calls by date and vote totals | nightly |
| AFT positions on federal bills | `data/aft_positions.json`, kept by hand from AFT letters and statements | whenever the file is edited |
| Status of the bills in the "Bills we're watching" box (latest action, sponsors, Public Act number) | ilga.gov bill status pages, for the bills listed in `data/watch.json` | nightly |
| A new year of Evidence-Based Funding figures | ISBE's EBF Full Calculation spreadsheet | checked nightly; changes once a year when ISBE posts it |

What stays fixed until the next redistricting (about every 10 years): district boundaries, school district boundaries, and the population shares from the 2020 Census.

The top of the page shows when the data was last refreshed.

## One-time setup

1. **Upload everything in this folder** to the repository (keep the folder structure: `index.html`, `data/`, `scripts/`, `tests/`, `.github/workflows/`).
2. **Add your Open States API key:** Settings → Secrets and variables → Actions → **New repository secret**. Name: `OPENSTATES_API_KEY`. Value: the key from your profile at open.pluralpolicy.com/accounts/profile.
3. **Publish with GitHub Actions:** Settings → Pages → Build and deployment → Source: **GitHub Actions**.
4. **Run it once now:** Actions tab → *Update data and publish* → **Run workflow**. After that it runs on its own every night.

## If something goes wrong

- GitHub emails you when a nightly run hits a problem (for example, a source website changed its layout). The site keeps showing the last good data in the meantime.
- Each run's log is on the Actions tab; the last run's problems are also listed in `data/meta.json` under `errors`, and recent changes (new roll calls, new members) under `changes`.
- After January 13, 2027, when ilga.gov lists the 105th General Assembly, the newly elected members' official pages, offices and emails fill in automatically.

## How votes are chosen and matched

A bill counts if it was assigned to an education, higher education, early childhood, education appropriations, labor, or pension committee in either chamber. Every recorded floor and committee roll call on those bills is included. Roll-call names are matched to members by last name and first name or initial, only within the dates each member served (from ilga.gov), so members who share a last name are kept apart. Votes from 2003 on are included; Open States has no Illinois roll calls before 2003.

A congressional bill counts if Congress.gov lists its policy area as Education or Labor and Employment, the House Education and Workforce Committee was its main committee, or it is the Labor-HHS-Education appropriations bill. Floor votes from 2013 (113th Congress) on are included; committee votes are not. Congress members don't publish email addresses, so the app links to each member's web contact form.

## Union positions

- **IFT / Illinois AFL-CIO (state bills):** a witness slip records an organization's position on a bill or amendment at a committee hearing. Only slips filed for the state federations count ("IFT" / "Illinois Federation of Teachers", "IL AFL-CIO" / "Illinois AFL-CIO"); slips for locals, other affiliates, or people filing for themselves do not. Electronic slips are available from the 97th General Assembly (2011) on. The label shows the position on the bill itself (or "(amendment)" when only an amendment was slipped); a different position on an amendment is shown next to it, and hovering shows every slip. Bills where the organization took different positions on different versions are left out of the voted-with/against counts.
- **AFL-CIO (Congress):** the votes the AFL-CIO scored on its legislative scorecard. These are included in each member's record even when the bill is on another topic.
- **AFT (Congress):** add a line to `data/aft_positions.json` in the form `"119-hr-2550": ["S", "link to letter", "date", "what the source is", "one-line reason"]` (S = supported, O = opposed).
- **Why? (reasons):** under each labeled vote, a "Why?" link opens a short explanation with a source link. AFL-CIO reasons come automatically from the AFL-CIO scorecard. AFT reasons are the last item in each line of `data/aft_positions.json`. IFT and Illinois AFL-CIO reasons are kept by hand in `data/state_reasons.json` in the form `"18-SB-28": {"I": ["reason", "source link"]}` (I = IFT, A = Illinois AFL-CIO; 18 = the 104th General Assembly). New reasons show up after the next nightly update.
- "Voted with / against" counts compare Yes/No votes with the position; for bill-level positions (IFT, Illinois AFL-CIO, AFT) procedural motions such as motions to recommit or table are not counted.

## Bills we're watching

Both pages have a "Bills we're watching" box. Every night the update checks each bill on ilga.gov and shows where it stands, the next deadline (the legislature has 30 days to send a passed bill to the Governor, and the Governor has 60 days to act on it), the latest action, the sponsors, the key steps, and the Public Act number once it becomes law.

- **To watch a bill:** edit `data/watch.json` and add a line like `"104-SB-28": "short note shown with the bill"`. 104 is the General Assembly (104 = 2025–26, 105 = 2027–28). The note can be `""`. Remember the comma between lines.
- **To stop watching a bill:** delete its line.
- The new status shows after the next nightly update (or run the workflow by hand). If a bill number is mistyped, the run's error email says which one.

## Files

- `index.html` — the app (look up a school district)
- `legislators.html` — look up a legislator or district number to see its school districts; uses the same `data/` files, so it refreshes with them
- `data/` — everything the app shows (the nightly job rewrites these)
- `scripts/update.py` — the nightly refresh
- `scripts/congress.py` — the Congress part of the nightly refresh (members, map, votes)
- `scripts/positions.py` — IFT and Illinois AFL-CIO witness slips (the nightly "slips" job)
- `data/aft_positions.json` — AFT positions on federal bills (edit by hand)
- `data/state_reasons.json` — reasons for IFT and Illinois AFL-CIO positions on state bills (edit by hand)
- `data/watch.json` — bills shown in the "Bills we're watching" box (edit by hand)
- `data/watch_status.json` — their current status, written each night by `scripts/watch.py`
- `tests/test_update.py` — offline checks for the refresh script (`python tests/test_update.py`)
- `.github/workflows/update.yml` — the schedule
