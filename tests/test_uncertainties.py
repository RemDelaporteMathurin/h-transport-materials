"""Error bars: from the records to ArrheniusProperty.band and PropertiesGroup.spread"""

import copy
import json

import numpy as np
import pytest

pytest.importorskip("pydantic")
pytest.importorskip("yaml")

import scipy.stats as stats

import h_transport_materials as htm
from h_transport_materials.records import build, compat, models, report, transforms

u = htm.ureg


@pytest.fixture(scope="module")
def registry():
    elements, materials, _, _ = build.load()
    return materials, elements


def _record(reported, prop="diffusivity", transformations=(), **extra):
    code = models.PROPERTY_CODES[prop]
    return models.Record(
        id=f"htm:W-{code}-H-test2000", property=prop, material="tungsten", isotope="H", method="unknown",
        source={"key": "test2000"}, reported=reported, transformations=list(transformations),
        curation={"status": "draft"}, **extra,
    )


def _points(tmp_path, csv, y_error, scale="linear", unit="m^2/s", factor=1.0, **extra):
    (tmp_path / "p.csv").write_text(csv)
    return {
        "form": "points", "file": "p.csv",
        "x": {"column": 0, "quantity": "temperature", "unit": "K"},
        "y": {"column": 1, "quantity": "value", "unit": unit, "scale": scale, "factor": factor},
        "y_error": y_error, **extra,
    }


def _built(record, registry, folder=None):
    return build.build_record(record, folder, *registry)["normalized"]


def _property(record, registry, folder=None):
    built = build.build_record(record, folder, *registry)
    source = {"key": "test2000", "authors": [{"family": "Test"}], "year": 2000, "title": "t"}
    return compat.to_property(built, {"tungsten": {"name": "tungsten"}}, {"test2000": source} | {None: source})


def _errors(normalized):
    e = normalized["points"]["y_error"]
    return e["low"], e["high"]


# --- error bars of the points ------------------------------------------------------


def test_positions(tmp_path, registry):
    rep = _points(tmp_path, "500,2,1,4\n600,3,2.5,3.5\n",
                  {"columns": [2, 3], "given_as": "positions", "meaning": "std"}, unit="cm^2/s")
    n = _built(_record(rep), registry, tmp_path)
    low, high = _errors(n)
    assert low == pytest.approx([1e-4, 2.5e-4])
    assert high == pytest.approx([4e-4, 3.5e-4])
    assert n["points"]["y_error"]["meaning"] == "std"


def test_positions_are_read_on_the_axis_of_the_points(tmp_path, registry):
    rep = _points(tmp_path, "500,-9,-9.5,-8\n600,-8,-8.1,-7.9\n",
                  {"columns": [2, 3], "given_as": "positions", "meaning": "not_stated"}, scale="log10")
    low, high = _errors(_built(_record(rep), registry, tmp_path))
    assert low == pytest.approx([10**-9.5, 10**-8.1])
    assert high == pytest.approx([1e-8, 10**-7.9])


@pytest.mark.parametrize("csv, columns, expected", [
    ("500,2,0.5\n600,3,1\n", [2], ([1.5, 2], [2.5, 4])),
    ("500,2,0.5,1\n600,3,1,2\n", [2, 3], ([1.5, 2], [3, 5])),
])
def test_plus_minus(tmp_path, registry, csv, columns, expected):
    rep = _points(tmp_path, csv, {"columns": columns, "given_as": "plus_minus", "meaning": "std"})
    low, high = _errors(_built(_record(rep), registry, tmp_path))
    assert (low, high) == (pytest.approx(expected[0]), pytest.approx(expected[1]))


def test_plus_minus_is_in_the_unit_of_the_value_when_y_is_a_logarithm(tmp_path, registry):
    rep = _points(tmp_path, "500,1,2\n600,2,50\n",
                  {"columns": [2], "given_as": "plus_minus", "meaning": "std"}, scale="log10")
    low, high = _errors(_built(_record(rep), registry, tmp_path))
    assert (low, high) == (pytest.approx([8, 50]), pytest.approx([12, 150]))


