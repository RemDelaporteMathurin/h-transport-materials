"""The contribution bot: issue forms -> records, and the record report"""

import io
import math
import json
import shutil
import urllib.error
from pathlib import Path

import pytest
import yaml

from h_transport_materials.records import units, build, contribute, report
from h_transport_materials.records.contribute import ContributionError

HERE = Path(__file__).parent
FORMS = HERE.parent / ".github" / "ISSUE_TEMPLATE"

CSL = {
    "type": "journal-article",
    "title": "Hydrogen isotopes in metals, measured again",
    "author": [{"family": "Doe", "given": "Jane"}, {"family": "Roe", "given": "R."}],
    "issued": {"date-parts": [[2025]]},
    "container-title": "Journal of Nuclear Materials",
    "DOI": "10.9999/test.2025.002",
}
NA = "Not applicable (diffusivity and surface coefficients)"
ARRHENIUS = "An Arrhenius law (pre-exponential factor and activation energy)"
POINTS_AND_FIT = "Data points and the authors' Arrhenius fit of them"
FRAUENFELDER = {
    "doi": "https://doi.org/10.9999/test.2025.002",
    "location": "Table 2",
    "property": "Diffusivity",
    "law": NA,
    "material": "tungsten",
    "isotope": "H",
    "method": "gas-permeation",
    "form": ARRHENIUS,
    "pre_exp": "4.1 × 10⁻³",
    "pre_exp_unit": "cm²/s",
    "act_energy": "9000",
    "act_energy_unit": "cal/mol",
    "t_min": "1100",
    "t_max": "2400",
    "t_unit": "K",
    "orcid": "https://orcid.org/0000-0002-1825-0097",
}


def fetch(doi):
    return CSL


# Examples of materials that HTM does not have. A contributor may add one of them:
# the copy of data/ leaves them out, with their records
NOT_IN_HTM = ("boron", "cna9", "erbium_oxide", "hafnium")


@pytest.fixture
def data(tmp_path):
    """A copy of data/ with the hand-written records and a few migrated ones (fast to build)"""
    target = tmp_path / "data"
    shutil.copytree(build.DATA_DIR, target, ignore=shutil.ignore_patterns("records", *(f"{m}.yaml" for m in NOT_IN_HTM)))
    (target / "records").mkdir()
    keep = {"Ag-S-H-mclellan1973", "Ni-D-H-louthan1975", "SS304-S-H-hawkins1953"}
    for path in (build.DATA_DIR / "records").glob("*.yaml"):
        text = path.read_text(encoding="utf-8")
        if any(f"\nmaterial: {m}\n" in text for m in NOT_IN_HTM):
            continue
        if path.stem in keep or "migrated_from:" not in text:
            for f in path.parent.glob(path.stem + ".*"):
                shutil.copy(f, target / "records")
    return target


def _record(contribution):
    rel = next(r for r in contribution.files if r.startswith("records/") and r.endswith(".yaml"))
    return yaml.safe_load(contribution.files[rel])


# --- the forms ---------------------------------------------------------------------


@pytest.mark.parametrize("name,kind", contribute.FORM_FILES.items())
def test_issue_forms_are_up_to_date(name, kind):
    """Regenerate them with `htm contribute form` after changing contribute.py or data/materials"""
    assert (FORMS / name).read_text(encoding="utf-8") == contribute.form_yaml(kind)


def test_the_wizard_form_is_read_as_the_new_record_form(data):
    """The website fills wizard-record.yml, whose dropdowns are text fields: same
    ids, same labels, same label of the issue, and an issue from it builds"""
    materials = contribute._materials(data)
    new, wizard = contribute.new_record_form(materials), contribute.wizard_record_form(materials)
    fields_of = lambda form: [(i["id"], i["attributes"]["label"]) for i in form["body"] if "id" in i]  # noqa: E731
    assert fields_of(wizard) == fields_of(new)
    assert wizard["labels"] == new["labels"] == ["new-record"]
    assert not [i for i in wizard["body"] if i["type"] == "dropdown"]
    body = contribute.render_issue_body(wizard, FRAUENFELDER)
    from_form = contribute.render_issue_body(new, FRAUENFELDER)
    assert contribute.parse_issue_body(body, new) == contribute.parse_issue_body(from_form, new)
    issue = {"number": 7, "body": body, "labels": [{"name": "new-record"}], "user": {"login": "janedoe"}}
    result = contribute.from_issue(issue, data, dry_run=True, fetch=fetch)
    assert result["ok"], result["comment"]
    assert result["record_id"] == "htm:W-D-H-doe2025"


def test_form_lists_every_material():
    form = contribute.new_record_form(contribute._materials(build.DATA_DIR))
    options = next(i for i in form["body"] if i.get("id") == "material")["attributes"]["options"]
    assert set(options) == {p.stem for p in (build.DATA_DIR / "materials").glob("*.yaml")} | {contribute.OTHER_MATERIAL}


def test_dropdown_options_have_no_commas():
    """GitHub splits prefilled dropdown values on commas, so such an option can never be prefilled"""
    for form in (contribute.new_record_form(["tungsten"]), contribute.change_record_form()):
        for item in form["body"]:
            for option in item["attributes"].get("options", []):
                assert "," not in option, option


def test_form_labels_are_unique():
    """parse_issue_body maps labels to field ids"""
    for form in (contribute.new_record_form(["tungsten"]), contribute.change_record_form()):
        labels = [i["attributes"]["label"] for i in form["body"] if i.get("id")]
        assert len(labels) == len(set(labels))


# --- parsing -----------------------------------------------------------------------


def test_parse_github_issue_body():
    body = (HERE / "contrib" / "new-record-points.md").read_text(encoding="utf-8")
    fields = contribute.parse_issue_body(body, contribute.new_record_form(["nickel"]))
    assert fields["doi"] == "10.9999/test.2025.002"
    assert fields["material"] == "nickel"
    assert fields["fit_note"] is None  # _No response_
    assert fields["points"].startswith("1000/T, log10 D\n2.00000, -11.03182")  # no code fence
    assert fields["checks"].startswith("- [X] I typed")


def test_parse_ignores_unknown_headings():
    fields = contribute.parse_issue_body("### DOI\n\n10.1/x\n\n### Something else\n\nhello\n", contribute.new_record_form([]))
    assert fields == {"doi": "10.1/x"}


def test_parse_rejects_huge_issue():
    with pytest.raises(ContributionError, match="64 KB"):
        contribute.parse_issue_body("x" * (contribute.MAX_BODY + 1), contribute.new_record_form([]))


@pytest.mark.parametrize(
    "text,expected",
    [("4.1e-3", 4.1e-3), ("4.1 × 10^-3", 4.1e-3), ("4.1x10⁻³", 4.1e-3), ("4,1E-3", 4.1e-3), ("-0.5", -0.5), (".5", 0.5)],
)
def test_parse_number(text, expected):
    assert contribute.parse_number(text) == pytest.approx(expected, rel=1e-15)


@pytest.mark.parametrize("text", ["four", "4.1e", "1-2", "10^-3"])
def test_parse_number_rejects(text):
    with pytest.raises(ValueError):
        contribute.parse_number(text)


@pytest.mark.parametrize(
    "text,unit",
    [
        ("cm^2/s", "cm^2/s"),
        ("cm²/s", "cm^2/s"),
        ("cm2/s", "cm^2/s"),
        ("m2.s-1", "m^2*s^-1"),
        ("mol/m3/Pa0.5", "mol/m^3/Pa^0.5"),
        ("mol m−1 s−1 Pa−1/2", "mol m^-1 s^-1 Pa^-0.5"),
        ("mol·m⁻³·Pa⁻⁰·⁵", "mol*m^-3*Pa^-0.5"),
        ("cm^3(STP)/cm^3/atm^0.5", "ccSTP/cm^3/atm^0.5"),
        ("kJ/mol", "kJ/mol"),
        ("°C", "degC"),
    ],
)
def test_parse_unit_keeps_what_was_typed(text, unit):
    assert contribute.parse_unit(text) == (unit, None if unit == text else text)


