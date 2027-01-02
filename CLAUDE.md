# wpr-clerk-ledger

Who serves as municipal clerk in every Wisconsin city, village and town, and
every clerk change recorded in the state directory. Python -> static JSON ->
React 18 / Vite -> GitHub Pages. No database, no chart library.

Live: https://rowanflynnpilot.github.io/wpr-clerk-ledger/

## Source

The Wisconsin Elections Commission's "Directory of Wisconsin Clerks",
https://elections.wi.gov/clerks/directory. The page links one PDF,
`WI Municipal Clerks Updated M-D-YYYY.pdf`, under
`/sites/default/files/documents/`. It is a Reporting Services report
(`WI_R_ELE_MUNICLRK`), about 396 pages, five columns: Municipality, HINDI,
Clerk Contact Information, Web Site, Last Updated. Bold rows are county
headings.

**The address is kept by hand in `directory_url.txt`.** The directory page
sits behind a Cloudflare browser check, so a script cannot read it to learn
the new file name; the PDF itself downloads normally. When WEC posts a new
file, run the "Update data and deploy" workflow by hand with the new address
in `url`, or edit `directory_url.txt` and run `python fetch_directory.py`.
Until then the weekly run re-reads the same file and writes nothing new.

## Pipeline

| Step | Command | Writes |
|---|---|---|
| Fetch (one request) | `python fetch_directory.py` | `snapshots/<report date>.json` |
| History (once) | `python backfill_history.py` | snapshots, `docs/backfill-log.md` |
| Diff and public data | `python diff_snapshots.py` | `events.json`, `docs/review-queue.md`, `public/data/` |
| Widget | `npm run build` | `dist/` |

`clerk_parser.py` is the only parser, used for the live file and every
archive capture. It reads the PDF from memory by text position and font and
raises on any shape it does not expect. `python -m pip install -r requirements.txt`.

The fetch raises if the municipality count differs from the prior snapshot
and names the codes added and removed. After checking, note the change here
and rerun with `--count-reviewed`.

## Key

`key` is the directory's five-digit HINDI code (two-digit county, three-digit
municipality). It is stable across all 19 snapshots; no municipality was
renamed under a code.

Cross-county municipalities: the directory prints them as
"... - MULTIPLE COUNTIES" and lists each once, under one county heading. That
heading is the `county` here, `multi_county` is true, and the widget labels
the row. The directory does not say which other counties, so a city such as
Marshfield or Abbotsford appears only under its filing county and is not in
Marathon's list.

A town that incorporates as a village gets a new HINDI (Rib Mountain: 37068
-> 37168 in 2023). The old code ends and the new one starts; that is not a
clerk change, and the new record has no earlier history.

## JSON contracts

