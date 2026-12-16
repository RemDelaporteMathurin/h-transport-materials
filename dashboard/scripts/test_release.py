"""Writes a made-up database release, for the browser tests of the dashboard

The switch between a release and main can then be tested whatever the state of
the database. The release is the development build less one record, with one
changed and one that main no longer has. It is never published.

    python dashboard/scripts/test_release.py _site <folder>
    python pages/build.py --out _site --releases <folder>
"""
import json
import sys
from pathlib import Path

VERSION = "2000.1"
NAMED = "htm:W-D-H-frauenfelder1969"  # the tests look for this one by name


def main(site, folder):
    db = json.loads((Path(site) / "data" / "dev" / "htm-data.json").read_text(encoding="utf-8"))
    added, changed, removed = [r for r in db["records"] if r["id"] != NAMED][:3]
    db["data_version"] = VERSION
    db["records"].remove(added)
    changed["note"] = "Changed for the tests."
    db["records"].append({**removed, "id": f"{removed['id']}-removed"})
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"htm-data-{VERSION}.json").write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:])
