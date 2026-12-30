"""The static site (pages/build.py): the files the dashboard reads"""

import importlib.util
import json
from pathlib import Path

import pytest

from h_transport_materials.records import schema

ROOT = Path(__file__).resolve().parents[1]


def _strict(text):
    """json.loads that refuses NaN and Infinity, as a browser does"""
    def refuse(token):
        raise ValueError(f"{token} is not valid JSON")

    return json.loads(text, parse_constant=refuse)


@pytest.fixture(scope="module")
def pages_build():
    spec = importlib.util.spec_from_file_location("pages_build", ROOT / "pages" / "build.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def dev_site(pages_build, tmp_path_factory):
    """The site built without any database release"""
    out = tmp_path_factory.mktemp("dev_site")
    pages_build.main(["--out", str(out), "--branch", "main", "--commit", "0123456789"])
    return out


@pytest.fixture(scope="module")
def site(pages_build, dev_site, tmp_path_factory):
    """The site built with three fake database releases, the latest holding 5 records"""
    out = tmp_path_factory.mktemp("site")
    releases = tmp_path_factory.mktemp("releases")
    db = json.loads((dev_site / "htm-data.json").read_text(encoding="utf-8"))
    with_points = [r for r in db["records"] if "points" in r["normalized"]][:5]
    for version, n in (("2026.1", 3), ("2026.10", 5), ("2026.2", 4)):
        release = json.loads(json.dumps({**db, "data_version": version, "records": with_points[:n]}))
        if version == "2026.10":  # as database 2026.1 really was: nan,nan padding rows in the points
            points = release["records"][0]["normalized"]["points"]
            points["T"]["value"].append(float("nan"))
            points["y"]["value"].append(float("nan"))
        (releases / f"htm-data-{version}.json").write_text(json.dumps(release), encoding="utf-8")
    pages_build.main(["--out", str(out), "--branch", "main", "--commit", "0123456789", "--releases", str(releases)])
    return out


def _dashboard(site_dir):
    return _strict((site_dir / "data" / "dashboard.json").read_text(encoding="utf-8"))


def _check_record_files(site_dir):
    jsonschema = pytest.importorskip("jsonschema")
    db = json.loads((site_dir / "htm-data.json").read_text(encoding="utf-8"))
    files = sorted((site_dir / "records").glob("*/record.json"))
    assert len(files) == len(db["records"]) > 0
    record_schema = schema.compiled_schemas()["record-file"]
    for path in files:
        doc = _strict(path.read_text(encoding="utf-8"))
        jsonschema.validate(doc, record_schema)
        assert doc["data_version"] == db["data_version"]
        assert doc["record"]["id"] == f"htm:{path.parent.name}"
        assert doc["source"]["key"] == doc["record"]["source"]["key"]
        assert doc["material"]["id"] == doc["record"]["material"]
    return db


def test_without_a_release_the_site_shows_the_development_build(dev_site):
    jsonschema = pytest.importorskip("jsonschema")
    db = _check_record_files(dev_site)
    assert db["data_version"] == "main@0123456"
    whole = _strict((dev_site / "htm-data.json").read_text(encoding="utf-8"))
    jsonschema.validate(whole, schema.compiled_schemas()["database"])
    assert (dev_site / "htm-data.json").read_bytes() == (dev_site / "data" / "dev" / "htm-data.json").read_bytes()
    for name in ("record", "material", "source", "database", "record-file"):
        assert (dev_site / "schema" / f"{name}.schema.json").exists()
    assert _dashboard(dev_site)["shown"]["ref"] == "main"


def test_the_site_shows_the_latest_release(site):
    db = _check_record_files(site)  # also: record files are valid JSON although the release holds NaN
    assert db["data_version"] == "2026.10"
    assert len(db["records"]) == 5
    assert (site / "htm-data.json").read_bytes() == (site / "data" / "latest" / "htm-data.json").read_bytes()
    data = _dashboard(site)
    assert data["shown"]["version"] == "2026.10" and data["shown"]["ref"] == "data-2026.10"
    assert data["site"] == "main@0123456"
    # the state of main keeps its own address
    dev = _strict((site / "data" / "dev" / "htm-data.json").read_text(encoding="utf-8"))
    assert dev["data_version"] == "main@0123456" and len(dev["records"]) > 5


def test_the_dashboard_knows_what_main_holds_beyond_the_release(site):
    difference = _dashboard(site)["dev"]
    dev = _strict((site / "data" / "dev" / "htm-data.json").read_text(encoding="utf-8"))
    assert dev["data_version"] == difference["version"] == "main@0123456" and difference["ref"] == "main"
    released = {r["id"] for r in json.loads((site / "htm-data.json").read_text(encoding="utf-8"))["records"]}
    on_main = {r["id"] for r in dev["records"]}
    # the fake release holds 5 unchanged records of main: everything else is "added"
    assert set(difference["added"]) == on_main - released
    assert difference["changed"] == [] and difference["removed"] == []


def test_a_record_changed_on_main_is_reported(pages_build, dev_site, tmp_path):
    db = json.loads((dev_site / "htm-data.json").read_text(encoding="utf-8"))
    release = json.loads(json.dumps({**db, "data_version": "2026.1"}))
    changed, removed = release["records"][0], release["records"][1]
    changed["normalized"]["pre_exp"]["value"] *= 2   # the release holds another value than main
    removed["id"] += "-zz"                           # and a record that main does not have
    (tmp_path / "rel").mkdir()
    (tmp_path / "rel" / "htm-data-2026.1.json").write_text(json.dumps(release), encoding="utf-8")
    pages_build.main(["--out", str(tmp_path / "out"), "--branch", "main", "--commit", "0123456789",
                      "--releases", str(tmp_path / "rel")])
    dev = _dashboard(tmp_path / "out")["dev"]
    assert dev["changed"] == [changed["id"]]
    assert dev["removed"] == [removed["id"]]
    assert dev["added"] == [removed["id"].removesuffix("-zz")]


def test_dashboard_data_agrees_with_the_database_shown(site):
    data = _dashboard(site)
    db = json.loads((site / "htm-data.json").read_text(encoding="utf-8"))
    assert data["shown"]["counts"]["records"] == len(db["records"]) == 5
    assert data["shown"]["counts"]["with_points"] == 5
    sizes = {v["version"]: v["counts"]["records"] for v in data["versions"]}
    assert list(sizes.items()) == [("2026.1", 3), ("2026.2", 4), ("2026.10", 5)]


def test_deprecated_records_are_counted_apart(pages_build):
    record = lambda i, **curation: {  # noqa: E731
        "id": i, "material": i, "source": {"key": i}, "property": "diffusivity", "normalized": {},
        "curation": {"status": "draft", **curation},
    }
    db = {"records": [record("a"), record("b", deprecated=None), record("c", deprecated={"reason": "x"})]}
    counts = pages_build.counts(db)
    assert (counts["records"], counts["deprecated"], counts["materials"], counts["sources"]) == (2, 1, 2, 2)


def test_dashboard_data_counts_main(site):
    """The statistics page ends the size per version with main, not released"""
    dev = json.loads((site / "data" / "dev" / "htm-data.json").read_text(encoding="utf-8"))
    main = _dashboard(site)["dev"]["counts"]
    in_use = [r for r in dev["records"] if not r["curation"].get("deprecated")]
    assert main["records"] == len(in_use) > 5
    assert main["deprecated"] == len(dev["records"]) - len(in_use)
    assert main["sources"] == len({r["source"]["key"] for r in in_use})


def test_dashboard_data_without_a_release(dev_site):
    data = _dashboard(dev_site)
    assert data["dev"] is None and data["versions"] == []
    assert data["shown"]["version"] == data["site"] == "main@0123456"


def test_dashboard_data_covers_every_record(pages_build, dev_site):
    """Every record has a unit, a named material and the texts of its forms"""
    data = _dashboard(dev_site)
    db = json.loads((dev_site / "htm-data.json").read_text(encoding="utf-8"))
    units = {(p["id"], law["id"]): law["unit"] for p in data["properties"] for law in p["laws"]}
    assert units == pages_build.UNITS
    texts = _strict((dev_site / "data" / "prefill.json").read_text(encoding="utf-8"))
    assert set(texts) == {r["id"] for r in db["records"]}
    for r in db["records"]:
        assert (r["property"], r["law"]) in units
        assert data["materials"][r["material"]]["group"] in data["material_groups"]
        assert texts[r["id"]]["change"]["record"] == r["id"]


def test_input_units_start_with_the_unit_of_the_plot(pages_build, dev_site):
    """A reader's data is drawn after multiplying by the factor pint gives"""
    data = _dashboard(dev_site)
    for p in data["properties"]:
        for law in p["laws"]:
            first, *others = law["input_units"]
            assert first == {"label": law["unit"], "factor": 1}
            assert all(u["factor"] > 0 and u["factor"] != 1 for u in others)
    sieverts = next(law for p in data["properties"] if p["id"] == "solubility" for law in p["laws"] if law["id"] == "sieverts")
    factors = {u["label"]: u["factor"] for u in sieverts["input_units"]}
    assert factors["mol m⁻³ Pa⁻⁰·⁵"] == pytest.approx(6.02214076e23)
    assert factors["mol m⁻³ MPa⁻⁰·⁵"] == pytest.approx(6.02214076e20)


def test_material_names_are_for_existing_materials(pages_build, dev_site):
    db = json.loads((dev_site / "htm-data.json").read_text(encoding="utf-8"))
    assert set(pages_build.MATERIAL_NAMES) <= {m["id"] for m in db["materials"]}
    assert pages_build.material_name("1020_steel") == "1020 steel"
    assert pages_build.material_name("tungsten") == "Tungsten"
    # a material added by the bot has a name of its own
    assert pages_build.material_name("cna9_steel", "CNA9 steel") == "CNA9 steel"


def test_kinds_of_new_materials_have_a_group(pages_build):
    from h_transport_materials.records import contribute

    groups = {kind: pages_build.material_group(k["families"]) for kind, k in contribute.MATERIAL_KINDS.items()}
    assert groups == {
        "pure metal": "Pure metals", "steel": "Steels", "other alloy": "Alloys", "liquid metal": "Liquid metals",
        "molten salt": "Molten salts", "ceramic or compound": "Ceramics and non-metals",
        "carbon material": "Ceramics and non-metals", "other element (boron or silicon)": "Ceramics and non-metals",
    }


def test_released_versions_are_served_unchanged(site):
    index = json.loads((site / "data" / "versions.json").read_text(encoding="utf-8"))
    # 2026.10 is after 2026.2: versions are ordered by number, not as text
    assert [v["version"] for v in index["versions"]] == ["2026.1", "2026.2", "2026.10"]
    assert index["latest"] == "2026.10"
    assert [v["records"] for v in index["versions"]] == [3, 4, 5]
    for v in index["versions"]:
        served = json.loads((site / v["url"]).read_text(encoding="utf-8"))
        assert served["data_version"] == v["version"]


def test_only_releases_in_the_releases_folder(pages_build, tmp_path):
    (tmp_path / "in").mkdir()
    (tmp_path / "in" / "x.json").write_text(json.dumps({"data_version": "main@abc", "records": []}), encoding="utf-8")
    with pytest.raises(SystemExit, match="not a database release"):
        pages_build.add_releases(tmp_path / "out", tmp_path / "in")


def test_no_release_yet(pages_build, tmp_path):
    assert pages_build.add_releases(tmp_path, None) == ([], None)
    assert json.loads((tmp_path / "data" / "versions.json").read_text(encoding="utf-8")) == {"latest": None, "versions": []}


def test_the_wizard_fills_the_new_record_form(pages_build, dev_site):
    """data/contribute.json holds the fields of the form the bot reads, with their options"""
    from h_transport_materials.records import contribute

    data = _strict((dev_site / "data" / "contribute.json").read_text(encoding="utf-8"))
    form = contribute.new_record_form(contribute._materials(pages_build.build.DATA_DIR))
    ids = [item["id"] for item in form["body"] if "id" in item]
    assert list(data["fields"]) == ids
    assert data["template"] == "wizard-record.yml"
    assert data["fields"]["property"]["options"] == list(contribute.PROPERTIES)
    assert data["fields"]["form"]["options"] == list(contribute.FORMS)
    assert contribute.OTHER_MATERIAL in data["fields"]["material"]["options"]
    assert list(data["material_kinds"]) == data["fields"]["material_kind"]["options"]
    assert data["materials"]["eurofer_97"]["names"][0] == "EUROFER97"
    assert data["materials"]["tungsten"]["code"] == "W"


def test_the_units_of_the_wizard_build_to_its_factors(pages_build):
    """A law typed in each unit the wizard offers builds, through the bot's reading
    and the build, to the value its preview draws"""
    from h_transport_materials.records import build, contribute, models, units

    data_dir = build.DATA_DIR
    materials = contribute._materials(data_dir)
    elements = models.ElementTable(**build._load_yaml(data_dir / "elements.yaml"))
    energies = {u["label"]: u["factor"] for u in pages_build.wizard_energy_units()}

    def as_read(label, target):
        return contribute.per_particle(contribute.parse_unit(label)[0], target)

    codes = {
        "diffusivity": "D", "solubility": "S", "permeability": "P", "recombination_coeff": "Kr", "dissociation_coeff": "Kd",
    }
    for (prop, law), _ in pages_build.WIZARD_UNITS.items():
        target = units.NORMALIZED_UNITS[(prop, law)]
        for u in pages_build.wizard_units(prop, law):
            if u["needs"]:
                continue  # test_the_wizard_converts_like_the_bot
            for energy, eV in energies.items():
                record = {
                    "id": f"htm:W-{codes[prop]}-H-wizard2026",
                    "property": prop,
                    "material": "tungsten",
                    "isotope": "H",
                    "method": "unknown",
                    "source": {"doi": "10.1116/1.1492699"},
                    "reported": {
                        "form": "arrhenius",
                        "pre_exp": {"value": 2.0, "unit": as_read(u["label"], target)},
                        "act_energy": {"value": 3.0, "unit": as_read(energy, units.ENERGY_UNIT)},
                    },
                    "curation": {"status": "draft"},
                }
                if law:
                    record["law"] = law
                built = build.build_record(models.Record(**record), data_dir / "records", materials, elements)["normalized"]
                assert built["pre_exp"]["value"] == pytest.approx(2.0 * u["factor"]), (prop, law, u["label"])
                assert built["act_energy"]["value"] == pytest.approx(3.0 * eV), energy


def test_the_wizard_converts_like_the_bot(pages_build):
    """A unit that needs a transformation: the record the bot writes builds to the
    value of the preview, at each temperature and pressure of a volume of gas"""
    from h_transport_materials.records import build, contribute, models, units

    data_dir = build.DATA_DIR
    materials = contribute._materials(data_dir)
    elements = models.ElementTable(**build._load_yaml(data_dir / "elements.yaml"))
    known = pages_build.wizard_materials(data_dir)
    label_of = {v: k for k, v in contribute.PROPERTIES.items()}
    n = 0
    for (prop, law), labels in pages_build.WIZARD_UNITS.items():
        for u in pages_build.wizard_units(prop, law):
            if not u["needs"]:
                continue
            # tungsten has a composition and no density, palladium has both
            for material, density in {"tungsten": "19250 kg/m^3", "palladium": None}.items():
                for reference, factor in u.get("by_reference", {None: u["factor"]}).items():
                    r = contribute._Reader({
                        "pre_exp": "2", "pre_exp_unit": u["label"], "gas_reference": reference, "density": density,
                        "conversion_source": "Table 1",
                    })
                    r.targets, r.can_transform = {"pre_exp_unit": units.NORMALIZED_UNITS[(prop, law)]}, True
                    pre_exp = r.quantity("pre_exp", label_of[prop])
                    steps = r.transformations({"pre_exp_unit": "reported"}, materials[material], "H")
                    r.check()
                    record = models.Record(
                        id=f"htm:{materials[material].code}-{models.PROPERTY_CODES[prop]}-H-wizard2026",
                        property=prop, law=law, material=material, isotope="H", method="unknown",
                        source={"doi": "10.1116/1.1492699"},
                        reported={"form": "arrhenius", "pre_exp": pre_exp, "act_energy": {"value": 3.0, "unit": "kJ/mol"}},
                        transformations=steps,
                        curation={"status": "draft"},
                    )
                    built = build.build_record(record, data_dir / "records", materials, elements)["normalized"]
                    expected = 2 * factor
                    if {"mass", "fraction"} & set(u["needs"]):
                        expected *= 19.25 if density else known[material]["density"]
                    if "fraction" in u["needs"]:
                        expected /= known[material]["molar_mass"]
                    assert built["pre_exp"]["value"] == pytest.approx(expected), (u["label"], material, reference)
                    n += 1
    assert n > 100
