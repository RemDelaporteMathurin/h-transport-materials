"""Builds the static HTM site (GitHub Pages) from the YAML records.

Usage::

    python pages/build.py --out _site [--branch NAME] [--commit SHA] [--releases DIR]

Writes:
    index.html                  the explorer (pages/template.html with the data inlined)
    records/<id>/index.html     one page per record, with schema.org metadata
    records/<id>/record.json    the record with its source and material (record-file schema)
    htm-data.json               the database the site shows
    data/<version>/htm-data.json   each database release found in DIR, unchanged
    data/latest/htm-data.json      the newest of them
    data/dev/htm-data.json         data/ as it is on the branch built, not released
    data/dev/explorer.json         the same, in the explorer's compact form (loaded on demand)
    data/versions.json             the list of releases
    data/dashboard.json            what the Svelte dashboard (dashboard/) needs besides the database
    data/prefill.json              texts that prefill the contribution forms, per record
    data/dev/prefill.json          the same for the development build
    schema/*.schema.json        JSON Schemas (data/ files and compiled files)

DIR holds the htm-data-<version>.json files attached to the database releases
(pages.yml downloads them): the site serves the released files themselves, it
does not compile them again.

The site shows the latest database release (decided on 15 December 2026):
the explorer, the record pages and htm-data.json come from it. Without
--releases, or before the first release, it shows the development build.
The explorer marks the records that differ on the branch built and can
switch to it: it then loads data/dev/explorer.json.

Needs the build extra (pydantic, pyyaml), not the rest of the library.
"""

import argparse
import html
import json
import math
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from h_transport_materials.records import build, contribute, report, schema  # noqa: E402

REPO = "https://github.com/IAEA-NDS/h-transport-materials"

CLASSES = {
    "diffusivity": "Diffusivity",
    "solubility": "Solubility",
    "permeability": "Permeability",
    "recombination_coeff": "RecombinationCoeff",
    "dissociation_coeff": "DissociationCoeff",
}
UNITS = {
    ("diffusivity", None): "m²/s",
    ("solubility", "sieverts"): "m⁻³ Pa⁻⁰·⁵",
    ("solubility", "henry"): "m⁻³ Pa⁻¹",
    ("permeability", "sieverts"): "m⁻¹ s⁻¹ Pa⁻⁰·⁵",
    ("permeability", "henry"): "m⁻¹ s⁻¹ Pa⁻¹",
    ("recombination_coeff", None): "m⁴/s",
    ("dissociation_coeff", None): "m⁻² s⁻¹ Pa⁻¹",
}
LAWS = {"sieverts": "sievert", "henry": "henry", None: None}

# How the dashboard presents the properties, in the order of its menus.
# "python" is the group of the package holding these records (htm.diffusivities)
PROPERTIES = [
    {"id": "diffusivity", "label": "Diffusivity", "symbol": "D", "subscript": "", "python": "diffusivities"},
    {"id": "solubility", "label": "Solubility", "symbol": "S", "subscript": "", "python": "solubilities"},
    {"id": "permeability", "label": "Permeability", "symbol": "Φ", "subscript": "", "python": "permeabilities"},
    {"id": "recombination_coeff", "label": "Recombination", "symbol": "K", "subscript": "r",
     "python": "recombination_coeffs"},
    {"id": "dissociation_coeff", "label": "Dissociation", "symbol": "K", "subscript": "d",
     "python": "dissociation_coeffs"},
]
LAW_LABELS = {"sieverts": "Sieverts", "henry": "Henry"}

# Names shown for the materials whose registry name is only an identifier. The
# others are shown as their id, with a capital and without underscores
MATERIAL_NAMES = {
    "316l_steel": "316L steel", "304_steel": "304 steel", "series_300_steel": "300-series steel",
    "rafm_steel": "RAFM steel", "eurofer_97": "EUROFER97", "lipb": "Pb-17Li", "li50pb50": "Li50Pb50",
    "flibe": "FLiBe", "flinak": "FLiNaK", "cucrzr": "CuCrZr", "pdag": "PdAg", "v4cr4ti": "V-4Cr-4Ti",
    "tzm": "TZM", "sic": "SiC", "apmt": "Kanthal APMT", "fe22cr5al": "Fe-22Cr-5Al", "60pd40cu": "Pd-40Cu",
    "pd52cu": "Pd-52Cu", "hastelloy_x": "Hastelloy X", "hastelloy_n": "Hastelloy N",
    "inconel_600": "Inconel 600", "inconel_625": "Inconel 625", "inconel_750": "Inconel 750",
    "nimonic_80a": "Nimonic 80A", "incoloy_800": "Incoloy 800", "t35y": "T35Y", "t54y": "T54Y",
    "oxidized_1605": "1605 (oxidised)", "thermacore": "Thermacore", "thermacore_oxidized": "Thermacore (oxidised)",
}
MATERIAL_GROUPS = ["Pure metals", "Steels", "Alloys", "Liquid metals", "Molten salts", "Ceramics and carbon"]