def test_parse_unit_rejects_nonsense():
    with pytest.raises(ValueError):
        contribute.parse_unit("bananas/s")


def test_parse_points_skips_header_and_reports_bad_lines():
    assert contribute.parse_points("T, D\n500; 1e-9\n600\t2e-9\n") == [(500, 1e-9), (600, 2e-9)]
    with pytest.raises(ContributionError, match="line 3"):
        contribute.parse_points("500, 1e-9\n600, 2e-9\n700, 3e-9, 4\n")


def test_parse_points_with_error_bars():
    assert contribute.parse_points("500, 2, 1\n600 3 -\n") == [(500, 2, 1), (600, 3, None)]
    assert contribute.points_csv([(500, 2, 1, None)]) == "500.0,2.0,1.0,\n"
    with pytest.raises(ContributionError, match="line 2.*expected 4 numbers"):
        contribute.parse_points("500, 2, 1, 4\n600, 3\n")
    with pytest.raises(ContributionError, match="line 1"):
        contribute.parse_points("500, 2, 1, 4, 5\n")


# --- new records -------------------------------------------------------------------------


def test_new_arrhenius_record(data):
    c = contribute.new_record(FRAUENFELDER, data, author="janedoe", issue=42, fetch=fetch)
    assert c.record_id == "htm:W-D-H-doe2025"
    assert set(c.files) == {"records/W-D-H-doe2025.yaml", "sources/doe2025.yaml"}
    rec = _record(c)
    assert rec["reported"]["pre_exp"] == {"value": 4.1e-3, "unit": "cm^2/s", "unit_as_printed": "cm²/s"}
    assert rec["reported"]["act_energy"] == {"value": 9000.0, "unit": "cal/mol"}
    assert rec["reported"]["range"] == {"value": [1100.0, 2400.0], "unit": "K"}
    assert rec["source"] == {"doi": "10.9999/test.2025.002", "location": "Table 2"}
    assert rec["curation"]["status"] == "draft"
    assert rec["curation"]["contributed_by"] == ["https://orcid.org/0000-0002-1825-0097"]
    assert "issue #42" in rec["curation"]["flags"][0]
    assert "0.3903 eV" in c.summary  # same as Frauenfelder 1969: 9000 cal/mol


@pytest.mark.parametrize(
    "prop, law, unit, energy, expected",
    [
        ("Diffusivity", None, "m^2/s", "eV", ("m^2/s", None, "eV/particle", "eV")),
        ("Recombination coefficient", None, "m^4/s", "eV", ("m^4/s/particle", "m^4/s", "eV/particle", "eV")),
        (
            "Solubility", "Sieverts' law (pressure^0.5)", "m^-3 Pa^-0.5", "kJ/mol",
            ("m^-3 Pa^-0.5*particle", "m^-3 Pa^-0.5", "kJ/mol", None),
        ),
        ("Dissociation coefficient", None, "m⁻² s⁻¹ Pa⁻¹", "K", ("m^-2 s^-1 Pa^-1*particle", "m⁻² s⁻¹ Pa⁻¹", "K", None)),
    ],
)
def test_units_that_count_without_saying_what_count_particles(data, prop, law, unit, energy, expected):
    """eV, m^4/s or m^-3 Pa^-0.5, as the form suggests and papers print them, build"""
    fields = {
        **FRAUENFELDER,
        "property": prop,
        "law": law or "Not applicable (diffusivity and surface coefficients)",
        "pre_exp_unit": unit,
        "act_energy": "0.4",
        "act_energy_unit": energy,
    }
    c = contribute.new_record(fields, data, fetch=fetch)  # builds, or raises
    rep = _record(c)["reported"]
    assert (rep["pre_exp"]["unit"], rep["pre_exp"].get("unit_as_printed")) == expected[:2]
    assert (rep["act_energy"]["unit"], rep["act_energy"].get("unit_as_printed")) == expected[2:]


def test_per_particle_leaves_other_units():
    target = units.NORMALIZED_UNITS[("solubility", "sieverts")]
    assert contribute.per_particle("mol/m^3/Pa^0.5", target) == "mol/m^3/Pa^0.5"
    assert contribute.per_particle("m^2/s", target) == "m^2/s"  # wrong, and said so by the build
    assert contribute.per_particle("K", units.ENERGY_UNIT) == "K"


# --- units that need a transformation -------------------------------------------------

GAS_LAW = {
    **FRAUENFELDER,
    "property": "Permeability",
    "law": "Sieverts' law (pressure^0.5)",
    "material": "nickel",
    "pre_exp": "2.6e-9",
    "pre_exp_unit": "m³(STP)/m/s/√Pa",
    "act_energy": "62.7",
    "act_energy_unit": "kJ/mol",
    "gas_reference": "0 °C and 1 atm",
}
FRACTION = {
    **GAS_LAW,
    "property": "Solubility",
    "pre_exp": "2.0",
    "pre_exp_unit": "at.%/atm^0.5",
    "density": "8.9 g/cm³",
    "conversion_source": "Table 1 of the paper",
}
PARTICLES = 6.02214076e23


def _built_from(c, data):
    c.write(data)
    return next(r for r in build.build(data)["records"] if r["id"] == c.record_id)


def test_a_volume_of_gas(data):
    c = contribute.new_record(GAS_LAW, data, issue=1, fetch=fetch)
    rec = _record(c)
    assert rec["reported"]["pre_exp"] == {
        "value": 2.6e-9, "unit": "atm*m^3/m/s/Pa^0.5", "unit_as_printed": "m³(STP)/m/s/√Pa",
    }
    (step,) = rec["transformations"]
    assert (step["op"], step["params"], step["origin"]) == ("gas_volume_to_amount", {"T_ref": "273.15 K"}, "paper")
    assert "m³(STP)/m/s/√Pa" in step["rationale"] and "H2 molecules" in step["rationale"]
    assert "applies_to" not in step
    assert any("factor 2" in f for f in rec["curation"]["flags"])
    assert step["rationale"] in c.summary
    assert not c.warnings
    built = _built_from(c, data)
    # 1 m^3 of an ideal gas at 0 °C and 1 atm is 44.615 mol
    assert built["normalized"]["pre_exp"]["value"] == pytest.approx(2.6e-9 * 44.615 * PARTICLES, rel=1e-4)
    assert built["normalized"]["act_energy"]["value"] == pytest.approx(0.64984, rel=1e-4)
    assert built["htm_assumptions"] == []


@pytest.mark.parametrize("reference, moles", [
    ("0 °C and 1 bar", 44.031), ("20 °C and 1 atm", 41.571), ("25 °C and 1 atm", 40.874),
])
def test_the_temperature_and_pressure_of_a_volume_of_gas(data, reference, moles):
    built = _built_from(contribute.new_record({**GAS_LAW, "gas_reference": reference}, data, fetch=fetch), data)
    assert built["normalized"]["pre_exp"]["value"] == pytest.approx(2.6e-9 * moles * PARTICLES, rel=1e-4)


@pytest.mark.parametrize("given", ["the paper does not say", None])
def test_a_volume_of_gas_the_paper_does_not_define(data, given):
    c = contribute.new_record({**GAS_LAW, "gas_reference": given}, data, fetch=fetch)
    built = _built_from(c, data)
    assert built["normalized"]["pre_exp"]["value"] == pytest.approx(2.6e-9 * 44.615 * PARTICLES, rel=1e-4)
    (assumption,) = built["htm_assumptions"]
    assert "HTM takes 0 °C and 1 atm" in assumption["rationale"]
    assert any("0 °C and 1 atm" in w for w in c.warnings)


def test_pressure_times_volume(data):
    fields = {**GAS_LAW, "pre_exp_unit": "torr L/cm/s/torr^0.5", "gas_reference": "25 °C and 1 atm"}
    c = contribute.new_record(fields, data, fetch=fetch)
    assert _record(c)["transformations"][0]["params"] == {"T_ref": "298.15 K"}
    expected = 2.6e-9 * 133.322 * 1e-3 / (8.314463 * 298.15) * 100 / 133.322**0.5 * PARTICLES
    assert _built_from(c, data)["normalized"]["pre_exp"]["value"] == pytest.approx(expected, rel=1e-4)


