"""Backfill one snapshot per quarter from Internet Archive captures of the
WEC municipal clerk PDF, 2020 to now, through the same parser as the live
file. One request per second. A capture the parser cannot read is logged in
docs/backfill-log.md and the quarter is left empty; there is no second parser.

    python backfill_history.py
"""
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

from clerk_parser import USER_AGENT, ParseError, parse_pdf, save_snapshot

# The three folders WEC has published the file under since 2020.
PREFIXES = [
    "elections.wi.gov/sites/elections.wi.gov/files/",
    "elections.wi.gov/sites/elections/files/",
    "elections.wi.gov/sites/default/files/documents/",
]
FILE = re.compile(r"/WI%20Municipal%20Clerks%20(?:No%20Emails%20)?Updated%20(\d{1,2})-(\d{1,2})-(\d{2}|\d{4})(?:_\d)?\.pdf$")
LOG = Path(__file__).parent / "docs" / "backfill-log.md"


def get(url):
    time.sleep(1)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=180) as r:
        return r.read()


def captures():
    found = {}  # (file date, url) -> earliest capture timestamp
    for prefix in PREFIXES:
        q = urllib.parse.urlencode([
            ("url", prefix), ("matchType", "prefix"), ("from", "2020"), ("output", "json"),
            ("fl", "timestamp,original"), ("filter", "statuscode:200"),
            ("filter", "mimetype:application/pdf"), ("filter", "urlkey:.*wi%20municipal%20clerks.*updated.*"),
        ])
        rows = json.loads(get("https://web.archive.org/cdx/search/cdx?" + q))
        for ts, original in rows[1:]:
            m = FILE.search(original)
            if not m:
                raise SystemExit(f"Capture name not understood: {original}")
            year = int(m.group(3)) + (2000 if len(m.group(3)) == 2 else 0)
            key = (f"{year:04d}-{int(m.group(1)):02d}-{int(m.group(2)):02d}", original.split("://", 1)[1])
            found[key] = min(ts, found.get(key, ts))
    return sorted((date, ts, url) for (date, url), ts in found.items())


def main():
    caps = captures()
    if not caps:
        raise SystemExit("No captures found.")
    per_quarter = {}
    for date, ts, url in caps:  # earliest file of each quarter
        per_quarter.setdefault((date[:4], (int(date[5:7]) - 1) // 3 + 1), (date, ts, url))
    lines = ["# Backfill log", "",
             "One Internet Archive capture per quarter, earliest file in the quarter. "
             "Written by backfill_history.py.", "",
             "| Quarter | File date | Result |", "|---|---|---|"]
    for (year, q), (date, ts, url) in sorted(per_quarter.items()):
        wayback = f"https://web.archive.org/web/{ts}id_/https://{url}"
        try:
            data = get(wayback)
            if not data.startswith(b"%PDF"):
                raise ParseError("capture is not a PDF")
            parsed = parse_pdf(data)
            path, _ = save_snapshot(parsed, wayback)
            result = f"{path.name}, {len(parsed['municipalities'])} municipalities"
        except (ParseError, OSError) as e:
            result = f"NOT READ: {e}"
        print(year, f"Q{q}", date, result)
        lines.append(f"| {year} Q{q} | {date} | {result} |")
    LOG.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