`snapshots/YYYY-MM-DD.json` (date is the report's own print date):
`{date, source, count, municipalities: [{key, municipality, type, county,
multi_county, clerk, title, last_update}]}`. Names are as printed, in capitals.

`events.json`: `[{key, after, by, old, new, status}]`. The change happened
after snapshot `after` and by snapshot `by`. `status` is `confirmed`,
`needs_review` or `same_person`; a reviewed event also has `review`, the basis.

`public/data/index.json`: `{source, snapshots[], municipalities,
confirmed_changes, municipalities_with_change, pending_review, counties:
[{county, slug, municipalities, confirmed_changes, municipalities_with_change,
share_with_change, pending_review}], places: [[key, type, municipality,
county slug]]}`.

`public/data/counties/<slug>.json`: `{county, slug, municipalities: [{key,
municipality, type, multi_county, clerk, title, last_update, first_seen,
changes: [{after, by}], pending_review}]}`. Counts cover municipalities on
the current roster only.

## Change rule

Names are compared on first and last word, after dropping `. , ( )` and a
trailing JR, SR, II, III or IV. Both differ: confirmed. Only one differs:
`needs_review`, excluded from every count, listed in `docs/review-queue.md`.
Neither differs (a middle name or initial changed): no event.

`reviews.json` holds decisions on held events: `[{key, by, decision, reason}]`,
`decision` is `confirmed` (counts as a change) or `same_person` (not a
change). `diff_snapshots.py` applies them and raises on a decision that
matches no held event. It carries no names. Decided on Jan. 1, 2027, from the
names alone: 36 same person (spelling, short form of a first name, a surname
added or dropped, or same first and middle name with a new last name) and 17
confirmed (two different first names under one last name). The other 53 were
then checked against municipal websites, minutes and local news: 24 same
person and 4 confirmed, each on a document that ties the two names together
or shows two people. Source links are not kept in the repo (no web sites);
the basis is written in words. Bruce, Phillips, Kekoskee, Williamstown,
Fennimore, Nekoosa, Fulton (Rock), Trempealeau and North Bend were then marked same person on continuity alone
(consecutive minutes, no handover recorded), at Rowan's call. Two Creeks was marked same person at Rowan's call on a search result alone (a town site byline under the earlier surname), not an opened document. Patch Grove, Fenwood, Marengo and Parrish were marked same person from the directory's own contact lines: each file was re-read in memory, and the clerk's mailing address and phone, which had changed when the previous clerk left, were identical under both surnames. Only that finding is recorded; no contact details were written anywhere. Johnstown (Rock) was marked confirmed at Rowan's call: two different first names under one last name, and every contact line changed with the name. Woodruff, Dale, Norrie and Milltown were marked same person at Rowan's call: same first name and identical contact lines under both surnames, but no other clerk in the files to show the listing is the clerk's own, and no linking document. Melrose and Rudolph were marked same person on Jan. 2, 2027, each on village minutes that use both surnames for the clerk. Mount Horeb and Soldiers Grove were marked same person at Rowan's call, on news reports that name the clerk under each surname in turn but never both. 2 remain held (Mt. Sterling and Rewey): no source found, or only a
search snippet, or minutes that switch names with no statement linking them.

## Privacy rules (non-negotiable)

- Never commit the raw directory file. It is parsed in memory; `*.pdf` is ignored.
- Stored fields: municipality, county, type, clerk name, title, last update.
  No addresses, phone numbers, emails or web sites anywhere in the repo.
- Nothing under `public/` carries a former clerk's name. Former names exist
  only in `snapshots/`, `events.json` and `docs/review-queue.md`, which the
  build does not deploy.
- Check before committing: `git grep -nIE "[0-9]{3}-[0-9]{3}-[0-9]{4}|[A-Za-z0-9._-]+@[a-z0-9-]+\.[a-z]{2,}|PO BOX|[0-9]{5}-[0-9]{4}"`
  should return only this line.

## Language rules

Neutral and factual. "Clerk changes recorded." Never "quit", "fled",
"turnover crisis" or any judgment about a person or a municipality.

## Design

WPR Follow the Money system: teal #3A867C, cream #F6F2E9, Fraunces, Public
Sans, JetBrains Mono for figures. Teal is for fills and rules; teal text is
#2B655D, because #3A867C on cream is under 4.5:1. Charts are hand-written SVG.
The page posts `{ source: "wpr-clerk-ledger", height }` to its parent.

## Data quirks hit

- A few rows are typed "Village of" in mixed case (Salem Lakes). Type is matched in any case.
- Some rows say "ST CROIX COUNTY" under the "ST. CROIX" heading. Periods are ignored in that check.
- HINDI county prefixes are not the Department of Revenue's (Wood is 72 here).
- Every row is labelled `CLERK:`; no other title appears in any snapshot, so `title` is always "Clerk".
- No row in any snapshot has an empty clerk name. If one appears the parser raises; decide then how a vacancy should show.
- Municipality count moves with incorporations and dissolutions: 1,857 (Feb. 2020), 1,860 (July 2021), 1,851 (2022), 1,849 (2023-25), 1,848 (Dec. 2026).
- Dec. 9, 2026 against July 15, 2025: Village of French Island (32125) added; Town of Campbell (32008) and Town of Bloomfield (65002) gone. Reviewed and accepted when the first live snapshot was written.
- WEC published the file under three folders since 2020; `backfill_history.py` lists them.
- The Internet Archive has no readable capture after July 15, 2025 (later attempts got the browser check), so the last gap runs 17 months to Dec. 9, 2026. There is no capture for 2021 Q1, Q2, Q4, 2022 Q4, 2025 Q2 or Q4.
- The Archive's search refuses a request with no client name and refuses domain-wide searches; the script names itself and searches by folder.
- "Last Updated" is the date the contact record was last edited, not the date the clerk took office. Of 1,833 confirmed changes, the new row's date fell inside the snapshot gap 1,825 times, but it also moved for 22% of rows where the clerk did not change, and 588 current rows are dated Nov. 2023 to Jan. 2024 (a statewide verification). It is kept in the data and not shown; the widget shows no tenure.

## Judgment calls made without asking

- Snapshots are dated by the report's print date inside the PDF, not the fetch date or file name.
- Backfill picks the earliest file in each quarter, by the date in the file name.
- The count check raises on the live fetch only. The backfill records each count in its log, since history cannot be loaded otherwise.
- "Last name same, first name differs" also goes to review; the brief defined only the reverse case.
- Suffixes and punctuation are dropped before comparing names.
- Clerk names display in capitals as the directory prints them, rather than guessing capitalisation (McDonald, DeWitt). Place names are title-cased.
- Municipality names link to the directory page, not to the PDF.
- Place names are title-cased with "Mc" names capitalised after the prefix (McMillan); DeForest and Land O'Lakes are spelled from a two-entry table in `diff_snapshots.py`. Other run-together names (Lavalle, Lafayette) stay as the directory prints them.
- The address bar follows the view: `?county=<slug>`, `?place=<HINDI>` (opens its county and highlights the row) or `?view=all`. An unknown county or code shows an error, not a default.
- The share for a county counts municipalities on the current roster with at least one confirmed change; a village incorporated in 2023 is counted from 2023.
- The footer leaves out WPR's usual phone line so the no-phone-number grep stays clean.
- One workflow does both jobs: push builds and deploys; the weekly and manual runs fetch, diff, commit, then build and deploy.
- `--count-reviewed` exists so a real change in the number of municipalities does not stop the tool for good.

## Not verified

- That the old PDF address keeps working after WEC posts a new file. (The fetch itself does work from GitHub's servers; a manual run on Jan. 1, 2027 downloaded and parsed the file.)
- The 2 events still in review, and the 7 marked same person on a matching middle name alone (Hatley's is one).
- Town and Village of Waukesha, 2020: a third clerk served under a month between the two names the directory shows, so that gap holds two changes and the ledger shows one.
- Whether changes inside a long gap hide a second change in the same municipality.
- Votebeat and Wisconsin Watch reported 13 new Marathon County clerks since the April 2025 election (as of Feb. 2026). This data shows 8 confirmed changes whose record date is April 28, 2025, plus 2 more dated by Feb. 2026, so 10. The likely gap: two clerks in one gap show as one change, one February 2026 entry (Hatley) has a new last name with the same first and middle name and is treated as the same person, and cross-county municipalities filed under other counties are not in Marathon's list. None of that was confirmed against the county clerk's list.
