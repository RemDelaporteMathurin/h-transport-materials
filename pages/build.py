"""Builds the data of the HTM site (GitHub Pages) from the YAML records.

The pages are the dashboard (dashboard/, SvelteKit): it reads the files written
here, and "npm run build" adds its pages next to them.

Usage::

    python pages/build.py --out _site [--branch NAME] [--commit SHA] [--releases DIR]

Writes:
    records/<id>/record.json    the record with its source and material (record-file schema)
    htm-data.json               the database the site shows
    data/<version>/htm-data.json   each database release found in DIR, unchanged
    data/latest/htm-data.json      the newest of them
    data/dev/htm-data.json         data/ as it is on the branch built, not released
    data/versions.json             the list of releases
    data/dashboard.json            what the dashboard needs besides the database
    data/prefill.json              texts that prefill the contribution forms, per record
    data/dev/prefill.json          the same for the development build
    data/contribute.json           the new-record form and units, for the contribution wizard
    schema/*.schema.json        JSON Schemas (data/ files and compiled files)

DIR holds the htm-data-<version>.json files attached to the database releases
(pages.yml downloads them): the site serves the released files themselves, it
does not compile them again.

The site shows the latest database release (decided on 15 December 2026):
the explorer, the record pages and htm-data.json come from it. Without
--releases, or before the first release, it shows the development build.
The explorer marks the records that differ on the branch built and can
switch to it: it then loads data/dev/htm-data.json.

Needs the build extra (pydantic, pyyaml), not the rest of the library.
"""

import argparse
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
from h_transport_materials.records.loader import deprecation  # noqa: E402

REPO = "https://github.com/IAEA-NDS/h-transport-materials"

UNITS = {
    ("diffusivity", None): "m²/s",
    ("solubility", "sieverts"): "m⁻³ Pa⁻⁰·⁵",
    ("solubility", "henry"): "m⁻³ Pa⁻¹",
    ("permeability", "sieverts"): "m⁻¹ s⁻¹ Pa⁻⁰·⁵",
    ("permeability", "henry"): "m⁻¹ s⁻¹ Pa⁻¹",
    ("recombination_coeff", None): "m⁴/s",
    ("dissociation_coeff", None): "m⁻² s⁻¹ Pa⁻¹",
}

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

# The units a reader's own data can be given in, to draw it on the plot: the
# first is the unit of the plot. The dashboard multiplies by the factor pint gives
INPUT_UNITS = {
    ("diffusivity", None): [("m²/s", "m**2/s"), ("cm²/s", "cm**2/s"), ("mm²/s", "mm**2/s")],
    ("solubility", "sieverts"): [
        ("m⁻³ Pa⁻⁰·⁵", "particle/m**3/Pa**0.5"),
        ("mol m⁻³ Pa⁻⁰·⁵", "mol/m**3/Pa**0.5"),
        ("mol m⁻³ MPa⁻⁰·⁵", "mol/m**3/MPa**0.5"),
    ],
    ("solubility", "henry"): [("m⁻³ Pa⁻¹", "particle/m**3/Pa"), ("mol m⁻³ Pa⁻¹", "mol/m**3/Pa")],
    ("permeability", "sieverts"): [
        ("m⁻¹ s⁻¹ Pa⁻⁰·⁵", "particle/m/s/Pa**0.5"),
        ("mol m⁻¹ s⁻¹ Pa⁻⁰·⁵", "mol/m/s/Pa**0.5"),
        ("mol m⁻¹ s⁻¹ MPa⁻⁰·⁵", "mol/m/s/MPa**0.5"),
    ],
    ("permeability", "henry"): [("m⁻¹ s⁻¹ Pa⁻¹", "particle/m/s/Pa"), ("mol m⁻¹ s⁻¹ Pa⁻¹", "mol/m/s/Pa")],
    ("recombination_coeff", None): [
        ("m⁴/s", "m**4/s/particle"),
        ("cm⁴/s", "cm**4/s/particle"),
        ("m⁴ mol⁻¹ s⁻¹", "m**4/mol/s"),
    ],
    ("dissociation_coeff", None): [("m⁻² s⁻¹ Pa⁻¹", "particle/m**2/s/Pa"), ("mol m⁻² s⁻¹ Pa⁻¹", "mol/m**2/s/Pa")],
}