def test_plus_minus_shares_the_factor_of_the_column(tmp_path, registry):
    rep = _points(tmp_path, "500,2,1\n600,3,1\n",
                  {"columns": [2], "given_as": "plus_minus", "meaning": "std"}, factor=1e9)
    low, _ = _errors(_built(_record(rep), registry, tmp_path))
    assert low == pytest.approx([1e-9, 2e-9])


def test_empty_cells_are_null_and_the_json_is_strict(tmp_path, registry):
    rep = _points(tmp_path, "500,2,1,4\n600,3,,\n700,4,3,\nnan,nan,,\n",
                  {"columns": [2, 3], "given_as": "positions", "meaning": "std"})
    n = _built(_record(rep), registry, tmp_path)
    assert _errors(n) == ([1, None, 3], [4, None, None])
    json.dumps(n, allow_nan=False)


def test_reciprocal_swaps_the_ends(tmp_path, registry):
    rep = _points(tmp_path, "500,2,1,4\n600,3,2.5,\n",
                  {"columns": [2, 3], "given_as": "positions", "meaning": "std"}, unit="s/m^2")
    step = {"op": "reciprocal", "origin": "paper", "rationale": "t"}
    low, high = _errors(_built(_record(rep, transformations=[step]), registry, tmp_path))
    assert low == [pytest.approx(0.25), None]
    assert high == pytest.approx([1, 0.4])


def test_concentration_to_solubility(tmp_path, registry):
    """a transformation that reads another column, at each point"""
    rep = _points(tmp_path, "500,8,4,4\n600,9,3,9\n",
                  {"columns": [2], "given_as": "plus_minus", "meaning": "std"}, unit="mol/m^3")
    step = {"op": "concentration_to_solubility", "params": {"pressure_column": 3, "pressure_unit": "Pa"},
            "origin": "htm", "rationale": "t"}
    n = _built(_record(rep, "solubility", [step], law="sieverts"), registry, tmp_path)
    y, (low, high) = np.array(n["points"]["y"]["value"]), _errors(n)
    assert np.array(low) / y == pytest.approx([1 / 2, 2 / 3])
    assert np.array(high) / y == pytest.approx([3 / 2, 4 / 3])


@pytest.mark.parametrize("csv, y_error, message", [
    ("500,2,3,4\n600,3,2,4\n", {"columns": [2, 3], "given_as": "positions"}, "outside its own error bar, row 1"),
    ("500,2\n600,3\n", {"columns": [2], "given_as": "plus_minus"}, "no column 2"),
    ("500,2,-1\n600,3,1\n", {"columns": [2], "given_as": "plus_minus"}, "cannot be negative"),
    ("500,2,\n600,3,\n", {"columns": [2], "given_as": "plus_minus"}, "are empty"),
])
def test_wrong_error_bars_rejected(tmp_path, registry, csv, y_error, message):
    rep = _points(tmp_path, csv, {**y_error, "meaning": "std"})
    with pytest.raises(build.BuildError, match=message):
        _built(_record(rep), registry, tmp_path)


def test_inverse_of_a_bar_reaching_zero_rejected(tmp_path, registry):
    rep = _points(tmp_path, "500,2,2\n600,3,1\n",
                  {"columns": [2], "given_as": "plus_minus", "meaning": "std"}, unit="s/m^2")
    step = {"op": "reciprocal", "origin": "paper", "rationale": "t"}
    with pytest.raises(build.BuildError, match="htm:W-D-H-test2000: an uncertainty reaches zero"):
        _built(_record(rep, transformations=[step]), registry, tmp_path)


# --- printed uncertainties ---------------------------------------------------------


def _arrhenius(**extra):
    return {"form": "arrhenius", "pre_exp": {"value": 4, "unit": "cm^2/s"},
            "act_energy": {"value": 40, "unit": "kJ/mol"}, **extra}


