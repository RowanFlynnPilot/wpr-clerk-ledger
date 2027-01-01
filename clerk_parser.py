"""Parse the WEC "WI Municipal Clerks" PDF (SSRS report WI_R_ELE_MUNICLRK).

One parser for the live file and for Internet Archive captures. It reads the
PDF from memory and keeps only: HINDI code, municipality, type, county, clerk
name, title and the row's "Last Updated" date. Addresses, phone numbers and
web sites are read past and never returned. Any unexpected shape raises.
"""
import re

import pymupdf

HEADER = ["Municipality", "HINDI", "Clerk Contact Information", "Web Site", "Last Updated"]
COLS = ["muni", "hindi", "contact", "web", "date"]
STAMP = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4}) \d{1,2}:\d{2}:\d{2} [AP]M$")
DATE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")
# The directory writes a few rows as "Village of"; the type is matched in any case.
NAME = re.compile(r"^(TOWN|VILLAGE|CITY) OF (.+?) - (.+?) (COUNTY|COUNTIES)$", re.IGNORECASE)
# Lines allowed directly under the CLERK line in the contact column.
CONTACT_LABEL = re.compile(r"^(DEPUTY CLERK|Municipal Address|Mailing Address|Phone \d|Fax) ?:")


class ParseError(Exception):
    pass


def iso(m):
    return f"{int(m.group(3)):04d}-{int(m.group(1)):02d}-{int(m.group(2)):02d}"


def page_spans(page):
    out = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            for s in line["spans"]:
                text = " ".join(s["text"].split())
                if text:
                    out.append({"x": s["bbox"][0], "y": s["bbox"][1], "bold": "Bold" in s["font"], "text": text})
    return sorted(out, key=lambda s: (s["y"], s["x"]))


