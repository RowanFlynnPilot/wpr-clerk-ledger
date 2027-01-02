"""Walk consecutive snapshots, write events.json and docs/review-queue.md,
then build the public data the widget reads.

    python diff_snapshots.py

Rule, no fuzzy matching. Names are compared on first and last word after
dropping punctuation and a trailing JR/SR/II/III/IV:
  first and last both differ            -> confirmed
  first same, last differs              -> needs_review
  last same, first differs              -> needs_review
  first and last same (middle differs)  -> no event
needs_review events are excluded from every count until reviews.json settles
them as "confirmed" or "same_person". Former clerk names stay
in events.json and the review queue; nothing under public/ carries them.
"""
import json
import re
import shutil
from pathlib import Path

from clerk_parser import load_snapshots

ROOT = Path(__file__).parent
PUBLIC = ROOT / "public" / "data"
DIRECTORY_PAGE = "https://elections.wi.gov/clerks/directory"
SUFFIXES = {"JR", "SR", "II", "III", "IV"}
LOWER_WORDS = {"DU", "OF", "THE"}


def first_last(name):
    words = re.sub(r"[.,()]", " ", name).split()
    while len(words) > 2 and words[-1] in SUFFIXES:
        words.pop()
    if len(words) < 2:
        raise ValueError(f"Clerk name has fewer than two words: {name!r}")
    return words[0], words[-1]


# Names the directory's capitals cannot be title-cased into.
PLACE_SPELLING = {"DEFOREST": "DeForest", "LAND O- LAKES": "Land O'Lakes"}


def place_case(text):
    """MARATHON -> Marathon, FOND DU LAC -> Fond du Lac, MCMILLAN -> McMillan. Place names only."""
    if text in PLACE_SPELLING:
        return PLACE_SPELLING[text]
    words = []
    for i, w in enumerate(text.split()):
        if i and w in LOWER_WORDS:
            words.append(w.lower())
        elif re.fullmatch(r"MC[A-Z]{2,}", w):
            words.append("Mc" + w[2:].capitalize())
        else:
            words.append("-".join(p.capitalize() for p in w.split("-")))
    return " ".join(words)


def slug(county):
    return county.lower().replace(".", "").replace(" ", "-")


def find_events(snaps):
    events = []
    for old, new in zip(snaps, snaps[1:]):
        before = {m["key"]: m for m in old["municipalities"]}
        for m in new["municipalities"]:
            was = before.get(m["key"])
            if was is None or was["clerk"] == m["clerk"]:
                continue
            (f0, l0), (f1, l1) = first_last(was["clerk"]), first_last(m["clerk"])
            if f0 == f1 and l0 == l1:
                continue
            events.append({
                "key": m["key"], "after": old["date"], "by": new["date"],
                "old": was["clerk"], "new": m["clerk"],
                "status": "confirmed" if f0 != f1 and l0 != l1 else "needs_review",
            })
    return events