def test_an_atomic_fraction(data):
    c = contribute.new_record(FRACTION, data, fetch=fetch)
    (step,) = _record(c)["transformations"]
    assert step["op"] == "mole_fraction_to_concentration"
    assert step["params"] == {"per": "atom", "density": "8.9 g/cm^3"}
    assert step["origin"] == "htm" and "Table 1 of the paper" in step["rationale"]
    expected = 0.02 * 8.9e6 / 58.6934 / 101325**0.5 * PARTICLES
    assert _built_from(c, data)["normalized"]["pre_exp"]["value"] == pytest.approx(expected, rel=1e-4)


def test_a_density_typed_goes_before_the_one_of_htm(data):
    fields = {**FRACTION, "material": "palladium", "pre_exp_unit": "appm/Pa^0.5"}
    empty = {"density": None, "conversion_source": None}
    c = contribute.new_record({**fields, **empty}, data, fetch=fetch)
    assert _record(c)["transformations"][0]["params"] == {"per": "atom"}
    known = _built_from(c, data)["normalized"]["pre_exp"]["value"]
    typed = _built_from(contribute.new_record({**fields, "density": "6.0096 g/cm^3"}, data, fetch=fetch), data)
    assert typed["normalized"]["pre_exp"]["value"] == pytest.approx(known / 2)
    c = contribute.new_record(
        {**fields, **empty, "molar_mass": "212.84 g/mol", "conversion_source": "x {y}"}, data, fetch=fetch
    )
    typed = _built_from(c, data)
    assert typed["normalized"]["pre_exp"]["value"] == pytest.approx(known / 2)


def test_a_volume_of_gas_per_gram(data):
    fields = {**FRACTION, "pre_exp_unit": "cm^3(STP)/g/atm^0.5"}
    c = contribute.new_record(fields, data, fetch=fetch)
    assert [t["op"] for t in _record(c)["transformations"]] == ["gas_volume_to_amount", "mass_to_volume_basis"]
    expected = 2 * 44.615 * 8.9 / 101325**0.5 * PARTICLES
    assert _built_from(c, data)["normalized"]["pre_exp"]["value"] == pytest.approx(expected, rel=1e-4)


def test_moles_per_gram(data):
    c = contribute.new_record({**FRACTION, "pre_exp_unit": "mol/g/Pa^0.5"}, data, fetch=fetch)
    assert [t["op"] for t in _record(c)["transformations"]] == ["mass_to_volume_basis"]
    assert _built_from(c, data)["normalized"]["pre_exp"]["value"] == pytest.approx(2 * 8.9e6 * PARTICLES)


def test_the_points_and_the_law_in_different_units(data):
    """The same law in both: they only agree if each is converted in its own way"""
    k = 62.7e3 / 8.314463
    points = "\n".join(f"{T}, {2.6e-9 * 44.615 * math.exp(-k / T)}" for T in (500, 600, 700, 800))
    fields = {**GAS_LAW, "form": POINTS_AND_FIT, "points": points, "x_axis": "T (K)", "y_unit": "mol/m/s/Pa^0.5",
              "t_min": "500", "t_max": "800"}
    c = contribute.new_record(fields, data, fetch=fetch)
    (step,) = _record(c)["transformations"]
    assert step["applies_to"] == ["author_fit"]
    assert _built_from(c, data)["normalized"]["fit_discrepancy"]["max_relative"] < 1e-3
    # and written once when both need it
    gas = "\n".join(f"{T}, {2.6e-3 * math.exp(-k / T)}" for T in (500, 600, 700, 800))
    c = contribute.new_record({**fields, "points": gas, "y_unit": "cm^3(STP)/m/s/Pa^0.5"}, data, fetch=fetch)
    (step,) = _record(c)["transformations"]
    assert "applies_to" not in step
    assert "m³(STP)/m/s/√Pa and cm^3(STP)/m/s/Pa^0.5" in step["rationale"]


def test_an_uncertainty_is_converted_with_its_value(data):
    fields = {**GAS_LAW, "pre_exp_pm": "0.26e-9", "meaning": "standard deviation"}
    n = _built_from(contribute.new_record(fields, data, fetch=fetch), data)["normalized"]
    u = n["uncertainty"]["pre_exp"]
    assert u["high"] / n["pre_exp"]["value"] == pytest.approx(1.1)


@pytest.mark.parametrize("change, message", [
    ({"pre_exp_unit": "m^3/m/s/Pa^0.5"}, "does not say how the hydrogen is counted"),
    ({"property": "Solubility", "pre_exp_unit": "cm^3/cm^3/atm^0.5"}, "does not say how the hydrogen is counted"),
    ({"property": "Solubility", "pre_exp_unit": "%/atm^0.5"}, "does not say a fraction of what"),
    ({**FRACTION, "density": None}, "HTM has no density of `nickel`"),
    ({**FRACTION, "material": "lipb", "density": None}, "depends on temperature"),
    ({**FRACTION, "material": "316l_steel"}, "HTM has no composition"),
    ({**FRACTION, "density": "8.9"}, "with its unit, like 8.9 g/cm^3"),
    ({**FRACTION, "density": "8.9 g/mol"}, "with its unit, like 8.9 g/cm^3"),
    ({**FRACTION, "conversion_source": None}, "Where the density and molar mass come from"),
    ({"gas_reference": "room temperature"}, "Temperature and pressure of the gas volume"),
])
def test_what_a_conversion_misses_is_asked_for(data, change, message):
    with pytest.raises(ContributionError) as e:
        contribute.new_record({**GAS_LAW, **change}, data, fetch=fetch)
    assert len(e.value.problems) == 1, e.value.problems
    assert message in e.value.problems[0]
    assert not e.value.maintainer


@pytest.mark.parametrize("change", [{"pre_exp_unit": "wt%/atm^0.5"}, {"material": "flibe"}])
def test_conversions_left_to_a_maintainer(data, change):
    with pytest.raises(ContributionError) as e:
        contribute.new_record({**FRACTION, **change}, data, fetch=fetch)
    assert e.value.maintainer


@pytest.mark.parametrize("unit, stored", [
    ("mol/(m s √Pa)", "mol/(m s Pa^0.5)"),
    ("mol/(m s Pa^1/2)", "mol/(m s Pa^0.5)"),
    ("mol/m/s/sqrt(bar)", "mol/m/s/bar^0.5"),
])
def test_square_roots_in_units(unit, stored):
    assert contribute.parse_unit(unit) == (stored, unit)


def test_the_change_form_cannot_add_a_conversion(data):
    contribute.new_record({**GAS_LAW, "pre_exp_unit": "mol/m/s/Pa^0.5"}, data, fetch=fetch).write(data)
    change = {"record": "htm:Ni-P-H-doe2025", "kind": "Change the values", "reason": "wrong unit"}
    with pytest.raises(ContributionError) as e:
        contribute.change_record({**change, "pre_exp_unit": "m^3(STP)/m/s/Pa^0.5"}, data)
    assert e.value.maintainer
    c = contribute.change_record({**change, "pre_exp_unit": "cm^3(STP)/m/s/Pa^0.5"}, data)
    assert _record(c)["reported"]["pre_exp"]["unit"] == "ccSTP/m/s/Pa^0.5"


def test_written_record_builds_and_loads(data):
    contribute.new_record(FRAUENFELDER, data, author="janedoe", issue=42, fetch=fetch).write(data)
    db = build.build(data)
    rec = next(r for r in db["records"] if r["id"] == "htm:W-D-H-doe2025")
    assert rec["normalized"]["pre_exp"]["value"] == pytest.approx(4.1e-7)