def parse_pdf(data):
    """Return {"date": "YYYY-MM-DD", "municipalities": [...]} from PDF bytes."""
    doc = pymupdf.open(stream=data, filetype="pdf")
    report_date = None
    county = None  # bold county heading currently in force
    entries = []

    for page in doc:
        where = f"page {page.number + 1}"
        spans = page_spans(page)
        head = [s for s in spans if s["bold"] and s["text"] in HEADER]
        if [s["text"] for s in sorted(head, key=lambda s: s["x"])] != HEADER:
            raise ParseError(f"{where}: column header is not {HEADER}")
        head_y = head[0]["y"]
        starts = [s["x"] for s in sorted(head, key=lambda s: s["x"])]

        stamps = [STAMP.match(s["text"]) for s in spans if s["y"] < head_y]
        stamps = [m for m in stamps if m]
        if len(stamps) != 1:
            raise ParseError(f"{where}: expected one report timestamp, found {len(stamps)}")
        if report_date not in (None, iso(stamps[0])):
            raise ParseError(f"{where}: report date changes inside the file")
        report_date = iso(stamps[0])

        body = []
        for s in spans:
            if s["y"] <= head_y + 5 or re.match(r"^(Page \d+ of \d+|Printed \d)", s["text"]):
                continue
            col = None
            for name, x in zip(COLS, starts):
                if s["x"] >= x - 3:
                    col = name
            if col is None:
                raise ParseError(f"{where}: text left of the first column: {s['text']!r}")
            body.append({**s, "col": col})

        current = None  # entry whose row is the nearest one above
        after_clerk = False
        for s in body:
            # A new row starts at the y of its HINDI code; the municipality
            # cell on that row sorts first, so look ahead for the row's code.
            row = next((h for h in body if h["col"] == "hindi" and abs(h["y"] - s["y"]) <= 2), None)
            if s["col"] == "muni" and s["bold"]:
                if not s["text"].endswith(" COUNTY"):
                    raise ParseError(f"{where}: bold heading is not a county: {s['text']!r}")
                county = s["text"][: -len(" COUNTY")]
                current = None
                continue
            if row is not None and (current is None or current["_y"] != row["y"]):
                if not re.fullmatch(r"\d{5}", row["text"]):
                    raise ParseError(f"{where}: HINDI is not five digits: {row['text']!r}")
                if county is None:
                    raise ParseError(f"{where}: row {row['text']} before any county heading")
                current = {"key": row["text"], "_y": row["y"], "_county": county, "_name": [],
                           "_clerk": [], "_date": [], "_where": where}
                entries.append(current)
                after_clerk = False
            if s["col"] == "hindi":
                continue
            if s["col"] == "muni":
                if current is None:
                    raise ParseError(f"{where}: municipality text with no row above it: {s['text']!r}")
                current["_name"].append(s["text"])
            elif s["col"] == "date":
                if current is None or abs(s["y"] - current["_y"]) > 2:
                    raise ParseError(f"{where}: date off its row: {s['text']!r}")
                current["_date"].append(s["text"])
            elif s["col"] == "contact":
                if current is not None and abs(s["y"] - current["_y"]) <= 2:
                    current["_clerk"].append(s["text"])
                    after_clerk = True
                    continue
                if s["text"].startswith("CLERK:"):
                    raise ParseError(f"{where}: CLERK line off its row")
                if after_clerk and not CONTACT_LABEL.match(s["text"]):
                    raise ParseError(f"{where}: unexpected line under CLERK for {current['key']} (wrapped name?)")
                after_clerk = False
            # "web" column: read past, never kept.

    if not entries:
        raise ParseError("no municipalities found")

    out, seen, prefix_county = [], set(), {}
    for e in entries:
        k, where = e["key"], f"{e['_where']} HINDI {e['key']}"
        if k in seen:
            raise ParseError(f"{where}: duplicate HINDI")
        seen.add(k)
        m = NAME.match(" ".join(e["_name"]))
        if not m:
            raise ParseError(f"{where}: municipality name not understood: {' '.join(e['_name'])!r}")
        multi = (m.group(3), m.group(4)) == ("MULTIPLE", "COUNTIES")  # exact case on purpose
        # Periods are ignored here: some rows say "ST CROIX COUNTY" under the "ST. CROIX" heading.
        if not multi and (m.group(4).upper() != "COUNTY" or m.group(3).upper().replace(".", "") != e["_county"].replace(".", "")):
            raise ParseError(f"{where}: name says {m.group(3)} {m.group(4)} under heading {e['_county']}")
        if prefix_county.setdefault(k[:2], e["_county"]) != e["_county"]:
            raise ParseError(f"{where}: HINDI prefix {k[:2]} is used by {prefix_county[k[:2]]} and {e['_county']}")
        if len(e["_clerk"]) != 1 or not e["_clerk"][0].startswith("CLERK:"):
            raise ParseError(f"{where}: expected one CLERK line, got {e['_clerk']!r}")
        clerk = e["_clerk"][0][len("CLERK:"):].strip()
        if not clerk:
            raise ParseError(f"{where}: CLERK line has no name")
        if len(e["_date"]) != 1 or not DATE.match(e["_date"][0]):
            raise ParseError(f"{where}: expected one Last Updated date, got {e['_date']!r}")
        out.append({
            "key": k,
            "municipality": m.group(2).upper(),
            "type": m.group(1).capitalize(),
            "county": e["_county"],
            "multi_county": multi,
            "clerk": clerk,
            "title": "CLERK",
            "last_update": iso(DATE.match(e["_date"][0])),
        })
    out.sort(key=lambda r: r["key"])
    return {"date": report_date, "municipalities": out}


# ---- snapshots -------------------------------------------------------------
import json
from pathlib import Path

SNAPSHOTS = Path(__file__).parent / "snapshots"
USER_AGENT = "wpr-clerk-ledger/1.0 (Wausau Pilot & Review; github.com/RowanFlynnPilot/wpr-clerk-ledger)"


def load_snapshots():
    """All snapshots, oldest first."""
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(SNAPSHOTS.glob("*.json"))]


def save_snapshot(parsed, source):
    """Write snapshots/<report date>.json. Returns (path, written?)."""
    snap = {"date": parsed["date"], "source": source, "count": len(parsed["municipalities"]),
            "municipalities": parsed["municipalities"]}
    path = SNAPSHOTS / f"{snap['date']}.json"
    text = json.dumps(snap, indent=1, ensure_ascii=False) + "\n"
    if path.exists():
        old = json.loads(path.read_text(encoding="utf-8"))
        if old["municipalities"] != snap["municipalities"]:
            raise ParseError(f"{path.name} already exists with different contents")
        return path, False
    path.write_text(text, encoding="utf-8")
    return path, True
