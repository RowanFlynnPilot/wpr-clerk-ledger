"""Fetch the live WEC municipal clerk directory once and write a snapshot.

    python fetch_directory.py

The file's address is the single line in directory_url.txt. WEC renames the
file at each update ("... Updated M-D-YYYY.pdf") and the page that links to
it sits behind a browser check a script cannot pass, so the address is
updated by hand (see CLAUDE.md). The PDF is parsed in memory and never saved.
"""
import sys
import urllib.request
from pathlib import Path

from clerk_parser import SNAPSHOTS, USER_AGENT, load_snapshots, parse_pdf, save_snapshot


def main():
    url = Path(__file__).with_name("directory_url.txt").read_text(encoding="utf-8").strip()
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as r:  # raises on any non-200
        data = r.read()
    if not data.startswith(b"%PDF"):
        raise SystemExit(f"{url} did not return a PDF")
    parsed = parse_pdf(data)

    # A report date already on file was checked when it was first written.
    on_file = (SNAPSHOTS / f"{parsed['date']}.json").exists()
    prior = [s for s in load_snapshots() if s["date"] < parsed["date"]]
    if not on_file and prior and prior[-1]["count"] != len(parsed["municipalities"]):
        old = {m["key"] for m in prior[-1]["municipalities"]}
        new = {m["key"] for m in parsed["municipalities"]}
        raise SystemExit(
            f"Municipality count changed: {prior[-1]['count']} on {prior[-1]['date']}, "
            f"{len(new)} on {parsed['date']}. Added {sorted(new - old)}, removed {sorted(old - new)}. "
            "Nothing written. Check the directory, then record the change in CLAUDE.md "
            "and add the snapshot with: python fetch_directory.py --count-reviewed"
        ) if "--count-reviewed" not in sys.argv else None
    path, written = save_snapshot(parsed, url)
    print(f"{path.name}: {len(parsed['municipalities'])} municipalities, {'written' if written else 'already on file'}")


if __name__ == "__main__":
    main()