def test_new_points_record_from_github_body(data):
    body = (HERE / "contrib" / "new-record-points.md").read_text(encoding="utf-8")
    issue = {"number": 7, "body": body, "user": {"login": "janedoe"}, "labels": [{"name": "new-record"}]}
    result = contribute.from_issue(issue, data, fetch=fetch)
    assert result["ok"], result["comment"]
    assert result["files"] == [
        "data/records/Ni-D-D-doe2025.yaml",
        "data/records/Ni-D-D-doe2025.csv",
        "data/sources/doe2025.yaml",
    ]
    rec = yaml.safe_load((data / "records" / "Ni-D-D-doe2025.yaml").read_text(encoding="utf-8"))
    assert rec["reported"]["x"] == {"column": 0, "quantity": "inverse_temperature", "unit": "1/K", "factor": 1000.0}
    assert rec["reported"]["y"] == {"column": 1, "quantity": "value", "unit": "m^2/s", "scale": "log10"}
    assert rec["reported"]["author_fit"]["pre_exp"]["unit_as_printed"] == "m2.s-1"
    assert rec["curation"]["contributed_by"] == ["github:janedoe"]
    assert (data / "records" / "Ni-D-D-doe2025.csv").read_text(encoding="utf-8").startswith("2.0,-11.03182\n")
    assert "Closes #7." in result["pr_body"] and "```yaml" in result["pr_body"]
    assert "`/verify all`" in result["pr_body"]
    db = build.build(data)
    n = next(r for r in db["records"] if r["id"] == "htm:Ni-D-D-doe2025")["normalized"]
    assert n["selected"] == "author_fit"
    assert n["act_energy"]["value"] == pytest.approx(0.4, rel=1e-3)


def test_new_record_with_uncertainties(data):
    fields = {**FRAUENFELDER, "pre_exp_pm": "± 0.3e-3", "act_energy_pm": "5 %", "meaning": "standard deviation"}
    c = contribute.new_record(fields, data, fetch=fetch)
    rep = _record(c)["reported"]
    assert rep["pre_exp_uncertainty"] == {"value": 3e-4, "unit": "cm^2/s", "meaning": "std"}
    assert rep["act_energy_uncertainty"] == {"value": 5.0, "unit": "percent", "kind": "relative", "meaning": "std"}
    assert "3.8e-07 to 4.4e-07 (standard deviation)" in c.summary

    del fields["meaning"]
    with pytest.raises(ContributionError, match="What the uncertainties are.* is empty"):
        contribute.new_record(fields, data, fetch=fetch)
    with pytest.raises(ContributionError, match="cannot read `small`"):
        contribute.new_record({**fields, "meaning": "standard deviation", "pre_exp_pm": "small"}, data, fetch=fetch)


BARS = "2.0, -11.0, -11.2, -10.9\n1.6, -10.3, -, -\n1.4, -9.9, -10, -9.8\n1.2, -9.5, -9.6, -9.4"


def test_new_points_with_error_bars(data):
    fields = _points_fields(
        points=BARS, form="Data points", error_bars="where the bar ends (bottom then top)", meaning="the paper does not say"
    )
    c = contribute.new_record(fields, data, fetch=fetch)
    rep = _record(c)["reported"]
    assert rep["y_error"] == {"columns": [2, 3], "given_as": "positions", "meaning": "not_stated"}
    assert c.files["records/Ni-D-D-doe2025.csv"].splitlines()[1] == "1.6,-10.3,,"
    assert "| Error bars | the paper does not say |" in c.summary

    # extra columns without a word on what they are: maybe decimal commas
    with pytest.raises(ContributionError, match="Error bar columns"):
        contribute.new_record(_points_fields(points=BARS, form="Data points"), data, fetch=fetch)
    with pytest.raises(ContributionError, match="take two columns"):
        contribute.new_record({**fields, "points": "2.0, -11, -11.2\n1.6, -10, -11"}, data, fetch=fetch)


def _points_fields(**extra):
    body = (HERE / "contrib" / "new-record-points.md").read_text(encoding="utf-8")
    fields = contribute.parse_issue_body(body, contribute.new_record_form(["nickel"]))
    fields.update(extra)
    return fields


def test_disagreeing_fit_asks_the_contributor_to_choose(data):
    with pytest.raises(ContributionError, match="If the points and the authors' fit disagree"):
        contribute.new_record(_points_fields(pre_exp="3e-7"), data, fetch=fetch)
    c = contribute.new_record(
        _points_fields(pre_exp="3e-7", fit_choice="Use HTM's fit of the points", fit_note="the fit is for another sample"),
        data,
        fetch=fetch,
    )
    assert _record(c)["reported"]["selected"] == "htm_refit"


def test_all_problems_are_reported_at_once(data):
    fields = dict(FRAUENFELDER, property="Solubility", pre_exp="", pre_exp_unit="bananas", t_max="900")
    fields["pre_exp"] = None
    with pytest.raises(ContributionError) as e:
        contribute.new_record(fields, data, fetch=fetch)
    text = e.value.markdown()
    assert "**Law**" in text and "**Pre-exponential factor** is empty" in text
    assert "lowest temperature must be below" in text
    assert not e.value.maintainer


def test_unknown_material_suggests_close_ones(data):
    with pytest.raises(ContributionError, match="Did you mean `tungsten`"):
        contribute.new_record(dict(FRAUENFELDER, material="tungstem"), data, fetch=fetch)


# --- a material that HTM does not have ----------------------------------------------

ERBIA = {
    **FRAUENFELDER,
    "material": contribute.OTHER_MATERIAL,
    "material_name": "Erbium oxide",
    "material_kind": "ceramic or compound",
    "material_formula": "Er₂O₃",
}
CNA9 = {
    **FRAUENFELDER,
    "material": contribute.OTHER_MATERIAL,
    "material_name": "CNA9",
    "material_kind": "steel",
    "material_description": "Fe-8.7Cr-1.0W (wt.%),\n normalised | tempered",
}


def _material(contribution):
    (rel,) = [r for r in contribution.files if r.startswith("materials/")]
    return rel, yaml.safe_load(contribution.files[rel])


def test_a_new_compound(data):
    c = contribute.new_record(ERBIA, data, issue=5, fetch=fetch)
    assert c.record_id == "htm:Er2O3-D-H-doe2025"
    assert _material(c) == ("materials/erbium_oxide.yaml", {
        "id": "erbium_oxide", "code": "Er2O3", "name": "Erbium oxide", "families": ["ceramic", "compound"],
        "composition": {"Er": 40.0, "O": 60.0}, "formula_units": {"Er2O3": 100},
    })
    rec = _record(c)
    assert rec["material"] == "erbium_oxide"
    assert any("new material `erbium_oxide`" in f for f in rec["curation"]["flags"])
    assert "Check it before merging" in c.summary and "Er 40, O 60" in c.summary
    c.write(data)
    db = build.build(data)
    assert next(m for m in db["materials"] if m["id"] == "erbium_oxide")["code"] == "Er2O3"


def test_a_new_steel(data):
    c = contribute.new_record(CNA9, data, fetch=fetch)
    assert _material(c)[1] == {
        "id": "cna9", "code": "CNA9", "name": "CNA9", "families": ["steel", "alloy", "metal"],
        "note": "Fe-8.7Cr-1.0W (wt.%), normalised | tempered",
    }
    c = contribute.new_record({**CNA9, "material_name": "cold rolled 9Cr steel"}, data, fetch=fetch)
    assert (_material(c)[1]["id"], _material(c)[1]["code"]) == ("cold_rolled_9cr_steel", "ColdRolled9CrSteel")
    c = contribute.new_record({**CNA9, "material_code": "CNA9b"}, data, fetch=fetch)
    assert c.record_id == "htm:CNA9b-D-H-doe2025"


def test_a_new_pure_metal_has_a_molar_mass(data):
    fields = {
        **FRACTION, "material": contribute.OTHER_MATERIAL, "material_name": "Hafnium", "material_kind": "pure metal",
        "material_formula": "Hf", "density": "13.3 g/cm^3",
    }
    c = contribute.new_record(fields, data, fetch=fetch)
    assert _material(c)[1]["symbol"] == "Hf" and _material(c)[1]["composition"] == {"Hf": 100.0}
    expected = 0.02 * 13.3e6 / 178.486 / 101325**0.5 * PARTICLES
    assert _built_from(c, data)["normalized"]["pre_exp"]["value"] == pytest.approx(expected, rel=1e-4)