def main():
    snaps = load_snapshots()
    if not snaps:
        raise SystemExit("No snapshots.")
    events = find_events(snaps)

    # Decisions from a person who went through the queue (reviews.json):
    # "confirmed" counts as a change, "same_person" is not one. A decision
    # that matches no held event is an error.
    held = {(e["key"], e["by"]): e for e in events if e["status"] == "needs_review"}
    for r in json.loads((ROOT / "reviews.json").read_text(encoding="utf-8")):
        if r["decision"] not in ("confirmed", "same_person"):
            raise SystemExit(f"reviews.json: unknown decision {r['decision']!r}")
        e = held.pop((r["key"], r["by"]), None)
        if e is None:
            raise SystemExit(f"reviews.json: no held event for {r['key']} by {r['by']}")
        e["status"], e["review"] = r["decision"], r["reason"]
    (ROOT / "events.json").write_text(json.dumps(events, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    latest = snaps[-1]
    current = {m["key"]: m for m in latest["municipalities"]}
    first_seen = {}
    for s in snaps:
        for m in s["municipalities"]:
            first_seen.setdefault(m["key"], s["date"])

    review = [e for e in events if e["status"] == "needs_review"]
    lines = ["# Review queue", "",
             "Name differences the rule does not treat as a confirmed clerk change: only the first "
             "name or only the last name differs. They are excluded from every count until someone "
             "checks them. Written by diff_snapshots.py.", "",
             f"{len(review)} events.", "",
             "| HINDI | Municipality | County | After | By | Earlier name | Later name |", "|---|---|---|---|---|---|---|"]
    names = {m["key"]: m for s in snaps for m in s["municipalities"]}
    def table_row(e, extra=""):
        m = names[e["key"]]
        return (f"| {e['key']} | {m['type']} of {place_case(m['municipality'])} | {place_case(m['county'])} "
                f"| {e['after']} | {e['by']} | {e['old']} | {e['new']} |{extra}")

    lines += [table_row(e) for e in review]
    decided = [e for e in events if "review" in e]
    lines += ["", "## Decided", "",
              f"{len(decided)} events settled in reviews.json. \"confirmed\" counts as a clerk change; "
              "\"same_person\" does not.", "",
              "| HINDI | Municipality | County | After | By | Earlier name | Later name | Decision | Basis |",
              "|---|---|---|---|---|---|---|---|---|"]
    lines += [table_row(e, f" {e['status']} | {e['review']} |") for e in decided]
    (ROOT / "docs" / "review-queue.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # ---- public data: current roster plus dated changes, no former names ----
    if PUBLIC.exists():
        shutil.rmtree(PUBLIC)
    (PUBLIC / "counties").mkdir(parents=True)
    by_county = {}
    for m in latest["municipalities"]:
        mine = [e for e in events if e["key"] == m["key"]]
        by_county.setdefault(m["county"], []).append({
            "key": m["key"],
            "municipality": place_case(m["municipality"]),
            "type": m["type"],
            "multi_county": m["multi_county"],
            "clerk": m["clerk"],
            "title": m["title"].capitalize(),
            "last_update": m["last_update"],
            "first_seen": first_seen[m["key"]],
            "changes": [{"after": e["after"], "by": e["by"]} for e in mine if e["status"] == "confirmed"],
            "pending_review": sum(e["status"] == "needs_review" for e in mine),
        })
    counties, places = [], []
    for county in sorted(by_county):
        rows = sorted(by_county[county], key=lambda r: (r["municipality"], r["type"]))
        changed = sum(bool(r["changes"]) for r in rows)
        counties.append({
            "county": place_case(county), "slug": slug(county), "municipalities": len(rows),
            "confirmed_changes": sum(len(r["changes"]) for r in rows),
            "municipalities_with_change": changed,
            "share_with_change": round(changed / len(rows), 4),
            "pending_review": sum(r["pending_review"] for r in rows),
        })
        places += [[r["key"], r["type"], r["municipality"], slug(county)] for r in rows]
        (PUBLIC / "counties" / f"{slug(county)}.json").write_text(json.dumps({
            "county": place_case(county), "slug": slug(county), "municipalities": rows,
        }, ensure_ascii=False) + "\n", encoding="utf-8")
    index = {
        "source": DIRECTORY_PAGE,
        "snapshots": [s["date"] for s in snaps],
        "municipalities": latest["count"],
        "confirmed_changes": sum(c["confirmed_changes"] for c in counties),
        "municipalities_with_change": sum(c["municipalities_with_change"] for c in counties),
        "pending_review": sum(c["pending_review"] for c in counties),
        "counties": counties,
        "places": places,
    }
    (PUBLIC / "index.json").write_text(json.dumps(index, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(snaps)} snapshots, {len(events)} events: "
          f"{sum(e['status'] == 'confirmed' for e in events)} confirmed, {len(review)} needs_review, "
          f"{sum(e['status'] == 'same_person' for e in events)} same_person. "
          f"On the current roster: {index['confirmed_changes']} confirmed changes in "
          f"{index['municipalities_with_change']} of {index['municipalities']} municipalities.")


if __name__ == "__main__":
    main()
