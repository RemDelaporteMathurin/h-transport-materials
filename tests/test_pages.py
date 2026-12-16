"""The static site (pages/build.py): the files it serves besides the explorer"""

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
        assert 'href="record.json"' in (path.parent / "index.html").read_text(encoding="utf-8")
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
    page = (dev_site / "records" / "W-D-H-frauenfelder1969" / "index.html").read_text(encoding="utf-8")
    assert "blob/main/data/records/" in page


def test_the_explorer_filters_on_status(dev_site):
    """The explorer has a status filter, and every record it holds has a status"""
    index = (dev_site / "index.html").read_text(encoding="utf-8")
    assert 'id="statuses"' in index and "renderStatuses()" in index
    records = json.loads(index.split('<script type="application/json" id="db">')[1].split("</script>")[0])
    assert {r["status"] for r in records} <= {"draft", "verified", "disputed"}


def test_the_site_shows_the_latest_release(site):
    db = _check_record_files(site)  # also: record files are valid JSON although the release holds NaN
    assert db["data_version"] == "2026.10"
    assert len(db["records"]) == 5
    assert (site / "htm-data.json").read_bytes() == (site / "data" / "latest" / "htm-data.json").read_bytes()
    index = (site / "index.html").read_text(encoding="utf-8")
    assert "Database <code>2026.10</code>" in index and "main@0123456" in index
    record = db["records"][0]["id"].removeprefix("htm:")
    page = (site / "records" / record / "index.html").read_text(encoding="utf-8")
    assert f"blob/data-2026.10/data/records/{record}.yaml" in page
    # the state of main keeps its own address
    dev = _strict((site / "data" / "dev" / "htm-data.json").read_text(encoding="utf-8"))
    assert dev["data_version"] == "main@0123456" and len(dev["records"]) > 5


def _meta(site_dir):
    index = (site_dir / "index.html").read_text(encoding="utf-8")
    return json.loads(index.split('<script type="application/json" id="meta">')[1].split("</script>")[0])


def test_the_explorer_knows_what_main_holds_beyond_the_release(site):
    meta = _meta(site)
    assert meta["version"] == "2026.10" and meta["ref"] == "data-2026.10"
    dev = _strict((site / "data" / "dev" / "explorer.json").read_text(encoding="utf-8"))
    assert dev["version"] == meta["dev"]["version"] == "main@0123456" and dev["ref"] == "main"
    released = {r["id"] for r in json.loads((site / "htm-data.json").read_text(encoding="utf-8"))["records"]}
    on_main = {r["id"] for r in dev["records"]}
    # the fake release holds 5 unchanged records of main: everything else is "added"
    assert set(meta["dev"]["added"]) == on_main - released
    assert meta["dev"]["changed"] == [] and meta["dev"]["removed"] == []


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
    dev = _meta(tmp_path / "out")["dev"]
    assert dev["changed"] == [changed["id"]]
    assert dev["removed"] == [removed["id"]]
    assert dev["added"] == [removed["id"].removesuffix("-zz")]


def test_without_a_release_there_is_nothing_to_compare(dev_site):
    assert _meta(dev_site) == {"version": "main@0123456", "ref": "main", "dev": None}


def _dashboard(site_dir):
    return _strict((site_dir / "data" / "dashboard.json").read_text(encoding="utf-8"))


def test_dashboard_data_agrees_with_the_database_shown(site):
    data = _dashboard(site)
    db = json.loads((site / "htm-data.json").read_text(encoding="utf-8"))
    assert data["shown"]["version"] == "2026.10" and data["shown"]["ref"] == "data-2026.10"
    assert data["shown"]["counts"]["records"] == len(db["records"]) == 5
    assert data["shown"]["counts"]["with_points"] == 5
    sizes = {v["version"]: v["counts"]["records"] for v in data["versions"]}
    assert list(sizes.items()) == [("2026.1", 3), ("2026.2", 4), ("2026.10", 5)]
    meta = _meta(site)["dev"]  # the difference with main is the one the current explorer shows
    for kind in ("added", "changed", "removed"):
        assert data["dev"][kind] == meta[kind]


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


def test_material_names_are_for_existing_materials(pages_build, dev_site):
    db = json.loads((dev_site / "htm-data.json").read_text(encoding="utf-8"))
    assert set(pages_build.MATERIAL_NAMES) <= {m["id"] for m in db["materials"]}
    assert pages_build.material_name("1020_steel") == "1020 steel"
    assert pages_build.material_name("tungsten") == "Tungsten"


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