def test_a_new_element_that_is_not_a_metal(data):
    fields = {**ERBIA, "material_name": "Boron", "material_kind": "other element (boron or silicon)", "material_formula": "B"}
    c = contribute.new_record(fields, data, fetch=fetch)
    assert c.record_id == "htm:B-D-H-doe2025"
    material = _material(c)[1]
    assert material["families"] == ["non-metal"] and material["composition"] == {"B": 100.0}
    with pytest.raises(contribute.ContributionError, match="not the symbol of one element"):
        contribute.new_record({**fields, "material_formula": "B4C"}, data, fetch=fetch)


def test_two_records_of_the_same_new_material(data):
    """Their pull requests can be merged in any order; later ones find the material"""
    first = contribute.new_record(ERBIA, data, issue=5, fetch=fetch)
    second = contribute.new_record({**ERBIA, "isotope": "D", "pre_exp": "3e-3"}, data, author="x", issue=6, fetch=fetch)
    rel = "materials/erbium_oxide.yaml"
    assert first.files[rel] == second.files[rel]
    first.write(data)
    third = contribute.new_record({**ERBIA, "isotope": "T"}, data, issue=7, fetch=fetch)
    assert rel not in third.files and _record(third)["material"] == "erbium_oxide"


@pytest.mark.parametrize("name, material", [
    ("Tungsten", "tungsten"), ("EUROFER 97", "eurofer_97"), ("316L Steel", "316l_steel"), ("Li17Pb83", "lipb"),
    ("Kanthal APMT", "apmt"),
])
def test_a_new_material_that_htm_has(data, name, material):
    c = contribute.new_record({**CNA9, "material_name": name}, data, fetch=fetch)
    assert _record(c)["material"] == material
    assert not any(f.startswith("materials/") for f in c.files)
    assert any("no material is added" in w for w in c.warnings)


def test_a_name_close_to_another_is_a_warning(data):
    c = contribute.new_record({**CNA9, "material_name": "316 steel"}, data, fetch=fetch)
    assert _record(c)["material"] == "316_steel"
    assert any("`316l_steel`" in w for w in c.warnings)


@pytest.mark.parametrize("fields, message", [
    ({**ERBIA, "material_name": None}, "**Name of the new material** is empty"),
    ({**ERBIA, "material_name": "???"}, "with latin letters"),
    ({**ERBIA, "material_kind": None}, "**Kind of material** is empty"),
    ({**ERBIA, "material_formula": None}, "**Description of the material** is empty"),
    ({**ERBIA, "material_formula": "er2o3"}, "cannot read `er2o3`"),
    ({**ERBIA, "material_formula": "Er0O3"}, "cannot read `Er0O3`"),
    ({**ERBIA, "material_formula": "Xx2O3"}, "`Xx` in `Xx2O3` is not an element"),
    ({**ERBIA, "material_kind": "pure metal"}, "not the symbol of one element"),
    ({**ERBIA, "material_kind": "pure metal", "material_formula": None}, "give the symbol of the metal"),
    ({**CNA9, "material_formula": "Fe91Cr9"}, "an alloy has none"),
    ({**CNA9, "material_code": "CNA-9"}, "only have letters and digits"),
    ({**CNA9, "material_code": "ss316l"}, "is the code of `316l_steel`"),
])
def test_what_a_new_material_misses_is_asked_for(data, fields, message):
    with pytest.raises(ContributionError) as e:
        contribute.new_record(fields, data, fetch=fetch)
    assert len(e.value.problems) == 1, e.value.problems
    assert message in e.value.problems[0]
    assert not e.value.maintainer


def test_an_issue_with_the_former_wording_is_told_what_to_add(data):
    with pytest.raises(ContributionError) as e:
        contribute.new_record({**FRAUENFELDER, "material": "other (describe it in the notes)"}, data, fetch=fetch)
    assert "**Name of the new material** is empty." in e.value.problems
    assert not e.value.maintainer


def test_the_issue_of_a_new_material_adds_its_file(data):
    form = contribute.new_record_form(contribute._materials(data))
    issue = {"number": 8, "body": contribute.render_issue_body(form, ERBIA), "user": {"login": "x"}, "labels": []}
    result = contribute.from_issue(issue, data, fetch=fetch)
    assert result["ok"], result["comment"]
    assert "data/materials/erbium_oxide.yaml" in result["files"]
    assert "<code>data/materials/erbium_oxide.yaml</code>" in result["pr_body"]
    assert "erbium_oxide" in contribute.form_yaml("new", data)


def test_unit_of_the_wrong_kind_is_caught_by_the_build(data):
    with pytest.raises(ContributionError, match="not compatible with a diffusivity"):
        contribute.new_record(dict(FRAUENFELDER, pre_exp_unit="mol/m^3/Pa^0.5"), data, fetch=fetch)


def test_known_doi_reuses_the_source_and_suffixes_the_id(data):
    def no_fetch(doi):
        raise AssertionError("the source file exists, doi.org must not be called")

    c = contribute.new_record(dict(FRAUENFELDER, doi="https://doi.org/10.1116/1.1492699"), data, fetch=no_fetch)
    assert c.record_id == "htm:W-D-H-frauenfelder1969-b"
    assert not any(rel.startswith("sources/") for rel in c.files)
    assert any("htm:W-D-H-frauenfelder1969" in w for w in c.warnings)


def test_unknown_doi(data):
    def not_found(doi):
        raise urllib.error.HTTPError("https://doi.org/" + doi, 404, "Not Found", {}, io.BytesIO())

    with pytest.raises(ContributionError, match="doi.org does not know"):
        contribute.new_record(FRAUENFELDER, data, fetch=not_found)


def test_failed_issue_gives_a_comment_and_writes_nothing(data):
    form = contribute.new_record_form(contribute._materials(data))
    body = contribute.render_issue_body(form, dict(FRAUENFELDER, pre_exp_unit="bananas"))
    issue = {"number": 3, "body": body, "user": {"login": "x"}, "labels": [{"name": "new-record"}]}
    result = contribute.from_issue(issue, data, fetch=fetch)
    assert not result["ok"]
    assert result["comment"].startswith(contribute.MARKER) and "bananas" in result["comment"]
    assert not (data / "records" / "W-D-H-doe2025.yaml").exists()


# --- editing the issue by hand -------------------------------------------------------------------


def test_options_are_listed_in_the_issue_text(data):
    """The form is gone when an issue is edited: the options of each dropdown are in a comment"""
    form = contribute.new_record_form(contribute._materials(data))
    body = contribute.render_issue_body(form, FRAUENFELDER)
    annotated = contribute.annotate_issue_body(body, form)
    assert annotated.count(contribute._HINT_START) == sum(i.get("type") == "dropdown" for i in form["body"])
    law = annotated.split("### Law\n")[1].split("###")[0]
    assert "Henry's law (pressure)\n" in law and law.strip().endswith(NA)
    assert "_No response_ to leave it empty" not in law  # required
    assert "_No response_ to leave it empty" in annotated.split("### x column\n")[1].split("###")[0]
    assert "tungsten" in annotated.split("### Material\n")[1].split("-->")[0]
    # the answers read the same, and a second pass changes nothing
    assert contribute.parse_issue_body(annotated, form) == contribute.parse_issue_body(body, form)
    assert contribute.annotate_issue_body(annotated, form) == annotated
    assert contribute.annotate_issue_body(annotated.replace("\n", "\r\n"), form) == annotated


def test_annotation_follows_the_form_and_leaves_the_rest(data):
    form = contribute.change_record_form()
    body = "Some text\n\n### Law\n\nHenry's law (pressure)\n\n### Notes\n\n### Law\n\nnot a field\n\n### Law\n\nagain"
    annotated = contribute.annotate_issue_body(body, form)
    assert annotated.count(contribute._HINT_START) == 1  # only the first field of a label is read
    assert annotated.startswith("Some text\n\n### Law\n\n<!-- Options") and annotated.endswith("\n\n### Law\n\nagain")
    # options that changed since (a new material) replace the old note
    old = annotated.replace("Henry's law (pressure)\n", "Henry's law (pressure)\nAn option that is gone\n", 1)
    assert contribute.annotate_issue_body(old, form) == annotated