def _people(source):
    people = source.get("authors") or source.get("editors") or []
    names = [p["family"] for p in people]
    return names, "; ".join(names[:4]) + (" et al." if len(names) > 4 else "")


def compact(db):
    """One small dict per record, with the fields the explorer uses"""
    materials = {m["id"]: m for m in db["materials"]}
    sources = {s["key"]: s for s in db["sources"]}
    out = []
    for r in db["records"]:
        n = r["normalized"]
        src = sources[r["source"]["key"]]
        names, authors = _people(src)
        if n["selected"] == "constant":
            T = n["temperature"]["value"]
            A, E, T_range = n["value"]["value"], 0.0, [T, T]
        else:
            A, E = n["pre_exp"]["value"], n["act_energy"]["value"]
            T_range = n["range"]["value"] if n.get("range") else None
        sample = r.get("sample") or {}
        entry = {
            "id": r["id"],
            "file": r["id"].removeprefix("htm:"),
            "t": CLASSES[r["property"]],
            "m": r["material"],
            "fam": materials[r["material"]].get("families", []),
            "a": names[0].lower() if names else "",
            "y": src["year"],
            "iso": r["isotope"],
            "A": A,
            "E": E,
            "u": UNITS[(r["property"], r.get("law"))],
            "law": LAWS[r.get("law")],
            "r": T_range,
            "doi": r["source"].get("doi") or src.get("doi"),
            "src": src["key"],
            "title": src["title"],
            "journal": src.get("journal"),
            "authors": authors,
            "loc": r["source"].get("location"),
            "note": r.get("note"),
            "method": r.get("method"),
            "sample": sample.get("form") or sample.get("surface"),
            "rep": r["reported"],
            "tr": r.get("transformations") or [],
            "asm": r.get("htm_assumptions") or [],
            "status": r["curation"]["status"],
            "flags": r["curation"].get("flags") or [],
            "sel": n["selected"],
            # issue form fields prefilled by "Add a record from this paper" and "Propose a change"
            "pn": contribute.prefill_new(r),
            "pc": contribute.prefill_change(r),
        }
        if "points" in n:
            # some point files keep the legacy nan,nan padding rows; the
            # browser's JSON.parse rejects NaN, so they are left out here
            pairs = [(T, y) for T, y in zip(n["points"]["T"]["value"], n["points"]["y"]["value"])
                     if math.isfinite(T) and math.isfinite(y)]
            entry["dT"] = [round(T, 3) for T, _ in pairs]
            entry["dy"] = [float(f"{y:.5g}") for _, y in pairs]
        if "fit_discrepancy" in n:
            entry["fd"] = n["fit_discrepancy"]["max_relative"]
        out.append({k: v for k, v in entry.items() if v is not None})
    return out


def material_name(material_id):
    """The name shown for a material, e.g. EUROFER97 for eurofer_97"""
    plain = material_id.replace("_", " ")
    return MATERIAL_NAMES.get(material_id, plain[:1].upper() + plain[1:])


def material_group(families):
    """The menu a material is listed in (one of MATERIAL_GROUPS), from its families"""
    families = set(families)
    if "molten salt" in families:
        return "Molten salts"
    if "liquid metal" in families and "pure metal" not in families:
        return "Liquid metals"
    if families & {"ceramic", "compound", "carbon"}:
        return "Ceramics and carbon"
    if "pure metal" in families:
        return "Pure metals"
    if "steel" in families:
        return "Steels"
    return "Alloys"


def counts(db):
    """Size of a compiled database: what its records use, not what the registries hold"""
    records = db["records"]
    tally = lambda values: dict(sorted(Counter(values).items()))  # noqa: E731
    return {
        "records": len(records),
        "materials": len({r["material"] for r in records}),
        "sources": len({r["source"]["key"] for r in records}),
        "with_points": sum("points" in r["normalized"] for r in records),
        "status": tally(r["curation"]["status"] for r in records),
        "property": tally(r["property"] for r in records),
    }