def test_printed_uncertainties_are_normalised(registry):
    rep = _arrhenius(
        pre_exp_uncertainty={"value": 25, "unit": "percent", "kind": "relative", "meaning": "std"},
        act_energy_uncertainty={"value": 2, "unit": "kJ/mol", "meaning": "ci95"},
    )
    n = _built(_record(rep), registry)
    pre_exp, energy = n["uncertainty"]["pre_exp"], n["uncertainty"]["act_energy"]
    assert (pre_exp["low"], pre_exp["high"], pre_exp["meaning"]) == (pytest.approx(3e-4), pytest.approx(5e-4), "std")
    E = n["act_energy"]["value"]
    assert (energy["low"], energy["high"], energy["meaning"]) == (
        pytest.approx(E * 0.95), pytest.approx(E * 1.05), "ci95")


def test_energy_printed_as_a_temperature(registry):
    rep = _arrhenius(act_energy_uncertainty={"value": 100, "unit": "K", "meaning": "std"})
    rep["act_energy"] = {"value": 5000, "unit": "K"}
    n = _built(_record(rep), registry)
    assert n["uncertainty"]["act_energy"]["high"] == pytest.approx(n["act_energy"]["value"] * 1.02)


def test_log_linear_uncertainties(registry):
    rep = {
        "form": "log_linear", "base": "10", "intercept": -3, "slope": {"value": -2000, "unit": "K"}, "y_unit": "m^2/s",
        "intercept_uncertainty": {"value": 0.5, "meaning": "std"},
        "slope_uncertainty": {"value": 100, "unit": "K", "meaning": "std"},
    }
    n = _built(_record(rep), registry)
    assert n["uncertainty"]["pre_exp"]["low"] == pytest.approx(10**-3.5)
    assert n["uncertainty"]["pre_exp"]["high"] == pytest.approx(10**-2.5)
    E = n["act_energy"]["value"]
    assert n["uncertainty"]["act_energy"]["low"] == pytest.approx(E * 0.95)


def test_reciprocal_of_a_law(registry):
    rep = _arrhenius(
        act_energy_uncertainty={"value": 2, "unit": "kJ/mol", "meaning": "std"},
        value_uncertainty={"value": 2, "kind": "factor", "meaning": "not_stated"},
    )
    rep["pre_exp"]["unit"] = "s/m^2"
    n = _built(_record(rep, transformations=[{"op": "reciprocal", "origin": "paper", "rationale": "t"}]), registry)
    E = n["act_energy"]["value"]
    assert E < 0
    assert n["uncertainty"]["act_energy"]["low"] == pytest.approx(E * 1.05)
    law = n["uncertainty"]["law"]
    assert (law["low"], law["high"], law["unit"]) == (pytest.approx(0.5), pytest.approx(2), "dimensionless")


def test_uncertainty_of_the_author_fit_follows_it(tmp_path, registry):
    fit = _arrhenius(value_uncertainty={"value": 0.2, "kind": "relative", "meaning": "not_stated"})
    T = np.array([500.0, 600, 700, 800])
    y = 4 * np.exp(-40e3 / (8.314462618 * T))
    csv = "".join(f"{float(a)!r},{float(b)!r}\n" for a, b in zip(T, y))
    rep = {**_points(tmp_path, csv, None, unit="cm^2/s"), "author_fit": fit}
    n = _built(_record(rep), registry, tmp_path)
    assert n["selected"] == "author_fit"
    assert n["uncertainty"] == n["author_fit"]["uncertainty"]
    low, high = _property(_record(rep), registry, tmp_path).band(600 * u.K)
    assert (high / low).m == pytest.approx(1.2 / 0.8)  # the one of the paper, not of HTM's fit

    refit = copy.deepcopy(rep) | {"selected": "htm_refit", "selection_note": "t"}
    assert "uncertainty" not in _built(_record(refit), registry, tmp_path)


def test_fauvet_uncertainty_is_converted_like_its_value():
    S = htm.get("htm:LiPb-S-H-fauvet1988").record["normalized"]
    value, e = S["value"]["value"], S["uncertainty"]["value"]
    assert (e["low"] / value, e["high"] / value) == (pytest.approx(2.5 / 2.7), pytest.approx(2.9 / 2.7))
    assert e["meaning"] == "not_stated"