def test_from_issue_gives_the_annotated_body_once(data):
    form = contribute.new_record_form(contribute._materials(data))
    body = contribute.render_issue_body(form, dict(FRAUENFELDER, pre_exp_unit="bananas"))
    issue = {"number": 3, "body": body, "user": {"login": "x"}, "labels": [{"name": "new-record"}]}
    result = contribute.from_issue(issue, data, fetch=fetch)
    assert not result["ok"] and "note above the answer" in result["comment"]
    assert result["body"] == contribute.annotate_issue_body(body, form)
    again = contribute.from_issue(dict(issue, body=result["body"].replace("\n", "\r\n")), data, fetch=fetch)
    assert again["body"] is None and again["comment"] == result["comment"]
    fixed = result["body"].replace("bananas", "cm^2/s")
    done = contribute.from_issue(dict(issue, body=fixed), data, fetch=fetch)
    assert done["ok"] and done["body"] is None


@pytest.mark.parametrize(
    "field,typed,stored",
    [
        ("property", "diffusivity", "diffusivity"),
        ("property", " Recombination  coefficient ", "recombination_coeff"),
        ("law", "sieverts", "sieverts"),
        ("law", "Sieverts\u2019 law (pressure^0.5)", "sieverts"),
        ("law", "henry's law", "henry"),
        ("isotope", "`d`", "D"),
        ("method", "Gas-Permeation", "gas-permeation"),
        ("form", "arrhenius", "arrhenius"),
    ],
)
def test_typed_answers_are_read_leniently(data, field, typed, stored):
    fields = dict(FRAUENFELDER, **{field: typed})
    if field == "property" and stored != "diffusivity":
        fields.update(pre_exp_unit="m^4/s/particle")
    if field == "law":
        fields.update(property="Solubility", pre_exp_unit="mol/m^3/Pa^0.5" if stored == "sieverts" else "mol/m^3/Pa")
    rec = _record(contribute.new_record(fields, data, author="x", issue=1, fetch=fetch))
    assert (rec["reported"]["form"] if field == "form" else rec[field]) == stored


def test_match_option():
    match = contribute.match_option
    assert match("data points", contribute.FORMS) == "Data points"  # the exact option before a longer one
    assert match("Use", contribute.FIT_CHOICES) is None  # two options start with it
    assert match("T", contribute.X_AXES) is None
    assert match("t (\u00baC)", contribute.X_AXES) == "T (\u00b0C)"
    assert match("log10", contribute.Y_SCALES) == "log10(value)"
    assert match("He", ["H", "D", "T"]) is None
    assert match("Tungsten", ["tungsten", "tungsten_carbide"], prefix=False) == "tungsten"
    assert match("tung", ["tungsten"], prefix=False) is None


def test_wrong_answers_list_the_options(data):
    fields = dict(FRAUENFELDER, isotope="He", method="permeation", material="Tungstn", form=None)
    with pytest.raises(ContributionError) as e:
        contribute.new_record(fields, data, fetch=fetch)
    text = e.value.markdown()
    assert "**Isotope**: `He` is not one of the options. Type one of: `H`, `D`, `T`." in text
    assert "**Method**: `permeation` is not one of the options. Did you mean `gas-permeation`" in text
    assert "**Material**: `Tungstn` is not in HTM. Did you mean `tungsten`" in text
    assert "**What the paper gives** is empty. Type one of: `An Arrhenius law" in text


# --- changes to records --------------------------------------------------------------------------


@pytest.fixture
def built(data):
    return {r["id"]: r for r in build.build(data)["records"]}


@pytest.mark.parametrize(
    "record_id",
    ["htm:W-D-H-frauenfelder1969", "htm:W-D-H-heinola2010", "htm:Ag-S-H-mclellan1973", "htm:Li50Pb50-S-H-schumacher1990"],
)
def test_prefilled_change_form_changes_nothing(data, built, record_id):
    """The explorer prefills the form with the current values: submitting it as is must not edit anything"""
    fields = contribute.prefill_change(built[record_id])
    fields["reason"] = "just looking"
    with pytest.raises(ContributionError, match="Nothing differs"):
        contribute.change_record(fields, data, author="x", issue=1)


def test_the_change_form_shows_what_the_explorer_prefills(built):
    """GitHub does not prefill dropdowns from the address: each dropdown the explorer
    prefills must show that option by default"""
    fields = contribute.prefill_change(built["htm:W-D-H-frauenfelder1969"])
    for item in contribute.change_record_form()["body"]:
        if item["type"] == "dropdown" and item["id"] in fields:
            a = item["attributes"]
            assert a["options"][a["default"]] == fields[item["id"]]


def test_prefill_survives_the_issue_body(built):
    """Prefilled values go through GitHub's markdown and come back the same"""
    fields = contribute.prefill_change(built["htm:Li50Pb50-S-H-schumacher1990"])
    form = contribute.change_record_form()
    assert contribute.parse_issue_body(contribute.render_issue_body(form, fields), form) == {
        **{i["id"]: None for i in form["body"] if i.get("id")},
        **fields,
    }


def test_change_a_unit(data, built):
    fields = contribute.prefill_change(built["htm:W-D-H-frauenfelder1969"])
    old_unit = built["htm:W-D-H-frauenfelder1969"]["reported"]["pre_exp"]["unit"]
    fields.update(pre_exp_unit="mm^2/s", reason="Table 2 prints mm^2/s, not cm^2/s")
    c = contribute.change_record(fields, data, author="janedoe", issue=9)
    rec = _record(c)
    assert rec["reported"]["pre_exp"]["unit"] == "mm^2/s"
    assert "changed through issue #9 (Table 2 prints mm^2/s, not cm^2/s)" in rec["curation"]["flags"][-1]
    assert "github:janedoe" in rec["curation"]["contributed_by"]
    assert f"| Pre-exponential factor | 0.0041 {old_unit} | 0.0041 mm^2/s |" in c.summary
    assert "EXPECTED_DIFFERENCES" not in c.summary  # hand-written, not migrated


def test_change_only_the_unit_from_an_issue(data, built):
    """Issue #320: the explorer prefills the id and the current values; the contributor fills in one field"""
    form = contribute.change_record_form()
    fields = contribute.prefill_change(built["htm:W-D-H-frauenfelder1969"])
    fields.update(pre_exp_unit="m2/s", reason="the unit in the paper is a typo")
    parsed = contribute.parse_issue_body(contribute.render_issue_body(form, fields), form)
    rec = _record(contribute.change_record(parsed, data, issue=320))
    assert rec["reported"]["pre_exp"] == {"value": 4.1e-3, "unit": "m^2/s", "unit_as_printed": "m2/s"}
    assert rec["reported"]["act_energy"]["unit"] == "cal/mol"


def test_editing_the_current_values_box_changes_nothing(data, built):
    fields = contribute.prefill_change(built["htm:W-D-H-frauenfelder1969"])
    fields.update(current="pre_exp: 1", reason="x")
    with pytest.raises(ContributionError, match="Nothing differs"):
        contribute.change_record(fields, data)


def test_points_turn_an_arrhenius_record_into_points_with_the_fit(data, built):
    """Issue #320: the contributor adds the points of Table 2 to a record that only had the law"""
    fields = contribute.prefill_change(built["htm:W-D-H-frauenfelder1969"])
    T = [1100.0, 1500.0, 2000.0, 2400.0]
    law = built["htm:W-D-H-frauenfelder1969"]["normalized"]
    D = [law["pre_exp"]["value"] * math.exp(-law["act_energy"]["value"] / (8.617333262e-5 * t)) for t in T]
    fields.update(points="\n".join(f"{t}, {d}" for t, d in zip(T, D)), x_axis="T (K)", y_unit="m^2/s",
                  digitised_from="Table 2", reason="Table 2 gives the points")
    c = contribute.change_record(fields, data, issue=320)
    rec = _record(c)
    assert rec["reported"]["form"] == "points" and rec["reported"]["file"] == "W-D-H-frauenfelder1969.csv"
    assert rec["reported"]["author_fit"]["pre_exp"]["unit"] == "cm^2/s"
    assert rec["reported"]["author_fit"]["range"] == {"value": [1100.0, 2400.0], "unit": "K"}
    assert c.files["records/W-D-H-frauenfelder1969.csv"].startswith("1100.0,")
    contribute.Contribution("", "", "", "", c.files).write(data)
    n = next(r for r in build.build(data)["records"] if r["id"] == "htm:W-D-H-frauenfelder1969")["normalized"]
    assert n["selected"] == "author_fit"  # same law as before
    assert n["pre_exp"]["value"] == pytest.approx(law["pre_exp"]["value"])