def input_units(prop, law):
    """Each unit of INPUT_UNITS with the factor to the unit of the database"""
    from h_transport_materials import ureg
    from h_transport_materials.records.units import NORMALIZED_UNITS

    return [
        {"label": label, "factor": ureg.Quantity(1, unit).to(NORMALIZED_UNITS[(prop, law)]).magnitude}
        for label, unit in INPUT_UNITS[(prop, law)]
    ]


# Names shown for the materials whose registry name is only an identifier. The
# others are shown as their id, with a capital and without underscores
MATERIAL_NAMES = {
    "316l_steel": "316L steel", "304_steel": "304 steel", "series_300_steel": "300-series steel",
    "rafm_steel": "RAFM steel", "eurofer_97": "EUROFER97", "ods_eurofer": "ODS-EUROFER", "lipb": "Pb-17Li", "li50pb50": "Li50Pb50",
    "glidcop_al25": "GlidCop Al25",
    "flibe": "FLiBe", "flinak": "FLiNaK", "cucrzr": "CuCrZr", "pdag": "PdAg", "v4cr4ti": "V-4Cr-4Ti",
    "tzm": "TZM", "sic": "SiC", "apmt": "Kanthal APMT", "fe22cr5al": "Fe-22Cr-5Al", "60pd40cu": "Pd-40Cu",
    "pd52cu": "Pd-52Cu", "hastelloy_x": "Hastelloy X", "hastelloy_n": "Hastelloy N",
    "inconel_600": "Inconel 600", "inconel_625": "Inconel 625", "inconel_750": "Inconel 750",
    "nimonic_80a": "Nimonic 80A", "incoloy_800": "Incoloy 800", "t35y": "T35Y", "t54y": "T54Y",
    "oxidized_1605": "1605 (oxidised)", "thermacore": "Thermacore", "thermacore_oxidized": "Thermacore (oxidised)", "din_1_4914": "1.4914 steel",
    "prime_candidate_alloy": "Prime Candidate Alloy",
    "303_steel": "303 steel", "cold_drawn_steel": "Cold-drawn steel",
}
MATERIAL_GROUPS = ["Pure metals", "Steels", "Alloys", "Liquid metals", "Molten salts", "Ceramics and carbon"]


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
    """Size of a compiled database: what its records use, not what the registries
    hold. The deprecated records are counted apart and nowhere else"""
    records = [r for r in db["records"] if not deprecation(r)]
    tally = lambda values: dict(sorted(Counter(values).items()))  # noqa: E731
    return {
        "records": len(records),
        "deprecated": len(db["records"]) - len(records),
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
            # the last bar of the size of the database per version, on the statistics page
            "counts": counts(dev),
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
                        "input_units": input_units(prop, law),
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


# Units the contribution wizard offers, as papers print them and the issue form
# suggests: the wizard converts them for its preview, with the factors the bot
# gives them (contribute.read_unit) and those of the transformations it writes
WIZARD_UNITS = {
    ("diffusivity", None): ["m^2/s", "cm^2/s", "mm^2/s"],
    ("solubility", "sieverts"): [
        "mol/m^3/Pa^0.5", "mol/m^3/MPa^0.5", "m^-3 Pa^-0.5",
        "cm^3(STP)/cm^3/atm^0.5", "cm^3(STP)/cm^3/Pa^0.5", "m^3(STP)/m^3/Pa^0.5",
        "at.fr./Pa^0.5", "at.fr./atm^0.5", "H/M/Pa^0.5", "at.%/atm^0.5", "appm/Pa^0.5", "appm/atm^0.5",
        "cm^3(STP)/g/atm^0.5", "mol/g/Pa^0.5",
    ],
    ("solubility", "henry"): [
        "mol/m^3/Pa", "mol/m^3/MPa", "m^-3 Pa^-1", "cm^3(STP)/cm^3/atm", "m^3(STP)/m^3/Pa", "at.fr./Pa", "appm/Pa",
        "cm^3(STP)/g/atm", "mol/g/Pa",
    ],
    ("permeability", "sieverts"): [
        "mol/m/s/Pa^0.5", "mol/m/s/MPa^0.5", "m^-1 s^-1 Pa^-0.5",
        "m^3(STP)/m/s/Pa^0.5", "cm^3(STP)/cm/s/atm^0.5", "cm^3(STP) mm/cm^2/h/atm^0.5", "torr L/cm/s/torr^0.5",
        "Pa m^3/m/s/Pa^0.5",
    ],
    ("permeability", "henry"): ["mol/m/s/Pa", "m^-1 s^-1 Pa^-1", "m^3(STP)/m/s/Pa", "cm^3(STP)/cm/s/atm"],
    ("recombination_coeff", None): ["m^4/s", "cm^4/s", "m^4/mol/s"],
    ("dissociation_coeff", None): ["m^-2 s^-1 Pa^-1", "mol/m^2/s/Pa"],
}
WIZARD_ENERGY_UNITS = ["eV", "kJ/mol", "kcal/mol", "cal/mol", "J/mol", "K"]


def _as_the_bot_reads(label, target):
    from h_transport_materials.records.units import quantity

    return quantity(1, contribute.per_particle(contribute.parse_unit(label)[0], target))


def wizard_units(prop, law):
    """Each unit of WIZARD_UNITS with what its conversion needs and its factor
    to the unit of the database

    A volume of gas has a factor for each temperature and pressure of the form
    (``by_reference``). A unit that needs the density of the material, or its
    density and molar mass, has the factor for 1 g/cm^3 and 1 g/mol.
    """
    from h_transport_materials import Rg
    from h_transport_materials.records.units import NORMALIZED_UNITS, parse_quantity_string, quantity, ureg

    target = NORMALIZED_UNITS[(prop, law)]
    default = contribute.GAS_REFERENCES[contribute.DEFAULT_GAS_REFERENCE]

    def factor(label, reference):
        unit, _, needs = contribute.read_unit(label, target, reference["pressure"])
        q = quantity(1, unit)
        if "gas" in needs:
            q = q / (Rg * parse_quantity_string(reference["T_ref"]))
        if "mass" in needs or "fraction" in needs:
            q = q * _g_per_cm3(ureg)
        if "fraction" in needs:
            q = q / _g_per_mol(ureg)
        return float(q.to(target).magnitude)

    out = []
    for label in WIZARD_UNITS[(prop, law)]:
        needs = contribute.read_unit(label, target)[2]
        unit = {"label": label, "factor": factor(label, default), "needs": list(needs)}
        if "gas" in needs:
            unit["by_reference"] = {name: factor(label, r or default) for name, r in contribute.GAS_REFERENCES.items()}
        out.append(unit)
    return out


def _g_per_cm3(ureg):
    return ureg.g / ureg.cm**3


def _g_per_mol(ureg):
    return ureg.g / ureg.mol


def wizard_materials(data_dir):
    """Material id -> its density (g/cm^3) and molar mass (g/mol) as the
    transformations take them, null when the contributor has to give them, and
    whether an atomic fraction in it can be converted (contribute.transformations)"""
    from h_transport_materials.records import models, transforms
    from h_transport_materials.records.units import ureg

    elements = models.ElementTable(**build._load_yaml(Path(data_dir) / "elements.yaml"))
    out = {}
    for id, m in contribute._materials(data_dir).items():
        constant = m.density is not None and m.density.form == "constant"
        density = transforms.density(m) if constant else None
        mass = transforms.molar_mass(m.composition, elements) if m.composition else None
        out[id] = {
            "density": float(density.m_as(_g_per_cm3(ureg))) if constant else None,
            "molar_mass": float(mass.m_as(_g_per_mol(ureg))) if mass is not None else None,
            "fraction": m.formula_units is None,
        }
    return out


# Units of a density or a molar mass the wizard converts for its preview
WIZARD_DENSITY_UNITS = ["g/cm^3", "kg/m^3", "g/cc", "g/mL", "kg/L"]
WIZARD_MOLAR_MASS_UNITS = ["g/mol", "kg/mol"]


def _simple_units(labels, unit):
    from h_transport_materials.records.units import quantity, ureg

    return [{"label": s, "factor": float(quantity(1, contribute.parse_unit(s)[0]).m_as(unit(ureg)))} for s in labels]


def wizard_energy_units():
    """Each unit of an activation energy with its factor to eV, as the build reads it (K is E / k_B)"""
    from h_transport_materials import k_B
    from h_transport_materials.records.units import ENERGY_UNIT

    out = []
    for label in WIZARD_ENERGY_UNITS:
        q = _as_the_bot_reads(label, ENERGY_UNIT)
        factor = ((k_B * q.to("K")) if q.check("[temperature]") else q).to(ENERGY_UNIT).magnitude
        out.append({"label": label, "factor": float(factor)})
    return out


def contribution(data_dir=build.DATA_DIR):
    """data/contribute.json: the fields of the new-record issue form, as the
    bot reads them, and the units the wizard converts for its preview. The
    wizard fills this form: it never writes a record itself."""
    form = contribute.new_record_form(contribute._materials(data_dir))
    fields = {}
    for item in form["body"]:
        if "id" not in item:
            continue
        a = item["attributes"]
        field = {"type": item["type"], "label": a["label"], "required": item.get("validations", {}).get("required", False)}
        for key in ("description", "placeholder"):
            if key in a:
                field[key] = a[key]
        if "options" in a:
            field["options"] = [o["label"] if isinstance(o, dict) else o for o in a["options"]]
        fields[item["id"]] = field
    return {
        # GitHub fills text fields from the address, not dropdowns: the wizard opens a
        # copy of the form whose dropdowns are text fields (contribute.wizard_record_form)
        "template": "wizard-record.yml",
        "title": form["title"],
        "fields": fields,
        "units": [{"property": prop, "law": law, "units": wizard_units(prop, law)} for prop, law in WIZARD_UNITS],
        "energy_units": wizard_energy_units(),
        # what a unit that needs more than a factor is converted with
        "materials": wizard_materials(data_dir),
        "density_units": _simple_units(WIZARD_DENSITY_UNITS, _g_per_cm3),
        "molar_mass_units": _simple_units(WIZARD_MOLAR_MASS_UNITS, _g_per_mol),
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
    if latest is not None:
        db, shown, ref = json.loads(latest), latest, f"data-{versions[-1]}"
    else:
        db, shown, ref = dev, json.dumps(dev, ensure_ascii=False, allow_nan=False), branch

    released = {
        v: json.loads((args.out / "data" / v / "htm-data.json").read_text(encoding="utf-8")) for v in versions
    }
    _write_json(args.out / "data" / "dashboard.json",
                dashboard_data(db, ref, dev, branch, released, f"{branch}@{commit}"))
    _write_json(args.out / "data" / "prefill.json", prefill(db))
    _write_json(args.out / "data" / "contribute.json", contribution())
    _write_json(args.out / "data" / "dev" / "prefill.json", prefill(dev))

    for record in db["records"]:
        folder = args.out / "records" / record["id"].removeprefix("htm:")
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "record.json").write_text(
            json.dumps(record_file(db, record), ensure_ascii=False, indent=1, allow_nan=False), encoding="utf-8"
        )

    (args.out / "htm-data.json").write_text(shown, encoding="utf-8")
    (args.out / "schema").mkdir(exist_ok=True)
    for name, s in schema.json_schemas().items():
        (args.out / "schema" / f"{name}.schema.json").write_text(json.dumps(s, indent=1), encoding="utf-8")
    (args.out / ".nojekyll").write_text("", encoding="utf-8")
    print(f"data of the site written to {args.out}: {len(db['records'])} records,"
          f" database shown: {db['data_version']}, releases: {', '.join(versions) or 'none'}")


if __name__ == "__main__":
    main()