@pytest.mark.parametrize("field, uncertainty", [
    ("pre_exp_uncertainty", {"value": 1, "unit": "cm^2/s"}),  # no meaning
    ("pre_exp_uncertainty", {"value": 1, "unit": "cm^2/s", "kind": "std", "meaning": "std"}),
    ("pre_exp_uncertainty", {"value": 0.5, "kind": "factor", "meaning": "std"}),
    ("value_uncertainty", {"value": 1, "unit": "cm^2/s", "meaning": "std"}),  # cannot be absolute
])
def test_invalid_uncertainty_rejected(field, uncertainty):
    with pytest.raises(ValueError):
        _record(_arrhenius(**{field: uncertainty}))


# --- the band of HTM's fits --------------------------------------------------------


def _fit(T, y):
    return transforms.fit_arrhenius(T * u.K, y * u.m**2 / u.s, u.m**2 / u.s)


def test_band_is_the_confidence_interval_of_the_line(tmp_path, registry):
    """against the textbook formula, written with the distance to the mean of 1/T"""
    T, y = np.array([500.0, 560, 640, 750, 900]), np.array([1e-9, 4e-9, 6e-9, 2e-8, 3e-8])
    csv = "".join(f"{float(a)!r},{float(b)!r}\n" for a, b in zip(T, y))
    prop = _property(_record(_points(tmp_path, csv, None)), registry, tmp_path)
    grid = np.linspace(450, 1000, 7)
    low, high = prop.band(grid * u.K)

    x = 1 / T
    line = stats.linregress(x, np.log(y))
    s = np.sqrt(np.sum((np.log(y) - line.intercept - line.slope * x) ** 2) / 3)
    half = stats.t.ppf(0.975, 3) * s * np.sqrt(1 / 5 + (1 / grid - x.mean()) ** 2 / np.sum((x - x.mean()) ** 2))
    value = prop.value(grid * u.K)
    assert (high / value).m == pytest.approx(np.exp(half), rel=1e-6)
    assert (value / low).m == pytest.approx(np.exp(half), rel=1e-6)


def test_band_holds_the_true_law_95_percent_of_the_time():
    rng = np.random.default_rng(0)
    T, kT = np.linspace(500, 900, 6), 8.617333262e-5 * 650
    ln_true, hits, runs = np.log(1e-7) - 0.4 / kT, 0, 2000
    for _ in range(runs):
        y = 1e-7 * np.exp(-0.4 / (8.617333262e-5 * T) + rng.normal(0, 0.2, len(T)))
        fit = _fit(T, y)
        s, E = fit["statistics"], fit["act_energy"].m_as("eV/particle")
        a, b = s["ln_pre_exp_std_error"], s["act_energy_std_error"].m_as("eV/particle") / kT
        half = s["t95"] * np.sqrt(a**2 + b**2 - 2 * s["correlation"] * a * b)
        hits += abs(np.log(fit["pre_exp"].m) - E / kT - ln_true) < half
    assert hits / runs == pytest.approx(0.95, abs=0.015)


@pytest.mark.parametrize("T", [[500, 600, 700], [500, 500, 600, 600]])
def test_no_statistics_with_too_few_points(T):
    assert _fit(np.array(T, dtype=float), np.arange(1.0, len(T) + 1))["statistics"] is None


def test_no_band_from_the_uncertainties_of_the_parameters(registry):
    rep = _arrhenius(pre_exp_uncertainty={"value": 1, "unit": "cm^2/s", "meaning": "std"})
    assert _property(_record(rep), registry).band(600 * u.K) is None
    assert htm.Diffusivity(1 * u.m**2 / u.s, 0.1 * u.eV / u.particle).band(600 * u.K) is None


def test_error_bars_of_a_property(tmp_path, registry):
    rep = _points(tmp_path, "500,2,1,4\n600,3,,\n",
                  {"columns": [2, 3], "given_as": "positions", "meaning": "std"})
    prop = _property(_record(rep), registry, tmp_path)
    assert prop.data_y_low[0].m == 1 and np.isnan(prop.data_y_low[1].m)
    assert prop.data_y_high.units == prop.units


# --- changes between two databases -------------------------------------------------


def _database(*records):
    return {"records": list(records)}