def test_points_for_a_record_with_transformations_need_a_maintainer(data):
    fields = {"record": "htm:W-D-H-heinola2010", "kind": "Change the values", "reason": "Fig. 2 gives points",
              "points": "300, 1e-9\n400, 2e-9", "x_axis": "T (K)", "y_unit": "m^2/s"}
    with pytest.raises(ContributionError) as e:
        contribute.change_record(fields, data)
    assert e.value.maintainer


def test_change_adds_the_range_and_drops_the_assumed_one(data, built):
    fields = contribute.prefill_change(built["htm:W-D-H-heinola2010"])
    fields.update(t_min="300", t_max="2500", t_unit="K", reason="Fig. 4 spans 300 to 2500 K")
    rec = _record(contribute.change_record(fields, data, issue=2))
    assert rec["reported"]["range"] == {"value": [300.0, 2500.0], "unit": "K"}
    assert not any(t["op"] == "assume_range" for t in rec.get("transformations", []))


def test_change_points_of_a_migrated_record(data, built):
    fields = contribute.prefill_change(built["htm:Ag-S-H-mclellan1973"])
    fields.update(points="941, 0.6\n921, 0.58\n881, 0.41", reason="re-digitised Fig. 2")
    c = contribute.change_record(fields, data, issue=5)
    assert c.files["records/Ag-S-H-mclellan1973.csv"] == "941.0,0.6\n921.0,0.58\n881.0,0.41\n"
    assert "EXPECTED_DIFFERENCES" in c.summary


def test_points_keep_the_uncertainties_of_the_printed_law(data, built):
    fields = {"record": "W-D-H-frauenfelder1969", "kind": "Change the values", "reason": "Table 2",
              "pre_exp_pm": "0.5e-3", "meaning": "standard error"}
    contribute.change_record(fields, data).write(data)
    law = built["htm:W-D-H-frauenfelder1969"]["normalized"]
    D = {t: law["pre_exp"]["value"] * math.exp(-law["act_energy"]["value"] / (8.617333262e-5 * t)) for t in (1100, 1700, 2400)}
    fields = {"record": "W-D-H-frauenfelder1969", "kind": "Change the values", "reason": "Table 2 gives the points",
              "points": "\n".join(f"{t}, {d}" for t, d in D.items()), "x_axis": "T (K)", "y_unit": "m^2/s"}
    rep = _record(contribute.change_record(fields, data))["reported"]
    assert rep["form"] == "points"
    assert rep["author_fit"]["pre_exp_uncertainty"]["meaning"] == "std_error"


def test_an_uncertainty_follows_the_unit_of_its_value(data):
    fields = {"record": "W-D-H-frauenfelder1969", "kind": "Change the values", "reason": "Table 2",
              "pre_exp_pm": "0.5e-3", "meaning": "standard error"}
    contribute.change_record(fields, data).write(data)
    fields = {"record": "W-D-H-frauenfelder1969", "kind": "Change the values", "reason": "unit", "pre_exp_unit": "mm^2/s"}
    rep = _record(contribute.change_record(fields, data))["reported"]
    assert (rep["pre_exp"]["unit"], rep["pre_exp_uncertainty"]["unit"]) == ("mm^2/s", "mm^2/s")


def test_change_error_bars(data):
    fields = {"record": "Ag-S-H-mclellan1973", "kind": "Change the values", "reason": "bars of Fig. 2",
              "points": "941, 0.6, 0.1\n921, 0.58, 0.1\n881, 0.41, 0.1",
              "error_bars": "the length of the bar (plus or minus)", "meaning": "standard deviation"}
    c = contribute.change_record(fields, data)
    assert _record(c)["reported"]["y_error"] == {"columns": [2], "given_as": "plus_minus", "meaning": "std"}
    c.write(data)

    # only what they mean
    only = {"record": "Ag-S-H-mclellan1973", "kind": "Change the values", "reason": "p. 3", "meaning": "standard error"}
    c = contribute.change_record(only, data)
    assert _record(c)["reported"]["y_error"]["meaning"] == "std_error"
    assert "| What the uncertainties are | standard deviation | standard error |" in c.summary

    # new points without bars: the old bars go, and it is said
    fields = {**only, "points": "941, 0.6\n921, 0.58\n881, 0.41"}
    del fields["meaning"]
    c = contribute.change_record(fields, data)
    assert "y_error" not in _record(c)["reported"]
    assert "| Error bars | the length of the bar (plus or minus), standard deviation | none |" in c.summary


def test_meaning_without_any_uncertainty(data):
    fields = {"record": "W-D-H-frauenfelder1969", "kind": "Change the values", "reason": "r", "meaning": "standard error"}
    with pytest.raises(ContributionError, match="the record has none"):
        contribute.change_record(fields, data)


def test_flag_only(data, built):
    fields = {"record": "W-D-H-frauenfelder1969", "kind": "Only flag it for a verifier", "reason": "Is it  really\n 1100 K?"}
    c = contribute.change_record(fields, data, issue=11)
    rec = _record(c)
    assert rec["curation"]["flags"][-1] == "issue #11: Is it really 1100 K?"
    original = (build.DATA_DIR / "records" / "W-D-H-frauenfelder1969.yaml").read_text(encoding="utf-8")
    assert rec["reported"] == yaml.safe_load(original)["reported"]


def test_a_flag_makes_a_verified_record_a_draft_again(data):
    path = data / "records" / "W-D-H-frauenfelder1969.yaml"
    content = yaml.safe_load(path.read_text(encoding="utf-8"))
    checked = {"by": "github:jane", "date": "2026-12-16", "note": "ok"}
    content["curation"] = {"status": "verified", "verifications": [checked]}
    path.write_text(yaml.safe_dump(content, sort_keys=False), encoding="utf-8")
    fields = {"record": "W-D-H-frauenfelder1969", "kind": "Only flag it for a verifier", "reason": "Is it 1100 K?"}
    curation = _record(contribute.change_record(fields, data, issue=11))["curation"]
    assert curation["status"] == "draft"
    assert curation["flags"] == ["issue #11: Is it 1100 K?"]
    assert len(curation["verifications"]) == 1


DEPRECATE = {"record": "W-D-H-frauenfelder1969", "kind": "Propose to deprecate it", "reason": "Not a  bulk\n value"}


def test_deprecate(data):
    path = data / "records" / "W-D-H-frauenfelder1969.yaml"
    original = yaml.safe_load(path.read_text(encoding="utf-8"))
    before = build.build(data)
    fields = {**DEPRECATE, "replaced_by": "`W-D-H-esteban2001`"}
    c = contribute.change_record(fields, data, author="jane", issue=12)
    assert c.title == "Deprecate htm:W-D-H-frauenfelder1969 (issue #12)"
    rec = _record(c)
    deprecated = rec["curation"].pop("deprecated")
    assert deprecated.pop("date")
    assert deprecated == {"reason": "Not a bulk value", "replaced_by": "htm:W-D-H-esteban2001"}
    assert rec == original  # nothing else changes: values, status, flags, contributors
    c.write(data)
    text = report.report_markdown(before, build.build(data))
    assert "`htm:W-D-H-frauenfelder1969`: Not a bulk value" in text
    assert "use `htm:W-D-H-esteban2001` instead" in text
    with pytest.raises(ContributionError, match="already deprecated"):
        contribute.change_record(DEPRECATE, data)
    with pytest.raises(ContributionError, match="is deprecated too"):
        contribute.change_record(
            {**DEPRECATE, "record": "W-D-H-esteban2001", "replaced_by": "W-D-H-frauenfelder1969"}, data
        )