def dashboard_data(shown, ref, dev, dev_ref, released, site):
    """What the dashboard needs and the compiled databases do not hold

    Args:
        shown (dict): the compiled database the site shows by default
        ref (str): git ref of its YAML files
        dev (dict): the compiled database of the branch built
        dev_ref (str): that branch
        released (dict): version -> compiled database, oldest first
        site (str): the branch and commit the site is built from
    """
    difference = None
    if released:
        d = report.diff(shown, dev)
        difference = {
            "version": dev["data_version"],
            "ref": dev_ref,
            "added": [r["id"] for r in d["added"]],
            "changed": [after["id"] for _, after in d["changed"]],
            "removed": [r["id"] for r in d["removed"]],
        }
    materials = {m["id"]: m for db in (shown, dev) for m in db["materials"]}
    return {
        "site": site,
        "repository": REPO,
        "shown": {"version": str(shown["data_version"]), "ref": ref, "counts": counts(shown)},
        "dev": difference,
        "versions": [{"version": v, "counts": counts(db)} for v, db in released.items()],
        "properties": [
            {
                **p,
                "form_label": next(label for label, id in contribute.PROPERTIES.items() if id == p["id"]),
                # one entry per law, since the law sets the unit; a null law when there is none
                "laws": [
                    {
                        "id": law,
                        "label": LAW_LABELS.get(law),
                        "unit": unit,
                        "form_label": next(label for label, id in contribute.LAWS.items() if id == law),
                    }
                    for (prop, law), unit in UNITS.items()
                    if prop == p["id"]
                ],
            }
            for p in PROPERTIES
        ],
        "material_groups": MATERIAL_GROUPS,
        "materials": {
            i: {"name": material_name(i), "group": material_group(m.get("families", []))}
            for i, m in sorted(materials.items())
        },
    }


def prefill(db):
    """Record id -> texts that prefill the two contribution forms from it"""
    return {
        r["id"]: {"new": contribute.prefill_new(r), "change": contribute.prefill_change(r)}
        for r in db["records"]
    }