def test_fields_added_to_the_format_are_not_a_change(registry):
    now = build.build_record(_record(_arrhenius()), None, *registry)
    before = copy.deepcopy(now)
    del before["reported"]["pre_exp_uncertainty"], before["reported"]["value_uncertainty"]
    assert report.diff(_database(before), _database(now))["changed"] == []
    assert not report._values_changed(before, now)


def test_rounding_is_not_a_change(registry):
    now = build.build_record(_record(_arrhenius()), None, *registry)
    before = copy.deepcopy(now)
    before["normalized"]["pre_exp"]["value"] *= 1 + 1e-15
    assert report.diff(_database(before), _database(now))["changed"] == []
    before["normalized"]["pre_exp"]["value"] *= 1.0001
    assert len(report.diff(_database(before), _database(now))["changed"]) == 1


def test_error_bars_changed_in_the_csv_alone_are_a_change(tmp_path, registry):
    y_error = {"columns": [2], "given_as": "plus_minus", "meaning": "std"}
    record = _record(_points(tmp_path, "500,2,1\n600,3,1\n", y_error))
    before = build.build_record(record, tmp_path, *registry)
    (tmp_path / "p.csv").write_text("500,2,1\n600,3,2\n")
    after = build.build_record(record, tmp_path, *registry)
    assert len(report.diff(_database(before), _database(after))["changed"]) == 1
    assert report._values_changed(before, after)


def test_report_of_a_record_with_error_bars(tmp_path, registry):
    rep = _points(tmp_path, "500,2,1\n600,3,1\n700,5,\n800,6,7\n",
                  {"columns": [2], "given_as": "plus_minus", "meaning": "not_stated"})
    rec = build.build_record(_record(rep), tmp_path, *registry)
    db = {"records": [rec], "sources": []}
    assert report.plot_record(rec, db, tmp_path / "plot.png").stat().st_size > 0
    assert "with error bars (meaning not stated in the paper)" in report._fmt_reported(rec)
    rec = build.build_record(_record(_arrhenius(
        act_energy_uncertainty={"value": 2, "unit": "kJ/mol", "meaning": "std"},
        value_uncertainty={"value": 20, "unit": "percent", "kind": "relative", "meaning": "ci95"},
    )), None, *registry)
    text = report._fmt_reported(rec)
    assert "40 kJ/mol ± 2 kJ/mol (standard deviation)" in text
    assert "the whole law ± 20 percent of the value (95% confidence interval)" in text


# --- spread of a group -------------------------------------------------------------


def _law(D_0, low, high):
    return htm.Diffusivity(D_0 * u.m**2 / u.s, 0 * u.eV / u.particle, range=(low * u.K, high * u.K))


def test_spread_only_counts_the_properties_that_cover_the_temperature():
    group = htm.PropertiesGroup([_law(1, 300, 900), _law(10, 300, 900), _law(100, 300, 600),
                                 htm.Diffusivity(1e9 * u.m**2 / u.s, 0 * u.eV / u.particle)])  # no range
    at = group.spread(500 * u.K)
    assert (at.mean.m, at.factor, at.n) == (pytest.approx(10), pytest.approx(10), 3)
    several = group.spread([500, 800] * u.K)
    assert several.n.tolist() == [3, 2]
    assert several.factor[0] == pytest.approx(10) and np.isnan(several.factor[1])


def test_spread_needs_one_unit():
    group = htm.PropertiesGroup([htm.diffusivities[0], htm.solubilities[0]])
    with pytest.raises(ValueError, match="mixed units"):
        group.spread(500 * u.K)


def test_plot_with_uncertainty(tmp_path, registry):
    import matplotlib.pyplot as plt

    rep = _points(tmp_path, "500,2,1\n600,3,1\n700,5,\n800,6,7\n",
                  {"columns": [2], "given_as": "plus_minus", "meaning": "std"})
    prop = _property(_record(rep), registry, tmp_path)
    for inverse in (True, False):
        plt.figure()
        htm.plotting.plot(prop, show_uncertainty=True, inverse_temperature=inverse)
        with_uncertainty = len(plt.gca().collections)
        plt.figure()
        htm.plotting.plot(prop, inverse_temperature=inverse)
        assert with_uncertainty > len(plt.gca().collections) == 1
    plt.close("all")