def test_a_verified_record_stays_verified_when_deprecated(data):
    path = data / "records" / "W-D-H-frauenfelder1969.yaml"
    content = yaml.safe_load(path.read_text(encoding="utf-8"))
    content["curation"] = {"status": "verified", "verifications": [{"by": "github:jane", "date": "2026-12-16"}]}
    path.write_text(yaml.safe_dump(content, sort_keys=False), encoding="utf-8")
    assert _record(contribute.change_record(DEPRECATE, data))["curation"]["status"] == "verified"


@pytest.mark.parametrize(
    "extra,message",
    [
        ({"replaced_by": "W-D-H-nobody2000"}, "Record to use instead.*there is no record"),
        ({"replaced_by": "W-D-H-frauenfelder1969"}, "cannot replace itself"),
        ({"kind": "Change the values", "replaced_by": "W-D-H-esteban2001"}, "only for a record to deprecate"),
    ],
)
def test_wrong_deprecations(data, extra, message):
    with pytest.raises(ContributionError, match=message):
        contribute.change_record({**DEPRECATE, **extra}, data)


def test_deprecating_an_input_of_another_record_needs_a_maintainer(data):
    law = {"property": "permeability", "law": "sieverts", "material": "tungsten", "isotope": "H", "method": "unknown"}
    rep = {"form": "derived", "origin": "htm", "rationale": "test",
           "factors": [{"record": f"htm:W-{p}-H-esteban2001", "power": 1} for p in "DS"]}
    source = yaml.safe_load((data / "records" / "W-D-H-esteban2001.yaml").read_text(encoding="utf-8"))["source"]
    content = {"id": "htm:W-P-H-esteban2001-z", **law, "source": source, "reported": rep, "curation": {"status": "draft"}}
    (data / "records" / "W-P-H-esteban2001-z.yaml").write_text(yaml.safe_dump(content), encoding="utf-8")
    with pytest.raises(ContributionError, match="computed from deprecated") as e:
        contribute.change_record({**DEPRECATE, "record": "W-D-H-esteban2001"}, data)
    assert e.value.maintainer


def test_change_unknown_record(data):
    with pytest.raises(ContributionError, match="Did you mean `htm:W-D-H-frauenfelder1969`"):
        contribute.change_record({"record": "htm:W-D-H-frauenfelder1996", "kind": "Change the values", "reason": "x"}, data)


def test_change_of_a_derived_record_needs_a_maintainer(data):
    derived = next(
        (p for p in (build.DATA_DIR / "records").glob("*.yaml") if "form: derived" in p.read_text(encoding="utf-8")), None
    )
    if derived is None:
        pytest.skip("no derived record")
    shutil.copy(derived, data / "records")
    for rec in yaml.safe_load(derived.read_text(encoding="utf-8"))["reported"]["factors"]:
        for f in (build.DATA_DIR / "records").glob(rec["record"].removeprefix("htm:") + ".*"):
            shutil.copy(f, data / "records")
    fields = {"record": derived.stem, "kind": "Change the values", "reason": "wrong", "pre_exp": "1", "pre_exp_unit": "m^2/s"}
    with pytest.raises(ContributionError) as e:
        contribute.change_record(fields, data)
    assert e.value.maintainer


# --- the record report ------------------------------------------------------------------------------------


def test_report_on_a_new_and_a_changed_record(data, tmp_path):
    base = build.build(data)
    contribute.new_record(dict(FRAUENFELDER, pre_exp_unit="m^2/s"), data, fetch=fetch).write(data)  # 10^4 too high
    built_ = {r["id"]: r for r in base["records"]}
    fields = contribute.prefill_change(built_["htm:W-D-H-frauenfelder1969"])
    contribute.change_record(dict(fields, act_energy="9500", reason="typo"), data).write(data)
    head = build.build(data)

    d = report.diff(base, head)
    assert [r["id"] for r in d["added"]] == ["htm:W-D-H-doe2025"]
    assert [h["id"] for _, h in d["changed"]] == ["htm:W-D-H-frauenfelder1969"]

    names = report.write_plots(base, head, tmp_path / "plots")
    assert sorted(names.values()) == ["W-D-H-doe2025.png", "W-D-H-frauenfelder1969.png"]
    assert all((tmp_path / "plots" / n).stat().st_size > 10_000 for n in names.values())

    text = report.report_markdown(base, head, {i: f"https://example.org/{n}" for i, n in names.items()})
    assert text.startswith(report.MARKER)
    assert "1 added, 1 changed, 0 removed." in text
    assert "![htm:W-D-H-doe2025](https://example.org/W-D-H-doe2025.png)" in text
    assert "times the median" in text  # the unit mistake stands out
    assert "new source file" in text
    assert "**Changes to normalised values**" in text and "`htm:W-D-H-frauenfelder1969`" in text
    assert "`reported.act_energy.value` | 9000.0 | 9500.0" in text


def _built(reported, normalized, log=(), prop="solubility", law="sieverts"):
    return {"id": "htm:X-S-H-doe2025", "property": prop, "law": law, "isotope": "H", "material": "x",
            "reported": reported, "normalized": normalized, "transformation_log": [{"op": op} for op in log]}


SIEVERTS = "particle / meter ** 3 / pascal ** 0.5"


def test_paper_unit_of_a_law():
    rec = _built({"form": "arrhenius", "pre_exp": {"value": 2.0, "unit": "mol / m^3 / Pa^0.5"}},
                 {"selected": "reported", "pre_exp": {"value": 2.0 * 6.02214076e23, "unit": SIEVERTS}})
    factor, label = report.paper_unit(rec)
    assert factor == pytest.approx(6.02214076e23)
    assert label == "As printed (mol m$^{-3}$ Pa$^{-0.5}$)"
    # a transformation that multiplies by a constant is undone, and said
    factor, label = report.paper_unit(dict(rec, transformation_log=[{"op": "isotope_scaling"}]))
    assert label.endswith("(before isotope_scaling)")
    # an inverse is not a scale of the plotted values
    assert report.paper_unit(dict(rec, transformation_log=[{"op": "reciprocal"}])) is None


def test_paper_unit_of_points():
    rec = _built({"form": "points", "y": {"unit": "mol * m**-3 * Pa**-0.5"}},
                 {"selected": "htm_refit", "pre_exp": {"value": 1e23, "unit": SIEVERTS}})
    assert report.paper_unit(rec)[0] == pytest.approx(6.02214076e23)
    # the compiled database has no printed points to compare with
    assert report.paper_unit(dict(rec, transformation_log=[{"op": "mole_fraction_to_concentration"}])) is None
    # a unit that needs a density
    assert report.paper_unit(_built({"form": "points", "y": {"unit": "atfr / Pa^0.5"}}, {})) is None


def test_no_paper_unit_when_it_is_the_normalised_one():
    rec = _built({"form": "constant", "value": {"value": 1e-9, "unit": "m^2/s"}},
                 {"selected": "constant", "value": {"value": 1e-9, "unit": "m ** 2 / s"}}, prop="diffusivity", law=None)
    assert report.paper_unit(rec) is None
    assert report.paper_unit(_built({"form": "derived"}, {})) is None


def test_plot_in_the_paper_unit(data, tmp_path):
    db = build.build(data)
    rec = next(r for r in db["records"] if report.paper_unit(r))
    assert report.plot_record(rec, db, tmp_path / "p.png").stat().st_size > 10_000


def test_report_without_changes(data):
    db = build.build(data)
    assert "No record is added, changed or removed." in report.report_markdown(db, db)


def test_report_cli(data, tmp_path):
    db = build.build(data)
    (tmp_path / "base.json").write_text(json.dumps({**db, "records": db["records"][1:]}), encoding="utf-8")
    (tmp_path / "head.json").write_text(json.dumps(db), encoding="utf-8")
    report.main(["--base", str(tmp_path / "base.json"), "--head", str(tmp_path / "head.json"),
                 "--out", str(tmp_path / "r.md"), "--plots", str(tmp_path / "p"), "--plot-url", "https://x/y/"])
    name = db["records"][0]["id"].removeprefix("htm:")
    assert f"](https://x/y/{name}.png)" in (tmp_path / "r.md").read_text(encoding="utf-8")