def _write_json(path, content):
    """Compact strict JSON: a NaN fails the build, since browsers reject it"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(content, separators=(",", ":"), ensure_ascii=False, allow_nan=False), encoding="utf-8"
    )


def _without_nan_points(record):
    """The record without the nan,nan padding rows that database 2026.1 kept
    in its data points: NaN is not valid JSON"""
    points = record.get("normalized", {}).get("points")
    if not points:
        return record
    pairs = [(T, y) for T, y in zip(points["T"]["value"], points["y"]["value"])
             if math.isfinite(T) and math.isfinite(y)]
    if len(pairs) == len(points["T"]["value"]):
        return record
    points = {"T": {**points["T"], "value": [T for T, _ in pairs]}, "y": {**points["y"], "value": [y for _, y in pairs]}}
    return {**record, "normalized": {**record["normalized"], "points": points}}


def record_file(db, record):
    """One record as a standalone JSON document, with its source and its material"""
    record = _without_nan_points(record)
    source = next(s for s in db["sources"] if s["key"] == record["source"]["key"])
    material = next(m for m in db["materials"] if m["id"] == record["material"])
    return {
        "schema_version": db["schema_version"],
        "data_version": db["data_version"],
        "record": record,
        "source": source,
        "material": material,
    }


RELEASE_VERSION = re.compile(r"^(\d{4})\.(\d+)$")


def add_releases(out, folder):
    """Copies the released databases found in folder to out/data/<version>/

    Returns the versions, oldest first (none when folder is None), and the
    text of the latest one. A file whose data_version is not a release version
    (YYYY.N) is an error: only released files belong there.
    """
    found = {}
    for path in sorted(Path(folder).glob("*.json")) if folder else []:
        text = path.read_text(encoding="utf-8")
        db = json.loads(text)
        version = str(db.get("data_version"))
        match = RELEASE_VERSION.match(version)
        if not match:
            raise SystemExit(f"{path}: data_version {version!r} is not a database release (YYYY.N)")
        if version in found:
            raise SystemExit(f"{path}: database release {version} found twice")
        found[version] = (tuple(int(g) for g in match.groups()), text, db)
    versions = sorted(found, key=lambda v: found[v][0])
    for version in versions:
        target = out / "data" / version
        target.mkdir(parents=True, exist_ok=True)
        (target / "htm-data.json").write_text(found[version][1], encoding="utf-8")
    index = {
        "latest": versions[-1] if versions else None,
        "versions": [
            {
                "version": v,
                "url": f"data/{v}/htm-data.json",
                "schema_version": found[v][2].get("schema_version"),
                "records": len(found[v][2].get("records", [])),
            }
            for v in versions
        ],
    }
    (out / "data").mkdir(parents=True, exist_ok=True)
    (out / "data" / "versions.json").write_text(json.dumps(index, indent=1), encoding="utf-8")
    if versions:
        (out / "data" / "latest").mkdir(exist_ok=True)
        (out / "data" / "latest" / "htm-data.json").write_text(found[versions[-1]][1], encoding="utf-8")
    return versions, (found[versions[-1]][1] if versions else None)


def _git(*args):
    try:
        return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def record_page(rec, raw, branch):
    """A small static page per record: the citable URL, with schema.org metadata"""
    e = html.escape
    jsonld = {
        "@context": "https://schema.org",
        "@type": "Dataset",
        "identifier": rec["id"],
        "name": f"{rec['t']} of hydrogen ({rec['iso']}) in {rec['m']}, {rec['a'].capitalize()} {rec['y']}",
        "description": f"{rec['t']} record of H-Transport Materials, as published in {rec['title']}",
        "isBasedOn": f"https://doi.org/{rec['doi']}" if rec.get("doi") else None,
        "license": "https://creativecommons.org/licenses/by/4.0/",
        "url": f"{REPO}/blob/{branch}/data/records/{rec['file']}.yaml",
    }
    jsonld = {k: v for k, v in jsonld.items() if v is not None}
    body = json.dumps(raw, indent=1, ensure_ascii=False)
    flags = "".join(f"<li>{e(f)}</li>" for f in rec.get("flags", []))
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(rec['id'])} | H-Transport Materials</title>
<meta name="description" content="{e(jsonld['name'])}">
<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>
<style>
:root {{ --bg: #f5f6f8; --fg: #16202c; --muted: #5b6878; --line: #dde2e9; --accent: #1f5fbf; }}
@media (prefers-color-scheme: dark) {{ :root {{ --bg: #0f141b; --fg: #e3e8ef; --muted: #93a0b1; --line: #2a3441; --accent: #7fb0ff; }} }}
body {{ background: var(--bg); color: var(--fg); font: 15px/1.5 system-ui, sans-serif; margin: 0; }}
main {{ max-width: 860px; margin: 0 auto; padding: 24px 16px; }}
a {{ color: var(--accent); }}
.muted {{ color: var(--muted); }}
pre {{ border: 1px solid var(--line); border-radius: 6px; padding: 12px; overflow-x: auto; font-size: 12.5px; }}
code {{ font-family: ui-monospace, Menlo, monospace; }}
</style>
</head>
<body>
<main>
<p><a href="../../#{e(rec['id'])}">Open in the explorer</a> · <a href="record.json" download="{e(rec['file'])}.json">Download as JSON</a> · <a href="{e(jsonld['url'])}">YAML on GitHub</a> · <a href="../../docs/">Documentation</a></p>
<h1>{e(rec['a'].capitalize())} {rec['y']}: {e(rec['t'])}, {e(rec['m'])}, {e(rec['iso'])}</h1>
<p><code>{e(rec['id'])}</code> · status: <b>{e(rec['status'])}</b></p>
<p>{e(rec['title'])}{'. ' + e(rec['journal']) if rec.get('journal') else ''}. {e(rec['authors'])}.
{f'<a href="https://doi.org/{e(rec["doi"])}">doi:{e(rec["doi"])}</a>' if rec.get('doi') else ''}</p>
{f'<p class="muted">Note: {e(rec["note"])}</p>' if rec.get('note') else ''}
{f'<h2>Open questions</h2><ul>{flags}</ul>' if flags else ''}
<h2>Record</h2>
<p class="muted">As published (<code>reported</code>), what HTM did (<code>transformations</code>),
and the normalised values.</p>
<pre><code>{e(body)}</code></pre>
</main>
</body>
</html>
"""


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=Path("_site"))
    parser.add_argument("--data", type=Path, default=build.DATA_DIR)
    parser.add_argument("--branch", default=None)
    parser.add_argument("--commit", default=None)
    parser.add_argument("--releases", type=Path, default=None,
                        help="folder of htm-data-<version>.json files attached to the database releases")
    args = parser.parse_args(argv)

    branch = args.branch or _git("rev-parse", "--abbrev-ref", "HEAD")
    commit = (args.commit or _git("rev-parse", "HEAD"))[:7]
    dev = build.build(args.data, data_version=f"{branch}@{commit}")
    args.out.mkdir(parents=True, exist_ok=True)
    versions, latest = add_releases(args.out, args.releases)
    (args.out / "data" / "dev").mkdir(parents=True, exist_ok=True)
    (args.out / "data" / "dev" / "htm-data.json").write_text(
        json.dumps(dev, ensure_ascii=False, allow_nan=False), encoding="utf-8"
    )

    # the site shows the latest release; its YAML links point to the release tag
    meta_dev = None
    if latest is not None:
        db, shown, ref = json.loads(latest), latest, f"data-{versions[-1]}"
        # what the branch holds that the release does not: marked in the
        # explorer, which can switch to the development build
        d = report.diff(db, dev)
        meta_dev = {
            "version": dev["data_version"],
            "ref": branch,
            "url": "data/dev/explorer.json",
            "added": [r["id"] for r in d["added"]],
            "changed": [after["id"] for _, after in d["changed"]],
            "removed": [r["id"] for r in d["removed"]],
        }
    else:
        db, shown, ref = dev, json.dumps(dev, ensure_ascii=False, allow_nan=False), branch
    records = compact(db)
    meta = {"version": str(db["data_version"]), "ref": ref, "dev": meta_dev}
    (args.out / "data" / "dev" / "explorer.json").write_text(
        json.dumps({"version": dev["data_version"], "ref": branch, "records": compact(dev)},
                   separators=(",", ":"), ensure_ascii=False, allow_nan=False),
        encoding="utf-8",
    )

    # allow_nan=False: a NaN or Infinity would stop the page's JSON.parse and
    # leave it blank, so fail the build instead
    payload = json.dumps(records, separators=(",", ":"), ensure_ascii=False, allow_nan=False).replace("</", "<\\/")
    page = (HERE / "template.html").read_text(encoding="utf-8")
    # labels of the new-record form, for the "Contribute a record" button
    form = {
        "property": {CLASSES[p]: label for label, p in contribute.PROPERTIES.items()},
        "law": {LAWS[law]: label for label, law in contribute.LAWS.items()},
    }
    form_json = json.dumps(form, ensure_ascii=False).replace("</", "<\\/")
    meta_json = json.dumps(meta, ensure_ascii=False).replace("</", "<\\/")
    for key, value in (("__DB__", payload), ("__FORM__", form_json), ("__META__", meta_json),
                       ("__SITE__", f"{branch}@{commit}"), ("__VERSION__", str(db["data_version"]))):
        page = page.replace(key, value)
    (args.out / "index.html").write_text(page, encoding="utf-8")

    released = {
        v: json.loads((args.out / "data" / v / "htm-data.json").read_text(encoding="utf-8")) for v in versions
    }
    _write_json(args.out / "data" / "dashboard.json",
                dashboard_data(db, ref, dev, branch, released, f"{branch}@{commit}"))
    _write_json(args.out / "data" / "prefill.json", prefill(db))
    _write_json(args.out / "data" / "dev" / "prefill.json", prefill(dev))

    by_id = {r["id"]: r for r in db["records"]}
    for rec in records:
        folder = args.out / "records" / rec["file"]
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "index.html").write_text(record_page(rec, by_id[rec["id"]], ref), encoding="utf-8")
        (folder / "record.json").write_text(
            json.dumps(record_file(db, by_id[rec["id"]]), ensure_ascii=False, indent=1, allow_nan=False), encoding="utf-8"
        )

    (args.out / "htm-data.json").write_text(shown, encoding="utf-8")
    (args.out / "schema").mkdir(exist_ok=True)
    for name, s in schema.json_schemas().items():
        (args.out / "schema" / f"{name}.schema.json").write_text(json.dumps(s, indent=1), encoding="utf-8")
    (args.out / ".nojekyll").write_text("", encoding="utf-8")
    print(f"site written to {args.out}: {len(records)} records, index.html {len(page) // 1024} KB,"
          f" database shown: {db['data_version']}, releases: {', '.join(versions) or 'none'}")


if __name__ == "__main__":
    main()
